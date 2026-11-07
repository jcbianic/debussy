"""_verify_feed: what asks the verification queue for runs by itself, as the tick's scans (`Feeder`): the make ci ledgers copied from
the product's worktrees into the answers (import-full), the make ci of each open auto lot that needs one (auto-scan) and the ci-fast of a
release PR whose review is ready, while the lane is idle (prefetch). Whether a run is due is `domain/verification.py`'s
(`auto_due`, `prefetch_due`, `review_ready`); the requests go in through `Admission`."""
from __future__ import annotations

import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from guildery.domain.verification import auto_due, prefetch_due, review_ready
from guildery.repository.git import GitError
from guildery.repository.github import Github, GithubError
from guildery.repository.state_store import StateStore
from guildery.service import _verify_queue as _vq
from guildery.service._pr_config import Refused, Tuning
from guildery.service._verify_admission import Admission
from guildery.service._verify_prepare import Worktrees
from guildery.service._verify_queue import VerifyQueue

_AUTO_BRANCH = re.compile(r"auto/(\d{4}-\d{2}-\d{2}(?:-\d+)?)")


class Feeder:
    """The queue's scans: `import_full`, `scan_auto_lots`, `prefetch`. The last two return 0, or 1 when GitHub or git could not be read
    (said through `log`).

    `queue`, `worktrees`, `admission`: the queue's files, the git side and the way in; `github`: the open PRs; `store`: the
    `verify.prefetch` events; `tuning`: keep_days, auto_full_retry_min; `no_verify`, `release_off`: the flag file and the folder of flags
    (operating/NO_VERIFY, operating/RELEASE_OFF/<name>); `log(msg)`: the queue's log line; `clock()`: an aware datetime; `kick()`: starts
    a worker; `ns()`: the clock of the ids of a refusal answer (default time.time_ns)."""

    def __init__(self, queue: VerifyQueue, worktrees: Worktrees, admission: Admission, *, github: Github, store: StateStore, tuning: Tuning,
                 no_verify: Path, release_off: Path, log: Callable[[str], None], clock: Callable[[], datetime], kick: Callable[[], None],
                 ns: Callable[[], int] = time.time_ns):
        self._q, self._wt, self._adm, self._github, self._store, self._tuning = queue, worktrees, admission, github, store, tuning
        self._no_verify, self._release_off, self._log, self._clock, self._kick, self._ns = no_verify, release_off, log, clock, kick, ns

    def _active(self) -> list[dict]:
        """The requests waiting and the one running, the readable dicts."""
        return [r for r in self._q.waiting() + [self._q.current()] if isinstance(r, dict)]

    def import_full(self) -> None:
        """Copy each new make ci ledger (logs/ci/runs/<sha>.full in any worktree of the product) into
        results/full-<sha>-<date>.json, so the Labo lists the Director's runs and they outlive the worktree. Its
        file's mtime is the run's end: the Labo's order, the purge's age."""
        self._q.results_dir.mkdir(parents=True, exist_ok=True)
        oldest = time.time() - self._tuning.keep_days * 86400
        for wt in self._wt.worktrees():
            for f in sorted((wt / "logs/ci/runs").glob("*.full")):
                led = _vq.read_ledger(str(f))
                try:
                    end = datetime.fromisoformat(led["date"].replace("Z", "+00:00"))
                except (TypeError, KeyError, ValueError):
                    self._log(f"import-full: {f}: no readable date, skipped")
                    continue
                sha = led.get("commit") or f.stem
                dst = self._q.results_dir / f"full-{sha}-{end.strftime('%Y%m%dT%H%M%SZ')}.json"
                if end.timestamp() < oldest or dst.exists():
                    continue
                dur = int(led["duration"]) if str(led.get("duration", "")).isdigit() else None
                res = {"id": dst.stem, "mode": "full", "source": "ledger", "requester": "director",
                       "status": led.get("result") if led.get("result") in ("green", "red") else "error",
                       "pr": None, "branch": led.get("branch"), "worktree": str(wt), "sha": sha,
                       "requested_at": None,
                       "started_at": datetime.fromtimestamp(end.timestamp() - dur).astimezone().isoformat(timespec="seconds") if dur is not None else None,
                       "finished_at": end.astimezone().isoformat(timespec="seconds"), "wait_s": None, "duration_s": dur,
                       "dirty": led.get("dirty") == "true", "ledger": None, "ledger_copy_of": str(f),
                       "failed": [{"check": c, "seconds": x["seconds"]} for c, x in led["checks"].items() if x["state"] == "FAIL"],
                       "facts": led["facts"], "failures_tail": None,
                       "reason": "worktree dirty during the run: it does not describe the commit alone" if led.get("dirty") == "true" else None}
                self._q.answer(res)
                os.utime(dst, (end.timestamp(), end.timestamp()))
                self._log(f"import-full: {sha[:8]} {res['status']} ({led.get('branch')}, {end.isoformat()}) from {f}")

    def scan_auto_lots(self) -> int:
        """Queue the make ci auto_due() asks for, each PR auto/<lot> → main (label auto) open. A refusal at
        queue time becomes a `refused` result of that head."""
        try:
            rows = self._github.prs(base="main", label="auto", limit=50, fields="number,headRefName,headRefOid,isDraft,mergeable")
        except GithubError as e:
            self._log(f"auto-scan: cannot list the auto PRs to main (gh): {e}")
            return 1
        prs = [pr | {"lot": m[1]} for pr in rows if (m := _AUTO_BRANCH.fullmatch(pr.get("headRefName") or ""))]
        if not prs:
            return 0
        try:
            self._wt.fetch_auto_refs()
        except GitError as e:
            self._log(f"auto-scan: cannot fetch main and auto/* from origin: {(e.stderr or str(e)).strip()[:300]}")
            return 1
        results = self._q.answers("*-auto-*.json")
        queued = self._active()
        asked = False
        for pr in prs:
            pr["has_main"] = self._wt.main_is_ancestor_of(pr["headRefOid"])
            due, why = auto_due(pr, results, queued, self._clock().timestamp(), self._tuning.auto_full_retry_min)
            if not due:
                continue
            lot, head = pr["lot"], pr["headRefOid"]
            self._log(f"auto-scan: #{pr['number']} auto/{lot}: {why}")
            try:
                self._adm.full("auto", lot, requester="auto-scan")
                asked = True
            except Refused as e:
                branch, name = self._wt.auto_paths(lot)
                rid, at = f"{self._ns()}-auto-{lot}-{head[:8]}", self._q.now_iso()
                self._q.answer({
                    "id": rid, "pr": None, "auto": lot, "branch": branch, "worktree": str(self._wt.worktree_of(name)), "sha": head, "mode": "full",
                    "requester": "auto-scan", "requested_at": at, "started_at": None, "finished_at": at, "status": "refused",
                    "source": "run", "wait_s": None, "duration_s": 0, "ledger": None, "failures_tail": None, "reason": e.reason})
        if asked:
            self._kick()
        return 0

    def _lane_busy(self) -> str | None:
        """Why the lane is not idle for a prefetch, None when it is: operating/NO_VERIFY, a request waiting or
        running, a live worker."""
        if self._no_verify.exists():
            return "operating/NO_VERIFY"
        if self._q.waiting() or self._q.current():
            return "a request waits or runs"
        if self._q.worker_pid():
            return "a worker is alive"
        return None

    def _gh_read(self, read, *args, **kw):
        """A Github read's answer, None when GitHub fails (said in verify.log)."""
        try:
            return read(*args, **kw)
        except GithubError as e:
            self._log(f"prefetch: {e}")
            return None

    def prefetch(self) -> int:
        """The lane idle (_lane_busy), the ci-fast of one open PR onto release/<v> (prefetch_due), its worktree
        clean at the PR's head and its latest Guildery review ready (review_ready), lowest number first, queued
        without waiting (`Admission.fast`: answered from the ledger when it has the commit green) and the worker
        kicked. One PR per pass; each request an event verify.prefetch."""
        if self._lane_busy():
            return 0
        prs = self._gh_read(self._github.prs, fields="number,baseRefName,headRefName,headRefOid,isDraft,mergeable,labels")
        if prs is None:
            return 1
        queued = self._active()
        for pr in sorted(prs, key=lambda p: p["number"]):
            n, head = pr["number"], pr.get("headRefOid") or ""
            results = self._q.answers(f"*-pr{n}-{head[:8]}.json")
            if not prefetch_due(pr, results, queued)[0]:
                continue
            if (self._release_off / (pr.get("baseRefName") or "").removeprefix("release/")).is_file():
                continue   # its release en pause: nothing asked onto it
            branch = pr.get("headRefName") or ""
            wt = self._wt.worktree_of(branch)
            if not branch or not wt.is_dir() or self._wt.head_of(wt) != head or self._wt.is_dirty(wt):
                continue   # `request` would run another commit, or refuse
            view = self._gh_read(self._github.pr, n, "comments,commits")
            if not isinstance(view, dict):
                continue
            ready, why = review_ready(view)
            if not ready:
                continue
            rid, res = self._adm.fast({"pr": n, "branch": branch, "worktree": str(wt), "sha": head, "mode": "fast", "base": pr["baseRefName"],
                                       "requester": "prefetch", "requested_at": self._q.now_iso()}, wt)
            self._log(f"prefetch: #{n} → {pr['baseRefName']} {head[:8]}: {why}, no ci-fast: "
                      + (f"green in the ledger ({rid})" if res else f"queued as {rid}"))
            self._store.log("verify.prefetch", pr=n, base=pr["baseRefName"], sha=head, id=rid, review=why,
                            answer="ledger" if res else "queued")
            if not res:
                self._kick()
            return 0
        return 0
