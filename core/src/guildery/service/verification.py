"""verification: the single-slot queue that verifies a product PR, a release, a deps lot or an auto lot, and its worker.

What bin/verify and bin/ci-prep carried (the scripts are thin launchers now, through `guildery.api.cli`), and what the tick's
verify step and the console's Usine read. Three verbs:

    verify(kind, key)   ask the queue for a ci-fast of a PR (`request`), or the make ci of a release, a deps lot or an auto lot;
                        kind `prep`: bin/ci-prep on a worktree, answered at once
    work(task)          the queue's own jobs: the worker, its kick, import-full, auto-scan (and the prefetch)
    status()            the queue's depth, the run in the slot, the waits

`Verifier` is the front door and builds the collaborators it hands each other, every one with the dependencies it is given and no
view of another's state: `VerifyQueue` (`_verify_queue`: the files of runtime/verify/, design in docs/operating/verify-queue.md),
`Worktrees` (`_verify_prepare`: git, the worktrees of the lots, the ledger, ci-prep), `Admission` (`_verify_admission`: how a request
enters the queue), `Worker` (`_verify_worker`: kick, the slot, the runs) and `Feeder` (`_verify_feed`: import-full, auto-scan, prefetch);
the rules they apply are `domain/verification.py`. The targeted runs of bin/testrun share the same lock and the same slot: they are
`PullRequests.run_tests`. Ports it is given: the `Github` and `Git` ports, the
`StateStore` (events) and a `Config` read from `Settings`. A refusal that stops a command is a `Refused`; the caller (api.cli)
turns results and refusals into messages and exit codes. The mechanics of running `make` and starting the worker as a systemd
unit are host effects with no second adapter: they stay as subprocess calls, so do the git writes `Git` deliberately has no verb
for (heal, ledger commit).
"""
from __future__ import annotations

import os
import re
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from guildery.domain import release_model as RM
from guildery.repository.git import Git
from guildery.repository.github import Github, GithubError
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service import _verify_queue as _vq
from guildery.service._pr_config import Config, Refused
from guildery.service._verify_admission import Admission
from guildery.service._verify_feed import Feeder
from guildery.service._verify_prepare import Worktrees
from guildery.service._verify_queue import VerifyQueue
from guildery.service._verify_worker import Worker


_DEPS_RE = re.compile(r"\d{4}-(0[1-9]|1[0-2])")
# An auto lot's name: its date, `-<n>` for the next lots of the week (bin/build, bin/auto-merge).
_AUTO_RE = re.compile(r"\d{4}-\d{2}-\d{2}(-\d+)?")


# ---- results -------------------------------------------------------------------------

@dataclass(frozen=True)
class Verification:
    """What `verify` answers. `queued`: the receipt of a request left in the queue ({id, status: queued, depth,
    sha, result} or, for a series, {ids, status, repeat, depth, sha, results}); `answers`: the final answers
    (the queue's result files; one per run of a series; a ledger answer when the product already had the commit
    green; for kind prep the summary {prep, failed, detail}). Both empty never happens."""
    kind: str
    queued: dict | None = None
    answers: tuple[dict, ...] = ()

    @property
    def exit_code(self) -> int:
        """0 green · 1 red · 3 not verified (a prep: 0 ready, 1 a step failed); a queued request is 0."""
        if self.kind == "prep":
            return 1 if self.answers[0]["failed"] else 0
        if not self.answers:
            return 0
        statuses = [a["status"] for a in self.answers]
        if len(statuses) > 1 or (self.queued or {}).get("repeat"):
            return 1 if "red" in statuses else 0 if all(x == "green" for x in statuses) else 3
        return {"green": 0, "red": 1}.get(statuses[0], 3)


# ---- the service ---------------------------------------------------------------------

