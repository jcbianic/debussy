"""rules: what `Boards.rules` returns, a board's rules on its active definition read once, judging in the views that cross the brick's
interface: `Rules.cards` judges a card on its facts (`model.Facts`) by the cycle of its cards (`definition.Cycle`: its states, its end states
among them, its card types), `Rules.columns` groups their states for the console, and `CycleRules.doing` weighs a card's activity by
the board's `[activity]` (the board's, not the cycle's: ADR 0024, D14). A card asks for them once, then judges as often as it needs on what was
read. The rules themselves are `definition`'s and `model`'s; this module builds the brick's views, which name its store's entry and Session's view, so it
stays outside the pure rules' import contract."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property

from debussy.agent import Agent, parse_agent
from debussy.board import definition, prompts
from debussy.board import model as d
from debussy.board.views import (
    Allowed,
    ArtifactTypeView,
    Asked,
    CardTypeView,
    ColumnView,
    DecisionView,
    DemandedView,
    JournalKindView,
    MoveView,
    Orchestration,
    RetypeView,
    RoutineView,
    StateView,
    StepView,
    WaitingView,
)
from debussy.kernel.errors import DomainError, invalid, refused
from debussy.kernel.instance import Archive


def core_agent(id: str) -> Agent | None:
    """The core's declaration of an agent of a board's assignments, with its function, None for one it does not declare (ADR 0032)."""
    said = {
        d.MASTER_ROLE: prompts.INSTRUCTIONS,
        d.AUTHOR_ROLE: prompts.AUTHORING,
        d.ORCHESTRATOR_ROLE: prompts.ORCHESTRATION,
        d.LANE_ORCHESTRATOR_ROLE: prompts.LANE_ORCHESTRATION,
    }.get(id)
    return Agent(id, instructions=said, function=d.CORE_AGENTS[id] or None) if said else None


def core_agents() -> tuple[Agent, ...]:
    """Every role the core declares for a board's assignments (what the Agent brick lists, handed down by `build.py`)."""
    return tuple(r for id in d.CORE_AGENTS if (r := core_agent(id)) is not None)


def declared(x: definition.Definition, id: str) -> Agent | None:
    """What the board declares of the role `id`, read by the Agent brick's grammar; None when it declares nothing of it."""
    table = x.agent(id)
    return parse_agent(id, table, f"agents.{id}", d.FUNCTIONS, line=False) if table is not None else None


def agents_read(x: definition.Definition) -> definition.Definition:
    """`x`, once each role it declares reads by the Agent brick's grammar; else the first mistake, with its place."""
    for id, _ in x.agents:
        try:
            declared(x, id)
        except DomainError as e:
            raise invalid("DEFINITION", e.why) from None
    return x


