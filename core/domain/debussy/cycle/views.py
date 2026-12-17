"""views: what the module Cycle answers, pure: a cycle's states, its columns, its types and what each carries (`StateView`, `ColumnView`,
`CardTypeView`, `ArtifactTypeView`, `DecisionView`, `JournalKindView`, `PostView`), and its judgement of a card (`MoveView`,
`GateView`, `RetypeView`, `StepView`, `WaitingView`, `Allowed`, `Asked`, `DemandedView`). A card carries them in its own views."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal

from debussy.artifact import ArtifactType
from debussy.cycle import judge
from debussy.cycle import model as d
from debussy.kernel.views import View


class PostView(View):
    """A post of the board (ADR 0042, D3): its function, and the agent who holds it."""

    function: str
    agent: str
    agent_name: str = ""  # its name, what a person reads: the brick that knows the agents says it (`PostView.named`); its id until then
    tunable: bool = False  # a card type's handler post: its cards are created with a tuning, a harness, a model, an effort (ADR 0115)

    @classmethod
    def of(cls, p: d.Post) -> PostView:
        return cls(function=p.function, agent=p.agent, agent_name=p.agent, tunable=p.tunable)

    def named(self, names: Mapping[str, str]) -> PostView:
        """Its holder by its name (`names`: by id; an id with none stays its own)."""
        self.agent_name = names.get(self.agent) or self.agent
        return self


class StateView(View):
    id: str
    label: str
    start: bool = False  # where a card of the board is born
    sources: list[str] | None = None  # `from`: the states a card may come from; None: any
    when: str = ""  # what it takes to enter, in words; empty: nothing
    end: Literal["", "success", "failure"] = ""  # an end state, a card there is done, and how; empty: none
    fold: bool = False  # the console shows its cards folded to a line by default
    steward: PostView | None = None  # its Stage Steward's post (ADR 0040, 0042); None: none
    demandable: list[str] = []  # the artifact types the Director may demand for entering it (ADR 0044, D4); empty: none

    @classmethod
    def of(cls, s: d.State, x: judge.Cycle) -> StateView:
        return cls(
            id=s.id,
            label=s.label,
            start=s.id == x.start,
            sources=list(s.sources) if s.sources is not None else None,
            when=" et ".join(x.describe(c) for c in s.when),
            end="success" if s.end == "success" else "failure" if s.end == "failure" else "",
            fold=s.fold,
            steward=PostView.of(s.steward) if s.steward else None,
            demandable=list(s.demandable),
        )


class MoveView(View):
    """A state a card may be moved to on its board, and why its board refuses it now (`refused`, in words; empty: admitted).
    The board judges it once (`model.admit`); the card carries it, the console draws a refused move disabled with its reason."""

    state: str
    label: str
    refused: str = ""


class HoldView(View):
    """What keeps a gate shut in one hand: who holds it, what it takes in words, and for a deposit what the artifacts must hold."""

    who: Literal["handler", "children", "director"]
    what: str
    briefs: list[str] = []


class GateView(View):
    """The entry into a state ahead of a card (`judge.Cycle.gates`): open, or held by the hands in `holds`. One reading of the rule
    `admit` applies."""

    state: str
    label: str
    open: bool
    holds: list[HoldView] = []


class StepView(View):
    """A state of a card's board, as a step a demand may aim at: its id, its label and the artifact types that may be demanded for it."""

    state: str
    label: str
    demandable: list[str] = []


class RetypeView(View):
    """A type a card may be given on its board, and why its board refuses it now (`refused`, in words; empty: admitted), judged once
    (`judge.Cycle.retype`); the console offers a refused one disabled, with its reason."""

    type: str
    label: str
    refused: str = ""


class ColumnView(View):
    id: str
    label: str
    states: list[str]
    drain: bool = False  # the column shows the time it would take to empty it (card 175)

    @classmethod
    def of(cls, c: d.Column) -> ColumnView:
        return cls(id=c.id, label=c.label, states=list(c.states), drain=c.drain)


class ArtifactGateView(View):
    """A gate of a type's path that asks an artifact: the state and its label, and by what (deposit, verdict or demand; a verdict names its decision)."""

    state: str
    label: str
    by: str
    decision: str = ""
    decision_label: str = ""


