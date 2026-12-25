"""definition: what a board's file declares, read whole (`Definition`), pure: the cycle of its cards (the module
Cycle's `Cycle`), its columns, how it weighs its cards' activity, its routines (`Routine`, ADR 0041), its presets,
its test steps and its repositories. `changed` says what a new definition did to a board's states. The file is read into it by
`grammar.parse`."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from functools import cached_property

from debussy.artifact import ArtifactType
from debussy.board import poste
from debussy.board.model import DEFAULT_ICON, STEWARD_POST
from debussy.cycle import Activity, Column, Cycle, Cycles, Post, Targets, Watch


@dataclass(frozen=True)
class Arms:
    """What a routine's card may arm (card 670): an issue of the board's issue group `group`, into a card of `type`."""

    group: str
    type: str


@dataclass(frozen=True)
class Routine:
    """A card the board opens by itself (ADR 0041): `every` minutes apart, of `type` (empty: the board's first), with this `title` and
    `brief`, when the conditions hold: the account's `quota` at worst this level, at least `places` places left (empty, 0: no condition), and, if `empty`,
    only when every card of the board is done or archived. `on` false: it is born switched off, and opens nothing until switched on.
    `arms`: what its card may arm; with it, the routine is bounded by the instance's `[routines] live`."""

    id: str
    label: str
    every: int
    title: str
    type: str = ""
    brief: str = ""
    quota: str = ""
    places: int = 0
    empty: bool = False
    on: bool = True
    arms: Arms | None = None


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
    without one, in `cwd` (relative to the repository's root, empty: the root); `heavy`: it goes through the queue; `report`: the file
    it writes, relative to `cwd`, the report of named numbers the card's measure keeps (ADR 0072, D5), empty: none."""

    __test__ = False

    id: str
    argv: tuple[str, ...]
    cwd: str = ""
    heavy: bool = False
    report: str = ""


@dataclass(frozen=True)
class Recipe:
    """A command the board names once (`[[recipes]]`, ADR 0099) and its artifact types cite by `recipe =`: `argv`, split like a shell
    would and run without one, in `cwd` of the work folder of `repository` (empty: the default one); `ready`, the seconds a server
    it launches has to answer (0: the Chantier's default). A recipe that a captures or a file cites has `{out}` in `argv`."""

    id: str
    label: str
    argv: tuple[str, ...]
    cwd: str = ""
    repository: str = ""
    ready: int = 0
    skill: str = ""


@dataclass(frozen=True)
class Repository:
    """A repository a board's cards move forward (ADR 0056): its `id` (a word, which names it in the board), `repository` (owner/name), its `role`
    (what is found in it, one line, for the agents), and whether it is the board's `default` one."""

    id: str
    repository: str
    role: str = ""
    default: bool = False


@dataclass(frozen=True)
class Member:
    """What the board tells one agent of its team (`[team.<agent>]`, ADR 0121): its `instructions`, the text that is the board's and not the agent's."""

    instructions: str = ""


@dataclass(frozen=True)
class Definition:
    """A board as its file declares it, checked whole: the cycle of its cards (`cards`: its states, the one a card is born in, its end
    states, its card types, the implicit one when the file gives none), its `columns`, always filled (a column per state when the file
    gives none), how it weighs its cards' `activity` (the board's, not a cycle's)."""

    name: str
    cards: Cycle
    columns: tuple[Column, ...]
    description: str = ""
    steward: Post | None = STEWARD_POST  # its Board Steward's post (ADR 0042); None: `steward = false`, it has none
    repositories: tuple[Repository, ...] = ()  # none: the default one is the instance's Product, which the file does not name
    icon: str = DEFAULT_ICON
    color: str = ""
    is_self: bool = False  # the board of the instance itself (`self = true`): one at most in an instance, which the Board service holds
    activity: Activity = field(default_factory=Activity)
    routines: tuple[Routine, ...] = ()
    presets: tuple[Preset, ...] = ()
    watch: Watch | None = None
    model: str = ""  # the core's model its file takes (`model = "poste"`, ADR 0051); empty: it declares its own definition
    tests: tuple[TestStep, ...] = ()  # the steps `debussy test` runs for its cards, in order (`[[test]]`, ADR 0052); none: the default's
    requests_for: str = ""  # a post's board: whose requests it holds, `for` ("instance" or "steward:<board>"); empty: it says nothing
    recruits: tuple[str, ...] | None = (
        None  # its team's agents beside its posts' holders (`[board] recruits`, ADR 0079); None: the key is absent
    )
    targets: Targets = field(default_factory=Targets)
    recipes: tuple[Recipe, ...] = ()
    placed: Mapping[str, tuple[str, ...]] = field(
        default_factory=dict
    )  # the recruits each state names (`[[states]] recruits`, ADR 0079 amended), by state id: an intention, no right; none: absent
    produced: Mapping[str, tuple[ArtifactType, ...]] = field(
        default_factory=dict
    )  # the artifact types each state expects (`[[states]] produces`), by state id, each the first card type's that declares it: an expectation no rule of the cycle reads; none: absent
    project: str = ""  # its GitHub project, `owner/<number>` (`[board] project`): data, the core calls no one; empty: none
    statuses: Mapping[str, str] = field(default_factory=dict)
    guide: str = ""
    artifacts_first: tuple[
        str, ...
    ] = ()  # the artifact types its cards read first in each group (`[artifacts] first`); none: the card type's order
    members: Mapping[str, Member] = field(default_factory=dict)
    lots: Post | None = (
        None  # its lot steward's post (`[lots] steward`, card 598, ADR 0123 D7): conversations of their own per lot; None: no steward of lots
    )
    lots_meaning: str = ""  # what a lot means on this board (`[lots] meaning`, ADR 0123 D8): data, told and shown, never read; empty: none

    @cached_property
    def cycles(self) -> Cycles:
        """What it gives of its cycles (`Boards.cycles`): the cycle of its cards, the columns of its cards' states, weighed by its
        `[activity]` and its `[watch]`. Made once for whoever asks: they judge a card on the facts they are given and keep nothing of it."""
        return Cycles.of(self.cards, self.columns, self.activity, self.watch, self.targets)

    @property
    def addressee(self) -> tuple[str, str] | None:
        """Whose requests a post's board holds: `("instance", "")`, or `("steward", <board>)`; None when its file says nothing."""
        return poste.addressed(self.requests_for)

    def posts(self) -> list[tuple[str, Post]]:
        """Every post the board gives, in its file's order, each with the label of what it holds, a state's or a card type's (ADR 0042,
        D3), empty for a post its function says whole. Data, never a sentence: whoever shows it composes it."""
        found = [("", self.steward)] if self.steward else []
        found += [(s.label, s.steward) for s in self.cards.states if s.steward]
        found += [(t.label, t.handler) for t in self.cards.types if t.handler]
        found += [("", self.watch.steward)] if self.watch else []
        found += [("", self.lots)] if self.lots else []
        return found

    def team(self) -> tuple[str, ...]:
        """The board's team (ADR 0079): the agents that hold its posts, each once, in the order of the file, then those `[board] recruits`
        lists that hold none. A file without the key has the holders alone."""
        held = dict.fromkeys(p.agent for _, p in self.posts())
        return tuple(dict.fromkeys([*held, *(self.recruits or ())]))


def repositories_of(x: Definition, product: str) -> tuple[Repository, ...]:
    """The repositories of a board: its file's, or the instance's Product alone when its file names none (none without a Product)."""
    return x.repositories or ((Repository("product", product, "", True),) if product else ())


def changed(before: Definition | None, after: Definition) -> str:
    """What a new definition did to a board's states, a word each: the states it gained (`+review`), then those it lost (`-qa`); empty
    when it kept them all (it changed a label, a rule, a role…). What the journal's `defined` line says. `before`
    None: the definition it replaces no longer reads, so nothing is compared."""
    if before is None:
        return ""
    old, new = [s.id for s in before.cards.states], [s.id for s in after.cards.states]
    return " ".join([*(f"+{s}" for s in new if s not in old), *(f"-{s}" for s in old if s not in new)])
