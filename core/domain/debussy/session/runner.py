"""runner: the seam between a session and the harness that runs it (ADR 0090, D2): the port and its types, nothing else.

The port is `AgentRunner`, four verbs and one question; one adapter per harness, flat in this brick: `claude.ClaudeLocal` (Claude Code), `fake.FakeAgent`
(the test double), `local.py` and its supervisor `_supervise.py` common to the real ones.

  launch(l)          a new session of the harness, in its own process group
  send(session, l)   a new run of an existing session
  observe(ref, n)    where the run stands: alive, exit code, what it cost and said so far, its last `n` steps, and once it has
                     ended, the transcript of its session (the one `ref` carries, when the ledger knows it already)
  kill(ref)          SIGTERM the run's process group
  verbatim(ref)      the whole of what the run said and did (every text in full), read again from its stream and never kept; None when
                     its stream is not there
  ready(harness, runner)  why the harness cannot launch (at `runner`, `''` this machine: a local adapter ignores it), in one line for the Director, or "" when it can: the rule a launch is refused
                     by (`LaunchError(why)` says the same words), so the guard and the reason shown are one
  traits()           the harnesses it runs, each with what it is (`Traits`), the one a session that names none runs on first

What crosses the seam is a `Launch`, whose `kit` is in the words of no harness: each adapter translates it. What a harness is that the
brick's rules depend on crosses it too, as `Traits`: a rule asks a trait, never a harness's name, so a new harness is a new adapter
and nothing else (`test_a_harness_is_named_by_its_adapters_alone`).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from debussy.kernel.errors import DomainError, invalid
from debussy.session.model import SEPARATOR, with_files
from debussy.session.places import PlaceKey, Roots, located, well_formed
from debussy.session.stream import Step, Summary
from debussy.session.trace import RunTrace
from debussy.session.views import Kit


@dataclass(frozen=True)
class Traits:
    """What a harness is, said once by its adapter. `harness`: its key, the word an agent's file and the ledger keep; `name`: what a
    person calls its CLI. `own_id`: it gives a session an id of its own, which a resume goes by (ADR 0090, D6). `models`: its models and
    efforts are the ones Debussy names (the instance's default model, those an agent's settings offer). `holds_birth`: a resume keeps
    the system prompt of the session's birth. `unheld`: what a Kit declares that it does not hold (D7), among `pattern` (a denied tool
    with an argument), `connector` (the MCP servers, which it reads nothing of either), `hook` (the hooks of an agent, ADR 0118), `plugin` (the plugins of a Kit) and `relief` (it reads no context fill)."""

    harness: str
    name: str
    own_id: bool = False
    models: bool = True
    holds_birth: bool = True
    unheld: tuple[str, ...] = ()


@dataclass(frozen=True)
class Launch:
    """One run. `session`: the ledger's session uuid (the id a new Claude session is given); `run`: the run's id, which names
    its files. `told`: what the run is told, the batch of pending messages: each one's text and its files as keys of place (never
    paths: the adapter reads them at their path, `text(locate)`)."""

    session: str
    run: str
    told: tuple[tuple[str, tuple[PlaceKey, ...]], ...]
    cwd: PlaceKey  # a key of place (`runtime:work/224`, `local:srv/x`, `""`), never a path: the adapter resolves it with its roots
    model: str
    effort: str = ""
    harness: str = ""  # the harness the session runs on, fixed at its birth: which adapter takes the run (`Harnesses`)
    kit: Kit | None = None  # what the session is given to run on, in no harness's words (ADR 0090): the adapter translates it
    runner: str = ""  # the runner the session works at (ADR 0106), fixed at its birth: `''` this machine, the Hub's
    token: str = ""  # the run's own token, born at the launch and given to the work (`DEBUSSY_TOKEN`); the ledger keeps its hash only
    args: tuple[str, ...] = ()  # of a row before the kit: what its starter added to each run's command line, passed as it gave it

    def text(self, locate: Callable[[str], str]) -> str:
        """What the run is told, each file listed at the path `locate` gives its key."""
        return SEPARATOR.join(with_files(body, [locate(k) for k in keys]) for body, keys in self.told)

    @property
    def prompt(self) -> str:
        """The text with the keys as they are written (what a test reads; an adapter calls `text`)."""
        return self.text(lambda k: k)

    def __post_init__(self) -> None:
        keys = [("cwd", self.cwd)]
        keys += [("fichier joint", k) for _, files in self.told for k in files]
        keys += [(f"skill {n}", k) for n, k in (self.kit.folders if self.kit else {}).items()]
        keys += [(f"plugin {n}", k) for n, k in (self.kit.plugins if self.kit else {}).items()]
        for what, k in keys:
            if not well_formed(k):
                raise invalid("PLACE", f"{what} {k!r} : une clé de lieu (`racine:relatif`) est attendue, jamais un chemin absolu")


@dataclass(frozen=True)
class Ref:
    """A run already started: its id, the pid of its supervisor (a process group leader), the session it belongs to, and where the
    harness keeps that session's transcript, once the ledger knows it."""

    run: str
    pid: int | None = None
    session: str = ""
    transcript: PlaceKey | None = None  # a key of place: the adapter that finds it keys it, the one that reads it locates it
    harness: str = ""  # the harness of its session: which adapter reads and stops it (`Harnesses`)
    native: str = ""  # the id the harness gave the session, when the ledger knows it: where a harness that chooses its own id keeps it
    runner: str = ""  # the runner the session works at (ADR 0106): `''` this machine, the Hub's


@dataclass(frozen=True)
class Events:
    alive: bool
    exit_code: int | None = None  # None: the run has not ended, or left no exit code
    summary: Summary = field(default_factory=Summary)
    steps: tuple[Step, ...] = ()
    transcript: PlaceKey | None = None
    trace: RunTrace = field(default_factory=RunTrace)
    native: str = ""  # the id the harness gave the session, as soon as the run says it ("": not yet, or a harness that takes ours)
    waiting: bool = False  # a run at a runner whose order is not taken yet (ADR 0106): it is `starting`, and nothing says more
    slept_s: float | None = None  # seconds the machine slept during the run, where the adapter measures it (None: unknown)
    withdrawn: str = ""  # why a run at a runner will not run (its order cancelled, or refused): it fails as a launch that failed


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
    def verbatim(self, ref: Ref) -> RunTrace | None: ...
    def ready(self, harness: str, runner: str = "") -> str: ...
    def traits(self) -> Sequence[Traits]: ...
