"""_verify_admission: how a request enters the verification queue (`Admission`): the ci-fast of a commit, a series of runs of one commit,
the make ci of a release, a deps lot or an auto lot. What `Verifier.verify` and the tick's scans (`Feeder`) both ask, so that neither
holds the other.

Under the queue's lock, a commit (or a lot) already waiting or running is one run: it answers instead of a second request."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from guildery.service import _verify_queue as _vq
from guildery.service._verify_prepare import Worktrees
from guildery.service._verify_queue import VerifyQueue


class Admission:
    """Puts requests in the queue. `queue`, `worktrees`: the queue's files and the git side; `environ`: the session asking
    (GUILDERY_SESSION_ID, else manual); `log(msg)`: the queue's log line; `ns`: the id's clock (default time.time_ns).
    Three verbs, none of which starts a worker: `fast`, `series`, `full`."""

    def __init__(self, queue: VerifyQueue, worktrees: Worktrees, *, environ: dict, log: Callable[[str], None],
                 ns: Callable[[], int] = time.time_ns):
        self._queue, self._wt, self._environ, self._log, self._ns = queue, worktrees, environ, log, ns

    def fast(self, base: dict, wt: Path) -> tuple[str, dict | None]:
        """One ci-fast of base["sha"] in `wt` (base: the request's pr, branch, worktree, sha, mode, requester,
        requested_at): (id, None) once queued, or merged into the request of the same commit already queued or
        running (its id); (id, its answer) when the product's ledger has the commit green already: a `ledger` result
        written, nothing queued."""
        pr, sha = base["pr"], base["sha"]
        rid = f"{self._ns()}-pr{pr}-{sha[:8]}"
        green, note = self._wt.ledger_green(wt, sha)
        if green:
            res = {**base, "id": rid, "status": "green", "source": "ledger", "wait_s": 0, "duration_s": 0,
                   "started_at": None, "finished_at": self._queue.now_iso(), "ledger": _vq.ledger_path(wt, sha),
                   "ledger_note": note, "failures_tail": None}
            self._queue.answer(res)
            return rid, res
        with self._queue.locked():
            same = [r for r in self._queue.waiting() + [self._queue.current()]
                    if r and r["sha"] == sha and r["mode"] == base["mode"]]
            if same:
                rid = same[0]["id"]
                self._log(f"#{pr} {sha[:8]}: already queued as {rid}, one run")
            else:
                self._queue.enqueue({**base, "id": rid})
                self._log(f"#{pr} {sha[:8]}: queued as {rid}")
        return rid, None

    def series(self, pr: str, repeat: int, base: dict, sha: str) -> list[str]:
        """--repeat N: N requests of one commit, queued together so they run in a row (consecutive ids; only a
        make ci or a request put in front, ahead in the queue, can come between two of them), each answered by
        its own run: no ledger answer, no merge with a request already queued. Proof that a flake is fixed
        needs runs, not the ledger's « déjà vert ». Their ids."""
        with self._queue.locked():
            t = self._ns()
            rids = [f"{t + i}-pr{pr}-{sha[:8]}" for i in range(repeat)]
            for i, rid in enumerate(rids, 1):
                self._queue.enqueue({**base, "id": rid, "repeat": {"run": i, "of": repeat, "series": rids[0]}})
            self._log(f"#{pr} {sha[:8]}: {repeat} runs queued as {rids[0]} (series)")
        return rids

    def full(self, kind: str, key: str, requester: str | None = None) -> tuple[str, str]:
        """Queue a make ci (mode full) of a release, a deps lot or an auto lot: (id, sha). Under the queue lock:
        a run of the same one in the slot or waiting owns its worktree, and answers instead. `requester`: the
        session's id by default (GUILDERY_SESSION_ID, else manual). Refused when the lot's worktree cannot be prepared."""
        with self._queue.locked():
            same = [r for r in self._queue.waiting() + [self._queue.current()] if r and r.get(kind) == key]
            if same:
                rid, sha = same[0]["id"], same[0]["sha"]
                self._log(f"{kind} {key}: a run is already queued or running as {rid} ({sha[:8]})")
                return rid, sha
            branch, wt, sha = self._wt.prepare(kind, key)
            rid = f"{self._ns()}-{kind}-{key}-{sha[:8]}"
            self._queue.enqueue({
                "pr": None, kind: key, "branch": branch, "worktree": str(wt), "sha": sha, "mode": "full",
                "requester": requester or self._environ.get("GUILDERY_SESSION_ID", "manual"), "requested_at": self._queue.now_iso(), "id": rid})
            self._log(f"{kind} {key} {sha[:8]}: queued as {rid}")
            return rid, sha
