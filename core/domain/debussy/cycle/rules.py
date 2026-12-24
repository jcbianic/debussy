"""rules: a cycle's judgement read once, in the views that cross the module's interface (`CycleRules`): it judges a card on
its facts (`model.Facts`) by its cycle (`judge.Cycle`: its states, its end states among them, its types) and weighs its activity by its
board's `[activity]` and `[watch]` (the board's, not the cycle's), and holds its `[targets]` (ADR 0078). `Cycles` is what a board's file gives: the cycle of its
cards and the columns of its cards' states. A card asks for them once, then judges as often as it
needs on what was read."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from functools import cached_property
from typing import Literal

from debussy.cycle import judge
from debussy.cycle import model as d
from debussy.cycle.course import shape, spare
from debussy.cycle.views import (
    Allowed,
    ArtifactTypeView,
    Asked,
    CardTypeView,
    ColumnView,
    DecisionView,
    DemandedView,
    GateView,
    HeldView,
    HoldView,
    JournalKindView,
    MoveView,
    ReasonView,
    RetypeView,
    StageShape,
    StateView,
    StepView,
    WaitingView,
)
from debussy.kernel.errors import invalid, refused


class CycleRules:
    """The rules of a board's cycle of cards, judging a card on its facts (`judge.Cycle`), in the interface's
    views. Its states and its types are drawn once, however many it judges."""

    def __init__(
        self,
        cycle: judge.Cycle,
        activity: d.Activity | None = None,
        watch: d.Watch | None = None,
        targets: d.Targets | None = None,
    ):
        """`cycle`: the cycle judged; `activity`: how its board weighs a card's activity (`[activity]`, the board's, not the cycle's;
        None: the default weighing); `watch`: its board's watch (ADR 0046; None: none); `targets`: its board's (ADR 0078; None: none)."""
        self._cycle, self._activity, self._watch = cycle, activity or d.Activity(), watch
        self._targets = targets if targets is not None else d.Targets()  # not `or`: `usual` alone is a falsy `Targets` to keep
        self._courses: dict[str, list[StageShape]] = {}

    @property
    def targets(self) -> d.Targets:
        """The board's targets (ADR 0078), which a card sets its figures against: the rule is the value's (`Targets.gaps`)."""
        return self._targets

    @property
    def start(self) -> str:
        """The state a card is born in."""
        return self._cycle.start

    @cached_property
    def states(self) -> Sequence[StateView]:
        """The board's states, in order: where a card is born, whence it enters each, what it takes, and its end states (`end`)."""
        return [StateView.of(s, self._cycle) for s in self._cycle.states]

    def sort(self, state: str) -> d.Sort:
        """The order its board gives the cards at `state` (card 84); newest first when the state declares none or is not one."""
        return next((s.sort for s in self._cycle.states if s.id == state), d.Sort())

    @cached_property
    def _types(self) -> dict[str, CardTypeView]:
        return {t.id: CardTypeView.of(t, self._cycle) for t in [*self._cycle.types, d.OFF]}

    def course(self, facts: d.Facts) -> list[StageShape]:
        """The shape of the course of the card's type (`course.shape`): its stages cut by its decisions, the decisions before the state
        each opens, the place of each type of artifact. Drawn once per type; a card fills it with what it lived."""
        t = self._cycle.type_of(facts)
        if t.id not in self._courses:
            self._courses[t.id] = shape(self._cycle, t)
        stages = [x.model_copy(deep=True) for x in self._courses[t.id]]
        spare(stages, t, facts)
        return stages

    def admit(self, facts: d.Facts, to: str) -> None:
        """A card with these facts may enter `to`, or the refusal says why (`judge.Cycle.admit`)."""
        self._cycle.admit(facts, to)

    def moves(self, facts: d.Facts) -> list[MoveView]:
        """Each state but the card's, with why it may not enter it now (`refused`; empty: it may): what the console offers is what
        `admit` then lets through."""
        return [MoveView(state=s.id, label=s.label, refused=why) for s, why in self._cycle.moves(facts)]

    def gates(self, facts: d.Facts) -> list[GateView]:
        """The gate of each state ahead of the card: open, or who holds it and what is missing (`judge.Cycle.gates`)."""
        return [
            GateView(
                state=g.state.id,
                label=g.state.label,
                open=not g.holds,
                holds=[HoldView(who=h.who, what=h.what, briefs=list(h.briefs)) for h in g.holds],  # type: ignore[arg-type]
            )
            for g in self._cycle.gates(facts)
        ]

    @property
    def sub_card_gates(self) -> frozenset[str]:
        """The states whose gate reads the sub-cards (`judge.Cycle._reads_children`): what a card given a new sub-card is told again."""
        return frozenset(s.id for s in self._cycle.states if self._cycle._reads_children(s))

    def reunion(self, facts: d.Facts) -> list[tuple[str, str, str, tuple[str, ...]]]:
        """The gates open now that read the linked cards (`judge.Cycle.reunion`), each as its state, its label, what it asks of them and,
        for a gate that reads no sub-card, the states it asks of the cards that block the card."""
        found = []
        for s in self._cycle.reunion(facts):
            kids = [c for c in s.when if isinstance(c, d.ChildrenEnded | d.ChildrenDecided)]
            blocked = [c for c in s.when if isinstance(c, d.Blocked) and facts.blockers]
            what = " et ".join(self._cycle.describe(c) for c in s.when if c in kids or c in blocked)
            found.append((s.id, s.label, what, () if kids else tuple(c.state for c in blocked)))
        return found

    def owed(self, facts: d.Facts) -> list[tuple[str, str, int]]:
        """The pieces the card's handler owes (`judge.Cycle._owed`), each as what waits for it, its label and the place of the line it must
        be deposited after (0: absent): what a handler at rest is told once (card 461)."""
        return [(o.awaits, o.label, o.after) for o in self._cycle._owed(facts)]

    def awaited(self, facts: d.Facts) -> list[DecisionView]:
        """The decisions the card awaits (`judge.Cycle.awaited`), each on its pieces: what it covers on this card (`model.pieces`)."""
        t = self._cycle.type_of(facts)
        return [DecisionView.of(x, d.pieces(t, x, facts)) for x in self._cycle.awaited(facts)]

    def validating(self, facts: d.Facts) -> bool:
        """Whether the card is at its validation: the decision its board takes last is awaited or taken, or the card ended in success
        (`judge.Cycle._validating`)."""
        return self._cycle._validating(facts)

    def held(self, facts: d.Facts) -> list[HeldView]:
        """The decisions asked and not receivable, each with why (`judge.Cycle.held`)."""
        t = self._cycle.type_of(facts)
        return [
            HeldView(**DecisionView.of(x, d.pieces(t, x, facts)).model_dump(), reasons=[ReasonView(**asdict(r)) for r in why])
            for x, why in self._cycle.held(facts)
        ]

    def due(self, facts: d.Facts) -> list[DecisionView]:
        """The decisions the card is due: its handler must deposit their pieces first (`judge.Cycle.due`)."""
        return [DecisionView.of(x) for x in self._cycle.due(facts)]

    def allow(self, facts: d.Facts, decision: str, option: str, note: str) -> Allowed:
        """A decision the card may be given, or refused (`judge.Cycle.allow`)."""
        x, o = self._cycle.allow(facts, decision, option, note)
        return Allowed(decision=x.id, label=x.label, option=o.id, option_label=o.label, green=o.green)

    def allow_write(self, facts: d.Facts, kind: str, author: str, to: int = 0) -> JournalKindView:
        """A kind of line the card's journal takes from an author of this kind, naming the line it answers (`to`), or refused
        (`judge.Cycle.allow_write`)."""
        return JournalKindView.of(self._cycle.allow_write(facts, kind, author, to))

    def waiting(self, facts: d.Facts) -> list[WaitingView]:
        """The lines of the card's journal that wait for an answer (`judge.Cycle.waiting`), in the journal's order."""
        return [WaitingView.of(w) for w in self._cycle.waiting(facts)]

    @property
    def weighed(self) -> tuple[str, ...]:
        """The kinds of line, besides the core's, that a card's journal is read for to know what waits (`judge.Cycle.weighed`)."""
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
        session: str = "",
        told: str = "",
    ) -> d.Doing:
        """What a card with these facts is doing now (`model.Activity.doing`): its activity, since when, whether it is late. It is
        `done` at an end state of this cycle; it `asks` for the lines it `asked` that he may answer and `awaits`
        the decisions only he takes among those it `awaited` (`awaited` and `waiting`, which the caller has read); `works` is what the card says of
        its handler and its sessions, `at` the stamps of its journal's lines, `entered` when it entered its state. The weighing
        is the board's (`[activity]`), not the cycle's. `spoke`: when the card last said where it is, or wrote a line of a
        kind its own type declares (`kinds`): it is `stalled` by the board's watch (ADR 0046) unless that is later than its stop. `opened`:
        the places of a questionnaire's open questions, which the card's brick reads: the card `asks` (an interactive session is
        awaited, no verdict), unless something that comes first holds. `told`: the stamp of the Director's last message to the handler (empty: none), after which a verdict is awaited from the handler's rest."""
        doing = self._activity.doing(
            end=bool(self._cycle.outcome(facts.state)),
            works=works,
            on=[x.on for x in awaited],
            lines=[w.id for w in asked if w.answerable],
            questions=opened,
            replies=[x.id for x in facts.lines if x.to],
            deposits=facts.deposits,
            at=at,
            entered=entered,
            now=now,
            told=told,
        )
        if doing.word == "idle" and self._cycle.blocked(facts):
            doing = replace(doing, word="blocked")
        who, what, since = self._waits(doing.word, facts, awaited, asked, opened, session, works)
        doing = replace(doing, waits_for=who, waits_on=what, waits_at=since)
        watch = self._watch
        return (
            replace(
                doing,
                stalled=not facts._children_at_work
                and watch._stalls(doing.word, doing.since, spoke, now, works.active + works.sub_waiting + len(works.waits)),
            )
            if watch
            else doing
        )

    def _waits(
        self,
        word: str,
        facts: d.Facts,
        awaited: Sequence[DecisionView],
        asked: Sequence[WaitingView],
        opened: Sequence[int],
        session: str,
        works: d.Works,
    ) -> tuple[str, tuple[d.WaitedOn, ...], str]:
        """Who a card waits for and what (`WaitedOn`), read from what the board already knows (empty: nothing is identified): the Director, for a
        line he may answer, a questionnaire or a decision he alone takes; the queue, for a session that waits its place (`session`: its
        name, or what the card says of what waits (`works.wait`); its handler, once it rests, for the pieces it still owes
        (`judge.Cycle._owed`). A card in line by its rank (`works.turn`) waits for its own session's place."""
        wait = works.wait
        lines = [w.id for w in asked if w.answerable]
        if word == "asks":
            asked_ = d.WaitedOn(verb="answer", n=lines[0]) if lines else d.WaitedOn(verb="form", n=opened[0])
            return "director", (asked_,), ""
        if word == "awaits" and awaited:
            return "director", (d.WaitedOn(verb="decide", label=awaited[0].label),), ""
        if word == "running":
            return (wait.who, (wait.on,), "") if wait else ("", (), "")
        if word == "queued":
            if wait and wait.who == "queue":
                return "queue", (wait.on,), wait.since
            if works.turn or not (wait or works.sub_waiting):
                return "queue", (d.WaitedOn(verb="run", label=session),), ""
            return (wait.who, (wait.on,), "") if wait else ("queue", (d.WaitedOn(verb="below", label=session),), "")
        if word == "handed":
            state = next((x.label for x in self.states if x.id == facts.state), facts.state)
            return "stage", (d.WaitedOn(verb="stage", label=state),), ""
        if word == "idle" and (on := tuple(x.on for x in self._cycle._owed(facts)) or self._cycle._returned(facts)):
            return "handler", on, ""
        return "", (), ""

    def silences_at(self, word: str, last: str) -> str:
        """The instant a card doing `word` is silent by the board's watch (`d.Watch.silences_at`); empty without a watch, or when it
        is no candidate."""
        return self._watch.silences_at(word, last) if self._watch else ""

    def stalls_at(self, facts: d.Facts, word: str, since: str, spoke: str) -> str:
        """The instant a card doing `word` since `since` is stalled by the board's watch (`d.Watch.stalls_at`); empty without a watch,
        or when it is no candidate, a parent card among them while one of its sub-cards is at work (ADR 0069)."""
        return self._watch.stalls_at(word, since, spoke) if self._watch and not facts._children_at_work else ""

    @property
    def watched(self) -> bool:
        """Whether the board watches its cards (ADR 0046): it has task stewards, and a card's `stalled` is worth computing."""
        return self._watch is not None

    def kinds(self, facts: d.Facts) -> tuple[str, ...]:
        """The kinds of line the card's own type declares: a line of one says where the card is, as `progress` does."""
        return tuple(k.id for k in self._cycle.type_of(facts).journal)

    def question(self, facts: d.Facts) -> tuple[str, ...]:
        """The kind of line the Director answers on the card's type (ADR 0046, D5), the one the core asks him with, then every kind of a
        question and of an answer he may write on it; empty: the type has none."""
        t = self._cycle.type_of(facts)
        q = t.question()
        return (q.id, *(x for k in t.journal if k.answers and d.may_write(k, "director") for x in (k.answers, k.id))) if q else ()

    def demand(self, facts: d.Facts, to: str, required: Sequence[str], optional: Sequence[str], anytime: bool = False) -> Asked:
        """A demand the card may be given for its next step (`to`: "" the next one of its path), or refused (`judge.Cycle.demand`); a wish (`anytime`) has no step and no label."""
        state, need, wish = self._cycle.demand(facts, to, required, optional, anytime)
        label = next((s.label for s in self._cycle.states if s.id == state), "")
        t = self._cycle.type_of(facts)
        briefs = [b for x in (*need, *wish) if (a := t.artifact(x)) is not None and (b := d.brief(a))]
        return Asked(state=state, label=label, required=list(need), optional=list(wish), briefs=briefs)

    def ask_steps(self, facts: d.Facts) -> list[StepView]:
        """The steps a demand may aim at for the card (`judge.Cycle.ask_steps`), with their labels."""
        return [StepView(state=s.id, label=s.label, demandable=list(s.demandable)) for s in self._cycle.ask_steps(facts)]

    def pending(self, facts: d.Facts) -> dict[str, Literal["required", "optional"]]:
        """The artifact types demanded for the card and not served yet, whose step is still ahead of it (`judge.Cycle.ask_steps`): a
        required one before the card enters its step, an optional one never served would else show for ever. A type demanded for
        several steps is required if any demand makes it so."""
        found: dict[str, Literal["required", "optional"]] = {}
        if not (wanted := self._cycle.demands(facts)):
            return found  # most cards: the path ahead of them is not worked out
        ahead = {s.id for s in self._cycle.ask_steps(facts)}
        for w in wanted:
            if (w.state in ahead or w.state == "") and not w.deposited and (w.required or w.type not in found):
                found[w.type] = "required" if w.required else "optional"
        return found

    def demands(self, facts: d.Facts) -> list[DemandedView]:
        """The artifacts demanded for the card, state by state, with whether each is required, deposited, missing (`judge.Cycle.demands`)."""
        labels = {s.id: s.label for s in self._cycle.states}
        types = {a.id: a.label for t in self._cycle.types for a in t.artifacts}
        own = {a.id: a.description for a in self._cycle.type_of(facts).artifacts}
        return [
            DemandedView(
                state=w.state,
                state_label=labels.get(w.state, ""),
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
        (`birth`). A board that declares none takes no card (none declared, none opens)."""
        if not self._cycle.types:
            raise refused(
                "NO_TYPE",
                f"le board « {self._cycle.name} » n'a pas encore de type de carte : demandez-en un à son Board Steward, une carte ne s'y pose qu'ensuite",
            )
        t = self._cycle.type(type)
        if t is None:
            known = ", ".join(y.id for y in self._cycle.types)
            raise invalid("TYPE", f"le board « {self._cycle.name} » n'a pas de type de carte {type!r} : {known}")
        return self._types[t.id]

    @property
    def types(self) -> list[CardTypeView]:
        """The types the board declares for this cycle, in order: the first is the default (none declared: none)."""
        return [self._types[t.id] for t in self._cycle.types]

    def type_of(self, facts: d.Facts) -> CardTypeView:
        """The card's type: its own, or `OFF` ("" its id) once the board no longer declares it (`judge.Cycle.type_of`)."""
        return self._types[self._cycle.type_of(facts).id]

    def retype(self, facts: d.Facts, to: str) -> CardTypeView:
        """The type a card with these facts may take, or the refusal says why (`judge.Cycle.retype`)."""
        return self._types[self._cycle.retype(facts, to).id]

    def parent_type(self, facts: d.Facts) -> CardTypeView | None:
        """The type a split gives the card, None when it keeps its own, or the refusal (`judge.Cycle.parent_type`)."""
        t = self._cycle.parent_type(facts)
        return self._types[t.id] if t else None

    def retypes(self, facts: d.Facts) -> list[RetypeView]:
        """Each type of the board but the card's, with why it may not take it now (`refused`; empty: it may), by `retype`."""
        return [RetypeView(type=t.id, label=t.label, refused=why) for t, why in self._cycle.retypes(facts)]

    def outcome(self, state: str) -> str:
        """How a card at `state` has finished: "success", "failure", or "" (in progress) (`judge.Cycle.outcome`)."""
        return self._cycle.outcome(state)

    def children(self, kids: Sequence[tuple[int, d.Facts]]) -> tuple[d.Child, ...]:
        """The sub-cards as their parent's board reads them, from each one's number and facts (`judge.Cycle.children`)."""
        return self._cycle.children(kids)

    def lost(self, facts: d.Facts) -> tuple[int, ...]:
        """The cards that block it and will not arrive (`judge.Cycle.lost`)."""
        return self._cycle.lost(facts)

    def waits(self, facts: d.Facts) -> tuple[d.Blocker, ...]:
        """The cards it waits for (`judge.Cycle.waits`)."""
        return self._cycle.waits(facts)

    def arrived(self, facts: d.Facts) -> tuple[int, ...]:
        """The cards blocking it that are where it asks them to be (`judge.Cycle.arrived`)."""
        return self._cycle.arrived(facts)

    def unblocks(self, facts: d.Facts, other: d.Facts, card: int) -> tuple[int, ...] | None:
        """What the verdict `card` awaits frees of a card it blocks (`judge.Cycle.unblocks`)."""
        return self._cycle.unblocks(facts, other, card)

    def blockers(self, cards: Sequence[tuple[int, str, bool]]) -> tuple[d.Blocker, ...]:
        """The cards that block a card as their board reads them, from each one's number, state and whether it is archived."""
        return self._cycle.blockers(cards)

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
        return ArtifactTypeView.of(a, index=[y.id for y in t.artifacts].index(a.id), gates=self._cycle._gated(t)[a.id])


@dataclass(frozen=True)
class Cycles:
    """What a board's file gives of its cycles, read once: `cards` judges a card on its facts, and weighs its activity by the board's
    `[activity]` (`cards.doing`); `columns` groups its cards' states for the console."""

    columns: Sequence[ColumnView]
    cards: CycleRules

    @classmethod
    def of(
        cls,
        cards: judge.Cycle,
        columns: Sequence[d.Column] = (),
        activity: d.Activity | None = None,
        watch: d.Watch | None = None,
        targets: d.Targets | None = None,
    ) -> Cycles:
        """The cycle of a board's cards, its `activity` and its `watch` weighing them, its `targets` setting their figures."""
        return cls(
            columns=[ColumnView.of(c) for c in columns],
            cards=CycleRules(cards, activity, watch, targets),
        )

    @classmethod
    def none(cls) -> Cycles:
        """The cycles of a card on no board: no state, so no end state, and the default weighing of activity (`awaits` first, never
        late)."""
        return cls.of(judge.Cycle("", (), ""))
