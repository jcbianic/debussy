"""What every step of a landing shares: the facts the event records, the refusal, the output lines (service.land)."""
from __future__ import annotations

import subprocess
from contextlib import contextmanager
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional, Protocol, TextIO

from guildery.repository.checkout import Checkout
from guildery.repository.state_store import StateStore


class Refused(Exception):
    """A landing that stops: the exit code, the `reason` of the land.refused event, the message for the caller."""

    def __init__(self, code: int, reason: str, message: str):
        super().__init__(message)
        self.code, self.reason, self.message = code, reason, message


class Services(Protocol):
    """The units a landing restarts and judges (the host's service manager)."""
    def is_active(self, unit: str) -> bool: ...
    def restart(self, unit: str) -> None: ...


def flat(text: str) -> str:
    """One line: newlines become spaces, one trailing space goes."""
    s = text.replace("\n", " ")
    return s[:-1] if s.endswith(" ") else s


def signal_aware(code: int) -> int:
    """A shell's exit code for a process: 128 + N when signal N killed it."""
    return 128 - code if code < 0 else code


def run_merged(argv: "list[str]", cwd: "Path | str", env: "dict[str, str] | None" = None) -> "tuple[int, str]":
    """Run a command with stderr into stdout (what `2>&1` captured): (shell-style exit code, the text)."""
    try:
        p = subprocess.run(argv, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, errors="replace")
    except OSError as e:
        return 127, str(e)
    return signal_aware(p.returncode), p.stdout


@dataclass
class Landing:
    """One landing in progress: its facts (what the event records) and the ports it works through."""
    slug: str
    home: Path
    store: StateStore
    git: Checkout
    services: Callable[[], Services]
    sleep: Callable[[float], None]
    env: "dict[str, str]"
    out: TextIO = field(default_factory=lambda: sys.stdout)
    err: TextIO = field(default_factory=lambda: sys.stderr)
    commits: str = ""
    files: str = ""
    checks: "list[str]" = field(default_factory=list)
    restarted: "list[str]" = field(default_factory=list)
    landed: bool = False

    def say(self, text: str) -> None:
        print(f"land {self.slug}: {text}", file=self.out, flush=True)

    def warn(self, text: str) -> None:
        print(f"land {self.slug}: {text}", file=self.err, flush=True)

    def raw_err(self, text: str) -> None:
        print(text.rstrip("\n"), file=self.err, flush=True)

    def event(self, kind: str, reason: str = "", detail: str = "") -> None:
        data = dict(slug=self.slug, commits=_lines(self.commits), files=_lines(self.files), checks=list(self.checks),
                    restarted=list(self.restarted), landed=self.landed)
        if reason:
            data["reason"] = reason
        if detail:
            data["detail"] = detail
        self.store.log(kind, **data)

    def refuse(self, code: int, reason: str, message: str) -> Refused:
        """The refusal to raise (`raise ld.refuse(...)`): said and recorded by `Land.land` when it is caught."""
        return Refused(code, reason, message)

    def git_of(self, path: "str | Path") -> Checkout:
        return Checkout(path, exe=self.git.exe)


def _lines(text: str) -> "list[str]":
    return [x for x in text.split("\n") if x]


def busy(g: Checkout) -> bool:
    """A merge, rebase, cherry-pick or revert in progress in this checkout, or unmerged files."""
    for p in ("MERGE_HEAD", "REVERT_HEAD", "CHERRY_PICK_HEAD", "sequencer", "rebase-merge", "rebase-apply"):
        if (found := g.out("rev-parse", "--path-format=absolute", "--git-path", p)) and Path(found).exists():
            return True
    return bool(g.out("diff", "--name-only", "--diff-filter=U"))


@contextmanager
def held(store: StateStore, path: str, wait_s: float, sleep: Callable[[float], None], monotonic: Callable[[], float]):
    """The exclusive lock `path`, waited for `wait_s` at most (0: one try). Yields True once held, False on a timeout."""
    deadline = monotonic() + wait_s
    while True:
        with store.lock(path, wait=False) as got:
            if got:
                yield True
                return
        if monotonic() >= deadline:
            yield False
            return
        sleep(0.2)
