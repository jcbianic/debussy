"""rules: what `Boards.rules` returns, what is a board's own on its active definition read once, in the views that cross the brick's
interface: its name and icon, its routines, and what its posts give (`Posts`: an orchestrator, a stage master, a task master, an agent
drawn and its brief). The judgement of its cycles is the module Cycle's, which `cycles` reads from its definition (`Boards.cycles`, what
a card reads through `cycle_for`, ADR 0065 D10). This module builds the brick's views, which name its prompts, so it stays
outside the pure rules' import contract."""

from __future__ import annotations

from dataclasses import dataclass, field

from debussy.board import definition, prompts
from debussy.board.model import STAGE_MASTER
from debussy.board.views import Orchestration, RoutineView
from debussy.cycle import Cycle, Cycles, Draw, Facts, Post, PostView, weighted
from debussy.kernel.instance import Archive


def _told(post: Post, data: str) -> str:
    """What an assignment of `post` is told first: the post's brief (the work to do there, ADR 0067), then the data of its birth."""
    return "\n\n".join(x for x in (post.brief, data) if x)


@dataclass(frozen=True)
class MasterPost:
    """A master a board declares, read without drawing (`Posts.masters`): the guard's (`state` empty) or a state's stage master. Card reads
    it through its own protocol (`card.model.Declared`), so Board's interface does not grow."""

    state: str
    post: PostView
    brief: str = ""
    after: int = 0
    archiving: bool = False
    stalled: int = 0
    pool: int = 0


class Posts:
    """What a board's posts give to the cards of each type of its cycle and to each of its states: an agent drawn
    by its post, and its brief. The cycle's judgement is the module Cycle's (`Boards.cycles`)."""

    def __init__(
        self,
        board: str,
        x: definition.Definition,
        cycle: Cycle,
        chance: Draw = weighted,
        archive: Archive | None = None,
    ):
        """`board`: the board's id; `x`: its definition, which an orchestrator's brief describes; `cycle`: the cycle whose posts these are; `chance`: how a post draws the agent of an assignment; `archive`:
        the instance's `[archive]`, whose archivist holds the stage master's post at the final states that name none (ADR 0055)."""
        self._board, self._x, self._cycle, self._chance = board, x, cycle, chance
        self._archive = archive

    def orchestration(self, type: str = "") -> Orchestration | None:
        """What a card of this type is given as its orchestrator (its agent, drawn by its post, and its brief), or None when its type
        gives none. Where it works is no rule: the board's `workdir`."""
        t = self._cycle.type_of(Facts(type=type))
        if t.orchestrator is None:
            return None
        role = t.orchestrator.draw(self._chance)
        brief = _told(t.orchestrator, prompts.orchestration(self._board, self._x, t))
        return Orchestration(role=role, brief=brief, threshold=t.orchestrator.threshold)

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
        brief, role = _told(s.master, prompts.stage(self._board, self._x, state)), s.master.draw(self._chance)
        return Orchestration(
            role=role,
            brief=brief,
            after=s.master_after,
            threshold=s.master.threshold,
        )

    def masters(self) -> list[MasterPost]:
        """The masters the board declares, read without drawing an agent or reading a prompt: the guard (`[watch]`) if it has one, then
        each state of the cycle that has a stage master, or, at a final state that names none, the instance's archivist (as `stage`
        has it). A post's brief is the file's own (`Post.brief`)."""
        w = self._x.watch
        found = [MasterPost("", PostView.of(w.master), w.master.brief, stalled=w.stalled, pool=w.pool)] if w else []
        for s in self._cycle.states:
            if s.master is not None:
                found.append(MasterPost(s.id, PostView.of(s.master), s.master.brief, after=s.master_after))
            elif self._archive and s.end:
                archivist = Post(STAGE_MASTER, ((self._archive.agent, 1),))
                found.append(MasterPost(s.id, PostView.of(archivist), after=self._archive.after, archiving=True))
        return found

    def watch(self) -> Orchestration | None:
        """What a task master is given (its agent, drawn by the watch's post, its brief, its pool and its threshold), or None when the
        board has no watch (ADR 0046). Where it works is no rule: the board's `workdir`."""
        w = self._x.watch
        if w is None:
            return None
        role = w.master.draw(self._chance)
        return Orchestration(
            role=role,
            brief=_told(w.master, prompts.task_master(self._board, self._x, w.pool)),
            threshold=w.master.threshold,
            pool=w.pool,
            stalled=w.stalled,
            tries=w.tries,
        )


@dataclass(frozen=True)
class Rules:
    """What is a board's own, its active definition read once (`Boards.rules`): its `name` and `icon`, what the posts of the cycle of its
    cards give (`cards`), and its `routines`, the cards it opens by itself (ADR 0041)."""

    name: str
    icon: str
    cards: Posts
    routines: list[RoutineView] = field(default_factory=list)

    @classmethod
    def of(cls, board: str, x: definition.Definition, chance: Draw = weighted, archive: Archive | None = None) -> Rules:
        """`chance`: how its posts draw the agent of an assignment; `archive`: the instance's, for its cards' final states."""
        return cls(
            name=x.name,
            icon=x.icon,
            cards=Posts(board, x, x.cards, chance=chance, archive=archive),
            routines=[RoutineView.of(y) for y in x.routines],
        )


def cycles(x: definition.Definition) -> Cycles:
    """What a board's definition gives of its cycles (`Boards.cycles`): the cycle of its cards, the columns of its
    cards' states, weighed by its `[activity]` and its `[watch]`."""
    return Cycles.of(x.cards, x.columns, x.activity, x.watch)
