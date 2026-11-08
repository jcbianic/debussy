"""pull_requests: what is specific to a product PR: the chantiers' build job (the merge, the review and the size box are an
agent's judgment now, not a script's).

    chantiers()             the job of bin/build (`_work.py`)

Ports it is given: the `Github` and `Git` ports, the `StateStore` (events) and a `Config` read from `Settings`. A refusal that
stops a command is a `Refused`; the caller (api.cli) turns results and refusals into messages and exit codes.
"""
from __future__ import annotations

import os
import subprocess
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from guildery.repository.git import Git
from guildery.repository.github import Github
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service._pr_config import Config, Refused, Tuning   # noqa: F401  (Refused, Tuning: what callers import from here)


def _run_shell(cmd: list[str], cwd: Path, env: dict, timeout: float) -> tuple[int, str]:
    """A command's (exit code, stdout + stderr); TimeoutError when it ran too long."""
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        raise TimeoutError(str(e)) from e
    return p.returncode, p.stdout + p.stderr


class PullRequests:
    """Public verbs: chantiers (and the `open` factory)."""

    def __init__(self, config: Config, *, github: Github, git: Callable[[Path | str], Git], store: StateStore,
                 clock: Callable[[], datetime] | None = None, environ: Mapping[str, str] | None = None,
                 shell: Callable | None = None, say: Callable[[str, str], None] | None = None, conf_error: str = ""):
        """`environ`: the environment the commands get (default: none); `conf_error`: why guildery.conf could not be
        read; `shell`: runs a command (argv, cwd, env, timeout) -> (exit code, output), TimeoutError when it ran too long
        (default: subprocess); `say(tag, text)`: where progress goes (tag testrun: the caller formats them; default:
        nowhere)."""
        self._cfg, self._github, self._git_for, self._store = config, github, git, store
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._environ = dict(environ or {})
        self._shell = shell or _run_shell   # the chantiers' commands (service/_work.py)

    @classmethod
    def open(cls, home: Path | str, environ: dict | None = None, say: Callable[[str, str], None] | None = None,
             lenient: bool = False) -> "PullRequests":
        """The service on the real adapters: guildery.conf of `home`, the `gh` CLI, git, the home's files.
        `lenient`: a guildery.conf that cannot be read (ValueError, OSError) gives a service with empty paths,
        for run_tests, which then runs the command without recording it."""
        from guildery.repository.github import GhCli
        env = dict(os.environ if environ is None else environ)
        try:
            settings = Settings.load(home, env)
            cfg = Config.read(settings, home)
        except (ValueError, OSError) as e:
            if not lenient:
                raise
            blank = Path("")
            cfg = Config(home=Path(home), state=Path(home), product=blank, repo="", release_branch="", runtime=blank, logs=blank,
                         inbox=blank, outbox=blank, auto_paths=(), max_app_loc=0, max_total_loc=0, max_files=0,
                         catalogue=blank, routine_runs=blank)
            return cls(cfg, github=GhCli(""), git=Git, store=StateStore(cfg.home), environ=env, say=say, conf_error=str(e))
        return cls(cfg, github=GhCli(cfg.repo), git=Git, store=StateStore(cfg.home), environ=env, say=say)

    # ------------------------------------------------------------------ the chantiers' jobs

    def chantiers(self, settings: Settings | None = None, *, call: Callable[[list], int], out: Callable[[str], None],
                  err: Callable[[str], None], run: Callable[[list], "tuple[int, str]"] | None = None):
        """The job of bin/build (service/_work.py): `.build(argv)`, returning its exit code. `call(argv)`: runs a command with the caller's own stdout and stderr (a
        spawn, the grill gate) and gives its exit code; `run(argv)`: one whose words are kept (default: the service's shell);
        `out` / `err`: a line for the caller's stdout / stderr. `settings`: guildery.conf of the home (default: read it)."""
        from guildery.service._work import Chantiers
        return Chantiers(self._cfg, github=self._github, store=self._store, shell=self._shell, environ=self._environ, clock=self._clock,
                         settings=settings or Settings.load(self._cfg.home, self._environ), call=call, out=out, err=err, run=run)