class CycleRules:
    """The rules of a board's cycle of cards, or of lanes, judging a card (a lane) on its facts (`definition.Cycle`), in the interface's
    views. Its states and its types are drawn once, however many it judges."""

    def __init__(
        self,
        board: str,
        x: definition.Definition,
        cycle: definition.Cycle,
        briefed: Callable[[str, definition.Definition, d.CardType], str] = prompts.orchestration,
        chance: d.Draw = d.weighted,
        archive: Archive | None = None,
    ):
        """`board`: the board's id; `x`: its definition, which an orchestrator's brief describes; `cycle`: the cycle judged; `briefed`:
        what the orchestrator of a type of this cycle is told first; `chance`: how a post draws the agent of an assignment; `archive`:
        the instance's `[archive]`, whose archivist holds the stage master's post at the final states that name none (ADR 0055)."""
        self._board, self._x, self._cycle, self._briefed, self._chance = board, x, cycle, briefed, chance
        self._archive = archive

    @property
    def board_name(self) -> str:
        """The name of the board these rules are read from."""
        return self._x.name

    @property
    def board_icon(self) -> str:
        """The icon of the board these rules are read from (a name of Lucide's)."""
        return self._x.icon

    @property
    def start(self) -> str:
        """The state a card is born in."""
        return self._cycle.start

    @cached_property
    def states(self) -> list[StateView]:
        """The board's states, in order: where a card is born, whence it enters each, what it takes, and its end states (`end`)."""
        return [StateView.of(s, self._cycle) for s in self._cycle.states]

    @cached_property
    def _types(self) -> dict[str, CardTypeView]:
        return {t.id: CardTypeView.of(t, self._cycle) for t in [*self._cycle.types, d.OFF]}

    def admit(self, facts: d.Facts, to: str) -> None:
        """A card with these facts may enter `to`, or the refusal says why (`definition.Cycle.admit`)."""
        self._cycle.admit(facts, to)

    def moves(self, facts: d.Facts) -> list[MoveView]:
        """Each state but the card's, with why it may not enter it now (`refused`; empty: it may): what the console offers is what
        `admit` then lets through."""
        return [MoveView(state=s.id, label=s.label, refused=why) for s, why in self._cycle.moves(facts)]

    def awaited(self, facts: d.Facts) -> list[DecisionView]:
        """The decisions the card awaits (`definition.Cycle.awaited`)."""
        return [DecisionView.of(x) for x in self._cycle.awaited(facts)]

    def allow(self, facts: d.Facts, decision: str, option: str, note: str, director: bool) -> Allowed:
        """A decision the card may be given, or refused (`definition.Cycle.allow`)."""
        x, o = self._cycle.allow(facts, decision, option, note, director)
        return Allowed(decision=x.id, label=x.label, option=o.id, option_label=o.label, green=o.green)

    def allow_write(self, facts: d.Facts, kind: str, author: str, to: int = 0) -> JournalKindView:
        """A kind of line the card's journal takes from an author of this kind, naming the line it answers (`to`), or refused
        (`definition.Cycle.allow_write`)."""
        return JournalKindView.of(self._cycle.allow_write(facts, kind, author, to))

    def waiting(self, facts: d.Facts) -> list[WaitingView]:
        """The lines of the card's journal that wait for an answer (`definition.Cycle.waiting`), in the journal's order."""
        return [WaitingView.of(w) for w in self._cycle.waiting(facts)]

    @property
    def weighed(self) -> tuple[str, ...]:
        """The kinds of line, besides the core's, that a card's journal is read for to know what waits (`definition.Cycle.weighed`)."""
        return self._cycle.weighed

    def doing(
        self,
        facts: d.Facts,
        awaited: Sequence[DecisionView],
        asked: Sequence[WaitingView],
        works: d.Works,
        *,
        at: Mapping[int, str],
        entered: str,
        now: str,
        spoke: str = "",
        opened: Sequence[int] = (),
    ) -> d.Doing:
        """What a card with these facts is doing now (`model.Activity.doing`): its activity, since when, whether it is late. It is
        `done` at an end state of this cycle; it `asks` for the lines it `asked` that he may answer and `awaits`
        the decisions only he takes among those it `awaited` (`awaited` and `waiting`, which the caller has read); `works` is what the card says of
        its orchestrator and its sessions, `at` the stamps of its journal's lines, `entered` when it entered its state. The weighing
        is the board's (`[activity]`), not the cycle's (ADR 0024, D14). `spoke`: when the card last said where it is, or wrote a line of a
        kind its own type declares (`kinds`): it is `stalled` by the board's watch (ADR 0046) unless that is later than its stop. `opened`:
        the places of a questionnaire's open questions, which the card's brick reads: the card `asks` (an interactive session is
        awaited, no verdict), unless something that comes first holds."""
        doing = self._x.activity.doing(
            end=bool(self._cycle.outcome(facts.state)),
            works=works,
            on=[x.on for x in awaited if x.by == d.DIRECTOR_ONLY],
            lines=[w.id for w in asked if w.answerable],
            questions=opened,
            replies=[x.id for x in facts.lines if x.to],
            deposits=facts.deposits,
            at=at,
            entered=entered,
            now=now,
        )
        watch = self._x.watch
        return replace(doing, stalled=watch.stalls(doing.word, doing.since, spoke, now)) if watch else doing

    @property
    def watched(self) -> bool:
        """Whether the board watches its cards (ADR 0046): it has task masters, and a card's `stalled` is worth computing."""
        return self._x.watch is not None

    def kinds(self, facts: d.Facts) -> tuple[str, ...]:
        """The kinds of line the card's own type declares: a line of one says where the card is, as `progress` does."""
        return tuple(k.id for k in self._cycle.type_of(facts).journal)

    def demand(self, facts: d.Facts, to: str, required: Sequence[str], optional: Sequence[str]) -> Asked:
        """A demand the card may be given for its next step (`to`: "" the next one of its path), or refused (`definition.Cycle.demand`)."""
        state, need, wish = self._cycle.demand(facts, to, required, optional)
        label = next(s.label for s in self._cycle.states if s.id == state)
        t = self._cycle.type_of(facts)
        briefs = [b for x in (*need, *wish) if (a := t.artifact(x)) is not None and (b := d.brief(a))]
        return Asked(state=state, label=label, required=list(need), optional=list(wish), briefs=briefs)

    def ask_steps(self, facts: d.Facts) -> list[StepView]:
        """The steps a demand may aim at for the card (`definition.Cycle.ask_steps`), with their labels."""
        return [StepView(state=s.id, label=s.label, demandable=list(s.demandable)) for s in self._cycle.ask_steps(facts)]

    def demands(self, facts: d.Facts) -> list[DemandedView]:
        """The artifacts demanded for the card, state by state, with whether each is required, deposited, missing (`definition.Cycle.demands`)."""
        labels = {s.id: s.label for s in self._cycle.states}
        types = {a.id: a.label for t in self._cycle.types for a in t.artifacts}
        own = {a.id: a.description for a in self._cycle.type_of(facts).artifacts}
        return [
            DemandedView(
                state=w.state,
                state_label=labels[w.state],
                type=w.type,
                type_label=types.get(w.type, w.type),
                required=w.required,
                deposited=w.deposited,
                missing=w.missing,
                always=w.always,
                description=own.get(w.type, ""),
            )
            for w in self._cycle.demands(facts)
        ]

    def writable(self, facts: d.Facts, author: str) -> list[JournalKindView]:
        """The kinds of line an author of this kind may write to the card's journal on its own: not those that answer another, which
        name the line they answer (`waiting` says which lines, and with what the Director may answer them)."""
        return [JournalKindView.of(k) for k in self._cycle.writable(facts, author)]

    def type(self, type: str = "") -> CardTypeView:
        """A card type of the board ("" its first, the default), or refused: what a new card of it is, what it carries, where it is born
        (`birth`). A board that declares none takes no card (a lane, for the cycle of lanes: none declared, none opens)."""
        noun = self._cycle.noun
        if not self._cycle.types:
            raise refused(
                "NO_TYPE",
                f"le board « {self._cycle.name} » n'a pas encore de type de carte : demandez-en un à son master, une carte ne s'y pose qu'ensuite"
                if noun == "carte"
                else f"le board « {self._cycle.name} » n'a pas de type de lane ([[lanes.types]]) : aucune lane ne s'y ouvre",
            )
        t = self._cycle.type(type)
        if t is None:
            known = ", ".join(y.id for y in self._cycle.types)
            raise invalid("TYPE", f"le board « {self._cycle.name} » n'a pas de type de {noun} {type!r} : {known}")
        return self._types[t.id]

    @property
    def types(self) -> list[CardTypeView]:
        """The types the board declares for this cycle, in order: the first is the default (none declared: none)."""
        return [self._types[t.id] for t in self._cycle.types]

    def type_of(self, facts: d.Facts) -> CardTypeView:
        """The card's type: its own, or `OFF` ("" its id) once the board no longer declares it (`definition.Cycle.type_of`)."""
        return self._types[self._cycle.type_of(facts).id]

    def retype(self, facts: d.Facts, to: str) -> CardTypeView:
        """The type a card with these facts may take, or the refusal says why (`definition.Cycle.retype`)."""
        return self._types[self._cycle.retype(facts, to).id]

    def retypes(self, facts: d.Facts) -> list[RetypeView]:
        """Each type of the board but the card's, with why it may not take it now (`refused`; empty: it may), by `retype`."""
        return [RetypeView(type=t.id, label=t.label, refused=why) for t, why in self._cycle.retypes(facts)]

    def outcome(self, state: str) -> str:
        """How a card at `state` has finished: "success", "failure", or "" (in progress) (`definition.Cycle.outcome`)."""
        return self._cycle.outcome(state)

    def post(self, type: str = "") -> str:
        """What a person reads of the post of the orchestrator of a type of the board ("" its first) (`definition.Cycle.post`)."""
        return self._cycle.post(self._cycle.type_of(d.Facts(type=type)))

    def on_path(self, facts: d.Facts) -> bool:
        """Whether the card stands on its type's path: its type declared, its state on the path (a stray or a card off its type, not)."""
        t = self._cycle.type_of(facts)
        return t is not d.OFF and self._cycle.on_path(t, facts.state)

    def artifact(self, facts: d.Facts, artifact: str) -> ArtifactTypeView:
        """A type of artifact the card's type declares (its group and its form with it), or refused."""
        t = self._cycle.type_of(facts)
        a = t.artifact(artifact)
        if a is None:
            known = ", ".join(y.id for y in t.artifacts) or "aucun"
            raise invalid("ARTIFACT", f"le type « {t.label} » n'a pas de type d'artefact {artifact!r} : {known}")
        return ArtifactTypeView.of(a)

    def orchestration(self, type: str = "") -> Orchestration | None:
        """What a card of this type is given as its orchestrator (its agent, drawn by its post, and its brief), or None when its type
        gives none. Where it works is no rule: the board's `workdir`."""
        t = self._cycle.type_of(d.Facts(type=type))
        if t.orchestrator is None:
            return None
        role = t.orchestrator.draw(self._chance)
        brief = self._briefed(self._board, self._x, t)
        return Orchestration(
            role=role, default=core_agent(role), over=declared(self._x, role), brief=brief, threshold=t.orchestrator.threshold
        )

    def stage(self, state: str) -> Orchestration | None:
        """What the stage master of `state` is given (its agent, drawn by its post, and its brief), or None when the state names none
        or is not the board's (ADR 0040). A final state that names none has the instance's archivist, when it declares one, told after
        `[archive] after` (ADR 0055); a state that names its own keeps it. Where it works is no rule: the board's `workdir`."""
        s = next((s for s in self._cycle.states if s.id == state), None)
        if s is None:
            return None
        if s.master is None:
            if not (self._archive and s.end):
                return None
            return Orchestration(
                role=self._archive.agent,
                brief=prompts.archivist(self._board, self._x),
                after=self._archive.after,
                archiving=True,
                pruning=self._archive.prune,
            )
        brief, role = prompts.stage(self._board, self._x, state), s.master.draw(self._chance)
        return Orchestration(
            role=role,
            default=core_agent(role),
            over=declared(self._x, role),
            brief=brief,
            after=s.master_after,
            threshold=s.master.threshold,
        )

    def watch(self) -> Orchestration | None:
        """What a task master is given (its agent, drawn by the watch's post, its brief, its pool and its threshold), or None when the
        board has no watch (ADR 0046). Where it works is no rule: the board's `workdir`."""
        w = self._x.watch
        if w is None:
            return None
        role = w.master.draw(self._chance)
        return Orchestration(
            role=role,
            default=core_agent(role),
            over=declared(self._x, role),
            brief=prompts.task_master(self._board, self._x, w.pool),
            threshold=w.master.threshold,
            pool=w.pool,
            stalled=w.stalled,
        )


