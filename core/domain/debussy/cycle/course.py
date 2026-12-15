"""course: the shape of a card type's course, pure, built from its definition alone (`shape`): its stages, cut by its decisions, the decisions
before the state each opens, and where each type of artifact stands. A card fills it with what it lived (the brick Card); the console only
draws it. No `Condition` leaves this file: the rule that reads them stays the cycle's.

The stages. A stage starts at the first state of the path and at each state whose entry asks for a green decision of the type; it is named
by its first state. A state entered on a deposit stays in the stage it is in: it is its waiting room. A type with no decision makes a
stage of each state. The last decision judges the result: its stage starts at the waiting room entered on the deposit of what it judges,
else at the state the decision opens, and runs to the end of the path (it holds the decision and the state it opens, and the end states).

The pieces, the first rule that applies: one a decision is taken on stands under that decision (`judged`); an interactive one under the
decision that follows (`answer`: a form the Director answers, or one that may suspend the verdict, `ArtifactType.answered`); one the entry into a state asks for, in the stage of that state (`entry`); one the Director may
demand for a state, in the stage of the state before it (`demand`); any other in the first stage (`free`), the card moves it where it
deposited it."""

from __future__ import annotations

from debussy.cycle import judge
from debussy.cycle.model import CardType, Decided, Decision, Deposited, Facts, State, green
from debussy.cycle.views import DecisionShape, DecisionView, PieceView, StageShape


def _opener(path: list[State], x: Decision) -> int | None:
    """The place on the path of the state whose entry asks for the decision `x` green."""
    return next((i for i, s in enumerate(path) if any(isinstance(c, Decided) and c.decision == x.id for c in s.when)), None)


def _required(path: list[State], a: str) -> int | None:
    """The place on the path of the first state whose entry asks for a deposit of the type `a`."""
    return next((i for i, s in enumerate(path) if any(isinstance(c, Deposited) and c.type == a for c in s.when)), None)


def shape(cycle: judge.Cycle, t: CardType) -> list[StageShape]:
    """The course of type `t` on `cycle`: empty when its path holds no state."""
    path = [s for s in cycle.states if cycle.on_path(t, s.id)]
    if not path:
        return []
    opens = {x.id: i for x in t.decisions if (i := _opener(path, x)) is not None}
    placed = sorted((x for x in t.decisions if x.id in opens), key=lambda x: opens[x.id])  # the sort is stable: declared order on a tie
    starts = {0, *opens.values()} if placed else set(range(len(path)))
    if placed:
        last = placed[-1]
        rooms = [i for i in range(opens[last.id]) if any(isinstance(c, Deposited) and c.type in last.on for c in path[i].when)]
        result = rooms[-1] if rooms else opens[last.id]
        starts = {i for i in starts if i < result} | {result}
    cuts = sorted(starts)
    bounds = [(a, b) for a, b in zip(cuts, [*cuts[1:], len(path)], strict=True)]
    stage_of = {i: n for n, (a, b) in enumerate(bounds) for i in range(a, b)}
    stages = [
        StageShape(
            id=path[a].id,
            label=path[a].label,
            states=[s.id for s in path[a:b]],
            result=bool(placed) and n == len(bounds) - 1,
        )
        for n, (a, b) in enumerate(bounds)
    ]
    slots = {x.id: DecisionShape(decision=DecisionView.of(x), before=path[opens[x.id]].id) for x in placed}
    for x in placed:
        stages[stage_of[opens[x.id]]].decisions.append(slots[x.id])
    for a in t.artifacts:
        under = next((x for x in placed if a.id in x.on), None)
        if under is not None:
            slots[under.id].pieces.append(PieceView(type=a.id, role="judged"))
        elif a.answered and placed:
            asked = _required(path, a.id)
            after = next((x for x in placed if asked is None or opens[x.id] > asked), placed[-1])
            slots[after.id].pieces.append(PieceView(type=a.id, role="answer"))
        elif (i := _required(path, a.id)) is not None:
            stages[stage_of[i]].pieces.append(PieceView(type=a.id, role="entry"))
        elif (i := next((i for i, s in enumerate(path) if a.id in s.demandable), None)) is not None:
            stages[stage_of[max(i - 1, 0)]].pieces.append(PieceView(type=a.id, role="demand"))
        else:
            stages[0].pieces.append(PieceView(type=a.id, role="free"))
    return stages


def spare(stages: list[StageShape], t: CardType, facts: Facts) -> None:
    """Take out of the course, in place, the pieces this card goes without (ADR 0025, D4 ter): a piece to `answer` before a decision that
    has no deposit, whose decision is green and fresh (`model.green`) and that no demand or wish names. A revision, or a new deposit of what the
    decision judges, makes it come back."""
    asked = {a for demand in facts.demands.values() for a in (*demand.required, *demand.optional)} | set(facts.wishes)
    for stage in stages:
        for slot in stage.decisions:
            x = next((x for x in t.decisions if x.id == slot.decision.id), None)
            if x is None or not green(x, facts):
                continue
            slot.pieces = [p for p in slot.pieces if p.role != "answer" or p.type in facts.deposits or p.type in asked]