class ArtifactTypeView(View):
    id: str
    label: str
    group: str = ""  # the category the console files it under; empty: none
    form: str = "file"  # file, questionnaire, link or captures
    optional: bool = False  # a card may never carry it: its page shows it from the first deposit
    interactive: str = "never"  # never, optional or always: whether a deposit of it suspends the verdict until it is answered
    description: str = ""  # what it must hold; empty: the board says nothing
    axes: dict[str, list[str]] = {}  # captures: each axis its board declares, with its values; empty: none
    default: dict[str, str] = {}  # captures: the value a capture takes on an axis when it names none; an axis left out: its first value
    skill: str = ""  # the recipe: the skill that knows how to produce and deposit this type (empty: none)
    run: list[str] = []  # server, or the recipe of captures or a file: the command its launch runs, split; empty for any other form
    cwd: str = ""  # server or its recipe: the folder of the repository it runs in; empty: the root
    repository: str = ""  # server or its recipe: the id of the board's repository it runs in; empty: the default one
    recipe: str = ""  # the id of the recipe it takes its command from (ADR 0099); empty: none
    publish: str = ""  # link: the id of the recipe that publishes a review on its pull request (card 545); empty: none
    publish_run: list[str] = []  # link, from that recipe: the command, split
    ready: int = 0  # server: the seconds its launch has to answer; 0: the default
    contract: str = ""  # file: the title of the section where its markdown writes the contract's criteria; empty: it carries none
    plan: bool = False  # file: its markdown holds the `toml contract` block whose tickets carry the contract's criteria (card 311)
    findings: bool = False  # file: its markdown is the review, whose `[Rn: Cn]` markers are findings (card 309)
    walkthrough: bool = False  # file: its markdown is the walkthrough, read as steps (card 457)
    cite: bool = True  # false: only its address cites it in the thread of a card
    handoff: bool = False  # file, link or captures: the handoff of the card's type, what the team that follows receives (card 424)
    index: int = 0  # its rank among its type's `[[types.artifacts]]` in the file (the served order is `staged`'s)
    gates: list[ArtifactGateView] = []  # the gates of its type's path that ask it; empty: nothing does

    @classmethod
    def of(cls, a: ArtifactType, index: int = 0, gates: Sequence[judge.ArtifactGate] = ()) -> ArtifactTypeView:
        return cls(
            index=index,
            gates=[ArtifactGateView(**g._asdict()) for g in gates],
            id=a.id,
            label=a.label,
            group=a.group,
            form=a.form,
            optional=a.optional,
            interactive=a.interactive,
            description=a.description,
            axes={n: list(v) for n, v in a.axes},
            default=dict(a.default),
            skill=a.skill,
            run=list(a.run),
            cwd=a.cwd,
            repository=a.repository,
            recipe=a.recipe,
            publish=a.publish,
            publish_run=list(a.publish_run),
            ready=a.ready,
            contract=a.contract,
            plan=a.plan,
            findings=a.findings,
            walkthrough=a.walkthrough,
            handoff=a.handoff,
            cite=a.cite,
        )


class OptionView(View):
    id: str
    label: str
    green: bool = False  # it opens the condition on its decision
    note: bool = False  # it is taken with a note


class DecisionView(View):
    """A decision the board declares: its name, the artifacts it is taken on, its options. The Director alone takes it (ADR 0065)."""

    id: str
    label: str
    on: list[str] = []
    options: list[OptionView]

    @classmethod
    def of(cls, x: d.Decision, on: Sequence[str] | None = None) -> DecisionView:
        """`on`: the pieces it covers on a card (`model.pieces`), the types it is declared on by default."""
        return cls(
            id=x.id,
            label=x.label,
            on=list(x.on if on is None else on),
            options=[OptionView(id=o.id, label=o.label, green=o.green, note=o.note) for o in x.options],
        )


class ReasonView(View):
    """Why a decision asked is not receivable yet (`judge.Reason`): its kind, who holds it, what it takes, and its figures."""

    kind: Literal["missing", "stale", "question", "talk"]
    who: Literal["handler", "director"]
    what: str
    type: str = ""
    label: str = ""
    count: int = 0
    line: int = 0


class HeldView(DecisionView):
    """A decision asked and not receivable, with its reasons."""

    reasons: list[ReasonView]


type PieceRole = Literal["judged", "answer", "entry", "demand", "free"]


class PieceView(View):
    """A type of artifact on a course, and the role it plays there: `judged` (a decision is taken on it, here), `answer` (interactive: its
    questions are answered before the decision that follows), `entry` (the entry into a state asks for it), `demand` (the Director may
    demand it for the next state), `free` (nothing places it: where the card deposited it, else the first stage)."""

    type: str
    role: PieceRole