@dataclass(frozen=True)
class Rules:
    """A board's rules, its active definition read once (`Boards.rules`): `cards` judges a card on its facts, and weighs its activity
    by the board's `[activity]` (`cards.doing`); `lanes` judges a lane on its facts by the cycle of its lanes (no state when the board
    declares none); `columns` groups its cards' states for the console, `routines` are the cards it opens by itself (ADR 0041)."""

    columns: list[ColumnView]
    cards: CycleRules
    lanes: CycleRules
    routines: list[RoutineView] = field(default_factory=list)

    @classmethod
    def of(cls, board: str, x: definition.Definition, chance: d.Draw = d.weighted, archive: Archive | None = None) -> Rules:
        """`chance`: how its posts draw the agent of an assignment; `archive`: the instance's, for its cards' final states."""
        return cls(
            columns=[ColumnView.of(c) for c in x.columns],
            cards=CycleRules(board, x, x.cards, chance=chance, archive=archive),
            lanes=CycleRules(board, x, x.lanes, prompts.lane_orchestration, chance),
            routines=[RoutineView.of(y) for y in x.routines],
        )

    @classmethod
    def none(cls) -> Rules:
        """The rules of a card on no board: no state, so no end state, and the default weighing of activity (`awaits` first, never
        late). A board that does not read has none: asking its rules is refused."""
        return cls.of("", definition.Definition("", definition.Cycle("", (), ""), ()))