class Verifier:
    """Public verbs: verify, work, status."""

    def __init__(self, config: Config, *, github: Github, git: Callable[[Path | str], Git], store: StateStore,
                 clock: Callable[[], datetime] | None = None, environ: Mapping[str, str] | None = None,
                 cache_env: Mapping[str, str] | None = None, shell: Callable | None = None,
                 say: Callable[[str, str], None] | None = None, sleep: Callable[[float], None] | None = None,
                 kick: Callable[[], None] | None = None):
        """`environ`: the environment the runs get (default: none); `cache_env`: what guildery.conf exports on top
        of it for the queue's own runs (caches off /); `shell`: runs a command (argv, cwd, env, timeout) -> (exit
        code, output), TimeoutError when it ran too long (default: subprocess); `sleep`: waits (default time.sleep);
        `kick`: starts a queue worker (default: a transient systemd unit, else a detached process); `say(tag, text)`:
        where progress goes (tags verify, ci-prep: the caller formats them; default: nowhere)."""
        self._cfg, self._github = config, github
        clock = clock or (lambda: datetime.now(timezone.utc))
        self._environ = dict(environ or {})
        self._say = say or (lambda tag, text: None)
        self._sleep = sleep or time.sleep
        self._no_verify = config.state / "operating/NO_VERIFY"
        release_off = config.state / "operating/RELEASE_OFF"
        self._queue = VerifyQueue(config.runtime, store, log=self._log)
        self._wt = Worktrees(config.product, git=git, github=github, store=store, shell=shell or _vq.run_shell, environ=self._environ,
                             cache_env=dict(cache_env or {}), min_free_gib=config.tuning.min_free_gib, say=self._say)
        self._admission = Admission(self._queue, self._wt, environ=self._environ, log=self._log)
        self._worker = Worker(config, self._queue, self._wt, environ=self._environ, no_verify=self._no_verify, release_off=release_off,
                              log=self._log, clock=clock, sleep=self._sleep, kick_hook=kick)   # kick: starts a worker (default: a systemd unit)
        self._feeder = Feeder(self._queue, self._wt, self._admission, github=github, store=store, tuning=config.tuning,
                              no_verify=self._no_verify, release_off=release_off, log=self._log, clock=clock, kick=self._worker.kick)

    @classmethod
    def open(cls, home: Path | str, environ: dict | None = None, say: Callable[[str, str], None] | None = None) -> "Verifier":
        """The service on the real adapters: guildery.conf of `home`, the `gh` CLI, git, the home's files."""
        from guildery.repository.github import GhCli
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(home, env)
        cfg = Config.read(settings, home)
        return cls(cfg, github=GhCli(cfg.repo), git=Git, store=StateStore(cfg.home), environ=env, cache_env=settings.cache_env(), say=say)

    # ------------------------------------------------------------------ the verbs

    def verify(self, kind: str, key: str, *, wait: bool = False, repeat: int | None = None, mode: str = "fast") -> Verification:
        """Ask for a verification, queued in the single-slot queue (one run at a time on the machine, the same
        commit queued twice is one run, a commit already green in the product's ledger is answered from it).
        kind request: the ci-fast of PR `key` (its worktree's HEAD; `repeat` N: N runs of that commit in a row,
        never answered from the ledger nor merged with another request; a `mode` other than fast is refused).
        kind release: the final make ci of release `key` (x.y.z) once no PR is open onto release/<key>, in its
        own clean worktree, and on green the ledger row pushed to release/<key>. kind deps: a dependency lot's
        make ci, `key` YYYY-MM. kind auto: an auto lot's make ci, `key` YYYY-MM-DD[-<n>]. kind prep: bin/ci-prep
        on the worktree `key` (a path), answered at once. `wait`: block until the answer (the worker is kicked
        again every kick_every_s while waiting). Raises Refused at once (dirty or no worktree, bad version, PR
        open on the release, diverged or unpushed branch...); the answers are the queue's result files."""
        if kind == "prep":
            return Verification("prep", answers=(self._wt.prep(Path(key).resolve(), self._say),))
        if kind == "request":
            return self._request(key, wait, repeat, mode)
        if kind == "release":
            if not ((r := RM.parse_name(key)) and r.kind == "version"):
                self._refuse(f"{key}: a release is x.y.z")
            self._ensure_dirs()
            branch, _ = self._wt.release_paths(key)
            prs = self._wt.open_prs_onto(branch)
            if prs is None:
                self._refuse(f"cannot list the PRs open onto {branch} (gh)")
            if prs:
                self._refuse(f"PR open onto {branch}: {', '.join(f'#{n}' for n in prs)}; the final make ci runs once none is")
            return self._answer_full("release", wait, *self._admission.full("release", key))
        if kind == "deps":
            if not _DEPS_RE.fullmatch(key):
                self._refuse(f"{key}: a deps lot is YYYY-MM")
            self._ensure_dirs()
            return self._answer_full("deps", wait, *self._admission.full("deps", key))
        if kind == "auto":
            if not _AUTO_RE.fullmatch(key):
                self._refuse(f"{key}: an auto lot is YYYY-MM-DD[-<n>]")
            self._ensure_dirs()
            return self._answer_full("auto", wait, *self._admission.full("auto", key))
        raise ValueError(f"verify {kind!r}: request, release, deps, auto or prep")

    def work(self, task: str) -> int:
        """The queue's own jobs. worker: take requests in priority order (the ones the Director put in front,
        then a release's make ci, a deps lot's, an auto lot's, then ci-fast, FIFO in each) and run them; the
        flock on slot.lock makes any number of starts harmless; none taken while operating/NO_VERIFY exists
        (the run in the slot finishes), nor a request of a release en pause. kick: start a worker unless one
        is alive, as a transient service of the user manager (see _kick_worker). import-full: copy each new
        make ci ledger of any product worktree into the results. auto-scan: queue the make ci of each open
        auto/<lot> PR to main that needs one, then, the lane idle, the ci-fast of one release PR whose review is
        ready (prefetch). Returns 0, or 1 when GitHub or git could not be read (said through `say`)."""
        if task == "worker":
            self._worker.run()
        elif task == "kick":
            self._worker.kick()
        elif task == "import-full":
            self._feeder.import_full()
        elif task == "auto-scan":
            self._ensure_dirs()
            return max(self._feeder.scan_auto_lots(), self._feeder.prefetch())
        else:
            raise ValueError(f"work {task!r}: worker, kick, import-full or auto-scan")
        return 0

    def status(self) -> dict:
        """Queue depth, the request in the slot with its checks, the waits, the last answers (queue order: the
        worker's and the console's), and `off`: operating/NO_VERIFY (Répétitions à l'arrêt) exists."""
        s = self._queue.snapshot()
        s["off"] = self._no_verify.exists()
        return s

    # ------------------------------------------------------------------ the request

    def _log(self, msg: str) -> None:   # noqa: F811  (the queue's log line; the merge log is _append_log)
        self._say("verify", msg)

    def _refuse(self, msg: str) -> None:
        self._say("refused", msg)
        raise Refused(msg)

    def _ensure_dirs(self) -> None:
        self._queue.ensure_dirs(self._cfg.logs)

    def _request(self, pr: str, wait: bool, repeat: int | None, mode: str) -> Verification:
        if mode != "fast":
            self._refuse(f"mode {mode} is refused: {_vq.FULL_ONLY} (docs/operating/verify-queue.md)")
        self._ensure_dirs()
        branch, wt = self._resolve_pr(pr)
        if self._wt.is_dirty(wt):
            self._refuse(f"worktree {wt} is dirty: commit or stash, then request again (a run must describe a commit)")
        sha = self._wt.head_of(wt)
        if not sha:
            self._refuse(f"cannot read HEAD of {wt}")
        base = {"pr": int(pr), "branch": branch, "worktree": str(wt), "sha": sha, "mode": mode,
                "requester": self._environ.get("GUILDERY_SESSION_ID", "manual"), "requested_at": self._queue.now_iso()}
        if repeat is not None:
            return self._request_series(pr, repeat, wait, base, sha)
        rid, res = self._admission.fast(base, wt)
        if res:
            return Verification("request", answers=(res,))
        self._worker.kick()
        if not wait:
            return Verification("request", {"id": rid, "status": "queued", "depth": self._queue.snapshot()["depth"], "sha": sha,
                                            "result": str(self._queue.result_path(rid))})
        return Verification("request", answers=(self._wait_for(rid),))

    def _resolve_pr(self, pr: str) -> tuple[str, Path]:
        try:
            branch = (self._github.pr(pr, "headRefName").get("headRefName") or "").strip()
        except GithubError as e:
            self._refuse(f"cannot resolve PR #{pr}: {e}")
        if not branch:
            self._refuse(f"cannot resolve PR #{pr}: no head branch")
        wt = self._wt.worktree_of(branch)
        if not wt.is_dir():
            self._refuse(f"no worktree for {branch} at {wt}")
        return branch, wt

    def _request_series(self, pr: str, repeat: int, wait: bool, base: dict, sha: str) -> Verification:
        """--repeat N: N runs of one commit queued together (`Admission.series`), each answered by its own run."""
        rids = self._admission.series(pr, repeat, base, sha)
        self._worker.kick()
        if not wait:
            return Verification("request", {"ids": rids, "status": "queued", "repeat": repeat, "depth": self._queue.snapshot()["depth"],
                                            "sha": sha, "results": [str(self._queue.result_path(rid)) for rid in rids]})
        return Verification("request", {"repeat": repeat}, tuple(self._wait_for(rid) for rid in rids))

    def _wait_for(self, rid: str) -> dict:
        last_kick = time.monotonic()
        while not (res := self._queue.result(rid)):
            self._sleep(self._cfg.tuning.poll_s)
            if time.monotonic() - last_kick > self._cfg.tuning.kick_every_s:   # the worker died or was never started
                self._worker.kick()
                last_kick = time.monotonic()
        return res

    def _answer_full(self, kind: str, wait: bool, rid: str, sha: str) -> Verification:
        self._worker.kick()
        if not wait:
            return Verification(kind, {"id": rid, "status": "queued", "depth": self._queue.snapshot()["depth"], "sha": sha,
                                       "result": str(self._queue.result_path(rid))})
        return Verification(kind, answers=(self._wait_for(rid),))
