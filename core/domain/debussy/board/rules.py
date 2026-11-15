"""rules: what `Boards.rules` returns, a board's rules on its active definition read once, in the views that cross the brick's interface:
the judgement of its cycles is the module Cycle's (`cycle.CycleRules`: a card judged on its facts, its activity weighed by the board's
`[activity]`), to which `CycleRules` adds what is the board's own: its name and icon, and what its posts give (an orchestrator, a stage
master, a task master: an agent drawn, its brief). `Rules.columns` groups its cards' states for the console. This module builds the
brick's views, which name its prompts and the Agent brick's grammar, so it stays outside the pure rules' import contract."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from debussy import cycle
from debussy.agent import Agent, parse_agent
from debussy.board import definition, prompts
from debussy.board import model as d
from debussy.board.views import Orchestration, RoutineView
from debussy.cycle import CardType, ColumnView, Cycle, Draw, Facts, weighted
from debussy.kernel.errors import DomainError, invalid
from debussy.kernel.instance import Archive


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


class CycleRules(cycle.CycleRules):
    """The rules of a board's cycle of cards, or of lanes: the cycle's judgement (`cycle.CycleRules`), and what the board's posts give
    to the cards (the lanes) of each type and to each state."""

    def __init__(
        self,
        board: str,
        x: definition.Definition,
        cycle: Cycle,
        briefed: Callable[[str, definition.Definition, CardType], str] = prompts.orchestration,
        chance: Draw = weighted,
        archive: Archive | None = None,
    ):
        """`board`: the board's id; `x`: its definition, which an orchestrator's brief describes; `cycle`: the cycle judged; `briefed`:
        what the orchestrator of a type of this cycle is told first; `chance`: how a post draws the agent of an assignment; `archive`:
        the instance's `[archive]`, whose archivist holds the stage master's post at the final states that name none (ADR 0055)."""
        super().__init__(cycle, x.activity, x.watch)
        self._board, self._x, self._briefed, self._chance = board, x, briefed, chance
        self._archive = archive

    @property
    def board_name(self) -> str:
        """The name of the board these rules are read from."""
        return self._x.name

    @property
    def board_icon(self) -> str:
        """The icon of the board these rules are read from (a name of Lucide's)."""
        return self._x.icon

    def orchestration(self, type: str = "") -> Orchestration | None:
        """What a card of this type is given as its orchestrator (its agent, drawn by its post, and its brief), or None when its type
        gives none. Where it works is no rule: the board's `workdir`."""
        t = self._cycle.type_of(Facts(type=type))
        if t.orchestrator is None:
            return None
        role = t.orchestrator.draw(self._chance)
        brief = self._briefed(self._board, self._x, t)
        return Orchestration(role=role, over=declared(self._x, role), brief=brief, threshold=t.orchestrator.threshold)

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
                brief="",
                after=self._archive.after,
                archiving=True,
                pruning=self._archive.prune,
            )
        brief, role = prompts.stage(self._board, self._x, state), s.master.draw(self._chance)
        return Orchestration(
            role=role,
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
    def of(cls, board: str, x: definition.Definition, chance: Draw = weighted, archive: Archive | None = None) -> Rules:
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
        return cls.of("", definition.Definition("", Cycle("", (), ""), ()))
