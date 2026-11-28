"""runner: the seam between a session and the harness that runs it (ADR 0090, D2): the port and its types, nothing else.

The port is `AgentRunner`, four verbs and one question; one adapter per harness, flat in this brick: `claude.ClaudeLocal` (Claude Code), `fake.FakeAgent`
(the test double), the supervisor `_supervise.py` common to the real ones.

  launch(l)          a new session of the harness, in its own process group
  send(session, l)   a new run of an existing session
  observe(ref, n)    where the run stands: alive, exit code, what it cost and said so far, its last `n` steps, and once it has
                     ended, the transcript of its session (the one `ref` carries, when the ledger knows it already)
  kill(ref)          SIGTERM the run's process group
  ready(harness)     why the harness cannot launch, in one line for the Director, or "" when it can: the rule a launch is refused
                     by (`LaunchError(why)` says the same words), so the guard and the reason shown are one

What crosses the seam is a `Launch`, whose `kit` is in the words of no harness: each adapter translates it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from debussy.kernel.errors import DomainError, invalid
from debussy.session.places import Roots, located, well_formed
from debussy.session.stream import Step, Summary
from debussy.session.trace import RunTrace
from debussy.session.views import Kit


@dataclass(frozen=True)
class Launch:
    """One run. `session`: the ledger's session uuid (the id a new Claude session is given); `run`: the run's id, which names
    its files. `prompt`: what the run is told (the batch of pending messages)."""

    session: str
    run: str
    prompt: str
    cwd: str  # a key of place (`runtime:work/224`, `local:srv/x`, `""`), never a path: the adapter resolves it with its roots
    model: str
    effort: str = ""
    harness: str = "claude"  # the harness the session runs on, fixed at its birth: which adapter takes the run (`Harnesses`)
    kit: Kit | None = None  # what the session is given to run on, in no harness's words (ADR 0090): the adapter translates it
    args: tuple[str, ...] = ()  # of a row before the kit: what its starter added to each run's command line, passed as it gave it

    def __post_init__(self) -> None:
        if not well_formed(self.cwd):
            raise invalid("PLACE", f"cwd {self.cwd!r} : une clé de lieu (`racine:relatif`) est attendue, jamais un chemin absolu")


@dataclass(frozen=True)
class Ref:
    """A run already started: its id, the pid of its supervisor (a process group leader), the session it belongs to, and where the
    harness keeps that session's transcript, once the ledger knows it."""

    run: str
    pid: int | None = None
    session: str = ""
    transcript: str | None = None
    harness: str = "claude"
    native: str = ""  # the id the harness gave the session, when the ledger knows it: where a harness that chooses its own id keeps it


@dataclass(frozen=True)
class Events:
    alive: bool
    exit_code: int | None = None  # None: the run has not ended, or left no exit code
    summary: Summary = field(default_factory=Summary)
    steps: tuple[Step, ...] = ()
    transcript: str | None = None
    trace: RunTrace = field(default_factory=RunTrace)
    native: str = ""  # the id the harness gave the session, as soon as the run says it ("": not yet, or a harness that takes ours)


class LaunchError(Exception):
    """A launch that started nothing: `why` is the one line that says so."""

    def __init__(self, why: str):
        super().__init__(why)
        self.why = why


def at(key: str, roots: Roots) -> str:
    """Where an adapter runs a launch: its `cwd` key as a path on this machine; a key it cannot read is a launch that starts nothing."""
    try:
        return located(key, roots)
    except DomainError as e:
        raise LaunchError(e.why) from e


class AgentRunner(Protocol):
    def launch(self, launch: Launch) -> Ref: ...
    def send(self, session: str, launch: Launch) -> Ref: ...
    def observe(self, ref: Ref, steps: int = 0) -> Events: ...
    def kill(self, ref: Ref) -> None: ...
    def ready(self, harness: str) -> str: ...
