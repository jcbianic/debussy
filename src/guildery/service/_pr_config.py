"""_pr_config: what PullRequests and Verifier share: the paths and limits of `Config` (read from guildery.conf), the queue's
`Tuning`, and `Refused`, the stop a command makes with a reason. Re-exported by service/pull_requests.py."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from guildery.repository.settings import Settings


class Refused(Exception):
    """A command that stops with a reason (a dirty worktree, a bad version, a missing PR...)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Tuning:
    """The queue's timings and thresholds (the values bin/verify, bin/testrun and bin/ci-prep always had);
    a test gives smaller ones."""
    run_timeout_s: dict = field(default_factory=lambda: {"fast": 3600, "full": 7200})   # the make alone, from the Postgres lock on
    lock_wait_max_s: float = 7200      # the wait for the test Postgres lock before a make, at most
    poll_s: float = 3
    yield_max_s: float = 300           # a ci-fast held back for a targeted run, at most
    targeted_grace_s: float = 60       # ...and this long after one let the lock go
    kick_every_s: float = 30
    hold_max_s: float = 600            # the longest a targeted run holds the Postgres lock
    kill_grace_s: float = 5
    min_free_gib: float = 8            # free on / for a run to start
    keep_days: int = 30                # import-full does not bring back a ledger older than bin/compact keeps
    auto_full_retry_min: int = 60      # auto-scan: a lot's make ci not verified on a head is asked again after this
    pg_lock: str = ""                  # the test Postgres lock file; "" = _verify_queue.PG_LOCK
    root_free_gib: Callable[[], float] | None = None   # free GiB on / (a test double); None: statvfs


@dataclass(frozen=True)
class Config:
    """The paths, names and limits the service works with; `Config.read` takes them from guildery.conf.

    home: the Guildery's checkout the scripts sit in (events, bin/, guildery.conf); state: GUILDERY_HOME
    (the flag files operating/NO_VERIFY, operating/RELEASE_OFF/<v>)."""
    home: Path
    state: Path
    inklyne: Path
    repo: str
    release_branch: str
    runtime: Path
    logs: Path
    inbox: Path
    outbox: Path
    auto_paths: tuple[str, ...]
    max_app_loc: int
    max_total_loc: int
    max_files: int
    catalogue: Path        # operating/routines.json (the Director's objectives)
    routine_runs: Path     # memory/log/routines.jsonl (one line per auto run)
    tuning: Tuning = field(default_factory=Tuning)

    @classmethod
    def read(cls, settings: Settings, home: Path | str) -> "Config":
        home = Path(home)
        get = settings.get
        instance = home / "instance" if (home / "instance/instance.conf").exists() else home
        return cls(
            home=home, state=Path(get("GUILDERY_HOME") or home), inklyne=Path(get("INKLYNE_DIR")),
            repo=get("INKLYNE_REPO"), release_branch=get("RELEASE_BRANCH"),
            runtime=Path(get("RUNTIME")), logs=Path(get("LOGS")), inbox=Path(get("INBOX")), outbox=Path(get("OUTBOX")),
            auto_paths=tuple(get("AUTO_PATHS").split()),
            max_app_loc=int(settings.number("PR_MAX_APP_LOC", 0)), max_total_loc=int(settings.number("PR_MAX_TOTAL_LOC", 0)),
            max_files=int(settings.number("PR_MAX_FILES", 0)),
            catalogue=instance / "operating/routines.json", routine_runs=home / "memory/log/routines.jsonl")
