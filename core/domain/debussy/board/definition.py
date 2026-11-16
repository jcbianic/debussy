"""definition: what a board's file declares, read whole (`Definition`), pure: the cycle of its cards and the cycle of its lanes (the module
Cycle's `Cycle`), its columns, how it weighs its cards' activity, the agents it declares, its routines (`Routine`, ADR 0041), its presets,
its test steps and its repositories. `changed` says what a new definition did to a board's states. The file is read into it by
`grammar.parse`."""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from typing import Any

from debussy.board.model import DEFAULT_ICON, MASTER_POST
from debussy.cycle import Activity, Column, Cycle, Post, Watch


def state_lines(text: str) -> list[int]:
    """The line (from 1) of each `[[states]]` header of a definition's text, in order: where an editor puts its cursor for a state."""
    return [text.count("\n", 0, m.start()) + 1 for m in re.finditer(r"^[ \t]*\[\[states\]\]", text, re.M)]


@dataclass(frozen=True)
class Routine:
    """A card the board opens by itself (ADR 0041): `every` minutes apart, of `type` (empty: the board's first), with this `title` and
    `brief`, when the conditions hold: the account's `quota` at worst this level, at least `places` places left (empty, 0: no condition)."""

    id: str
    label: str
    every: int
    title: str
    type: str = ""
    brief: str = ""
    quota: str = ""
    places: int = 0


@dataclass(frozen=True)
class Preset:
    """A named set of settings of a board's pace (ADR 0054), applied at once: the board's `capacity` (None: not named, 0: no limit),
    the capacity of the states it names (`states`; 0 lifts it) and, when `paused` is not None, the states paused: the others resumed."""

    id: str
    label: str
    capacity: int | None = None
    states: tuple[tuple[str, int], ...] = ()
    paused: tuple[str, ...] | None = None

    def holds(self, capacity: int, by_state: Mapping[str, int], paused: Collection[str]) -> bool:
        """Whether the settings read (`capacity`, `by_state`, the `paused` states) are still what this preset says on what it names."""
        return (
            (self.capacity is None or self.capacity == capacity)
            and all(by_state.get(s, 0) == n for s, n in self.states)
            and (self.paused is None or set(self.paused) == set(paused))
        )


@dataclass(frozen=True)
class TestStep:
    """One step of the suite `debussy test` runs for the board's cards (ADR 0052, D7): `argv`, its command split like a shell would and run
    without one, in `cwd` (relative to the repository's root, empty: the root); `heavy`: it goes through the queue."""

    __test__ = False  # not a test of pytest's

    id: str
    argv: tuple[str, ...]
    cwd: str = ""
    heavy: bool = False


@dataclass(frozen=True)
class Repository:
    """A repository a board's cards move forward (ADR 0056): its `id` (a word, which names it in the board), `repository` (owner/name), its `role`
    (what is found in it, one line, for the agents), and whether it is the board's `default` one."""

    id: str
    repository: str
    role: str = ""
    default: bool = False


@dataclass(frozen=True)
class Definition:
    """A board as its file declares it, checked whole: the cycle of its cards (`cards`: its states, the one a card is born in, its end
    states, its card types, the implicit one when the file gives none), its `columns`, always filled (a column per state when the file
    gives none), how it weighs its cards' `activity` (the board's, not a cycle's: ADR 0024, D14) and the cycle of its `lanes` (empty when
    the file has no `lanes`: the board opens none)."""

    name: str
    cards: Cycle
    columns: tuple[Column, ...]
    description: str = ""
    master: Post | None = MASTER_POST  # its Board Master's post (ADR 0042); None: `master = false`, it has none
    repositories: tuple[Repository, ...] = ()  # none: the default one is the instance's Product, which the file does not name
    icon: str = DEFAULT_ICON
    color: str = ""  # empty: none
    is_self: bool = False  # the board of the instance itself (`self = true`): one at most in an instance, which the Board service holds
    activity: Activity = field(default_factory=Activity)
    agents: tuple[tuple[str, dict[str, Any]], ...] = ()  # the agents it declares for its assignments, as their tables say them: read as
    # agents by the Agent brick's grammar (`rules.declared`), each completing the instance's and the core's of its id
    lanes: Cycle = field(default_factory=lambda: Cycle("", (), "", noun="lane"))
    routines: tuple[Routine, ...] = ()
    presets: tuple[Preset, ...] = ()  # the named sets of settings of its pace the Director applies (ADR 0054)
    watch: Watch | None = None  # its task masters' post, its pool and its threshold (ADR 0046); None: no task master
    model: str = ""  # the core's model its file takes (`model = "poste"`, ADR 0051); empty: it declares its own definition
    tests: tuple[TestStep, ...] = ()  # the steps `debussy test` runs for its cards, in order (`[[test]]`, ADR 0052); none: the default's
    legacy_repository: bool = False  # the file says `[board] repository`, the former form, read as one default repository: to migrate
    decided_by: tuple[str, ...] = ()  # where a decision of its file still says `by`, the former form (ADR 0065, D6): to remove

    @property
    def default_repository(self) -> str:
        """The default repository's owner/name; empty when the file names none (the instance's Product is it)."""
        return next((r.repository for r in self.repositories if r.default), "")

    @property
    def migration(self) -> str:
        """What a file that says `[board] repository` is to say instead: its `[[repositories]]`; empty when it says it the new way."""
        if not self.legacy_repository:
            return ""
        r = self.repositories[0]
        return f'[[repositories]]\nid = "{r.id}"\nrepository = "{r.repository}"\ndefault = true\n'

    def agent(self, id: str) -> dict[str, Any] | None:
        """The table in which the board declares the agent `id`, None when it declares nothing of it."""
        return next((r for i, r in self.agents if i == id), None)

    def posts(self) -> list[tuple[str, Post]]:
        """Every post the board gives, in its file's order, each with what a person reads of it (ADR 0042, D3)."""
        found = [("Board Master", self.master)] if self.master else []
        found += [(stage_post(s.label), s.master) for s in self.cards.states if s.master]
        found += [(self.cards.post(t), t.orchestrator) for t in self.cards.types if t.orchestrator]
        found += [(self.lanes.post(t), t.orchestrator) for t in self.lanes.types if t.orchestrator]
        found += [("Task Master", self.watch.master)] if self.watch else []
        return found


def repositories_of(x: Definition, product: str) -> tuple[Repository, ...]:
    """The repositories of a board: its file's, or the instance's Product alone when its file names none (none without a Product)."""
    return x.repositories or ((Repository("product", product, "", True),) if product else ())


def stage_post(label: str) -> str:
    """What a person reads of the Stage Master's post of a state, by its label (`Definition.posts`)."""
    return f"Stage Master de l'état « {label} »"


def changed(before: Definition | None, after: Definition) -> str:
    """What a new definition did to a board's states, a word each: the states it gained (`+review`), then those it lost (`-qa`); empty
    when it kept them all (it changed a label, a rule, a role…). What the journal's `defined` line says. `before`
    None: the definition it replaces no longer reads, so nothing is compared."""
    if before is None:
        return ""
    old, new = [s.id for s in before.cards.states], [s.id for s in after.cards.states]
    return " ".join([*(f"+{s}" for s in new if s not in old), *(f"-{s}" for s in old if s not in new)])