class DecisionShape(View):
    """A decision on a course: it stands before the state it opens (`before`), with the pieces placed under it."""

    decision: DecisionView
    before: str
    pieces: list[PieceView] = []


class StageShape(View):
    """A stage of a type's course, cut by its decisions: the states it holds in order (a stage is named by its first), the decisions that
    stand in it, and the pieces placed in it. `result`: the stage that judges the result, up to the end of the path."""

    id: str
    label: str
    states: list[str]
    result: bool = False
    decisions: list[DecisionShape] = []
    pieces: list[PieceView] = []


class JournalKindView(View):
    """A kind of line a card's journal takes besides the core's: its label, who writes it (`director`, `session`; empty: either), and
    the kind it answers (`answers`; empty: none): a line of it names the line it answers."""

    id: str
    label: str
    by: str = ""
    answers: str = ""

    @classmethod
    def of(cls, k: d.JournalKind) -> JournalKindView:
        return cls(id=k.id, label=k.label, by=k.by, answers=k.answers)


class WaitingView(View):
    """A line of a card's journal that waits for its answer, as its board's rules read it: its place (`id`), its kind
    and the kind's label, who may write the answer (`by`: `director`, `session`, empty: either), and the kinds the Director may write
    to answer it (`answerable`; empty: he cannot, and the line does not wait for him)."""

    id: int
    kind: str
    label: str
    by: str = ""
    answerable: list[JournalKindView] = []

    @classmethod
    def of(cls, w: d.Waiting) -> WaitingView:
        return cls(id=w.line.id, kind=w.kind.id, label=w.kind.label, by=w.by, answerable=[JournalKindView.of(k) for k in w._directors])


class OwesView(View):
    """What a card born at a state still owes: a decision of its type (id, label) and the earlier state whose entry asks it (id, label)."""

    decision: str
    label: str
    gate: str
    gate_label: str


class BirthView(View):
    """A state a card of a type may be born at (card 473: not an end), and what it then still owes: empty at the state the type is born at."""

    state: str
    label: str
    owes: list[OwesView] = []


class CardTypeView(View):
    """A card type of the board: what a card of it carries (its types of artifact, its decisions, the kinds of line of its journal), the
    handler it is given (None: none), and its path: the states its cards go through, in order, where they are born, the `from` it
    gives some of them in place of the board's."""

    id: str
    label: str
    states: list[str] = []
    birth: str = ""
    sources: dict[str, list[str]] = {}
    artifacts: list[ArtifactTypeView] = []
    decisions: list[DecisionView] = []
    journal: list[JournalKindView] = []
    handler: PostView | None = None
    births: list[BirthView] = []  # where a card armed from a pull request may be born, each with what it still owes

    @classmethod
    def of(cls, t: d.CardType, x: judge.Cycle) -> CardTypeView:
        o = t.handler
        ranks = {a.id: i for i, a in enumerate(t.artifacts)}
        gated = x._gated(t)
        return cls(
            id=t.id,
            label=t.label,
            states=list(t.states) or [s.id for s in x.states],
            birth=x.birth(t),
            sources={s: list(w) for s, w in t.sources},
            artifacts=[ArtifactTypeView.of(a, ranks[a.id], gated[a.id]) for a in x.staged(t)],
            decisions=[DecisionView.of(y) for y in t.decisions],
            journal=[JournalKindView.of(k) for k in t.journal],
            handler=PostView.of(o) if o else None,
            births=[BirthView(state=b.state, label=b.label, owes=[OwesView(**dict(o._asdict())) for o in b.owes]) for b in x._births(t)],
        )


class Allowed(View):
    """A decision a card may be given, as its board names it: the decision and the option, their labels, whether the option is green."""

    decision: str
    label: str
    option: str
    option_label: str
    green: bool = False


class Asked(View):
    """A demand a card may be given, as its board names it: the state it aims at and its label, the artifact types it asks (ids), those
    required and those optional."""

    state: str
    label: str
    required: list[str]
    optional: list[str]
    briefs: list[str] = []  # what each type asked that has a description must hold, a line each: « Label » : description


class DemandedView(View):
    """An artifact type demanded for a state of a card, with the labels its board gives: whether it is required, deposited after the
    demand, missing (required and not deposited), and asked by the board anyway (`always`)."""

    state: str
    state_label: str
    type: str
    type_label: str
    required: bool
    deposited: bool
    missing: bool
    always: bool
    description: str = ""  # what the type must hold (its board's)
