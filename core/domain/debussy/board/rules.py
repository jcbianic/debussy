"""rules: what `Boards.rules` returns, what is a board's own on its active definition read once, in the views that cross the brick's
interface: its name and icon, its routines, and what its posts give (`Posts`: a handler, a stage steward, a task steward, an agent
drawn and its brief). The judgement of its cycles is the module Cycle's, which `cycles` reads from its definition (`Boards.cycles`, what
a card reads through `cycle_for`, ADR 0065 D10). This module builds the brick's views, which name its prompts, so it stays
outside the pure rules' import contract."""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable
from dataclasses import dataclass, field
from typing import Literal

from debussy.board import definition, prompts
from debussy.board.model import STAGE_STEWARD
from debussy.board.views import Posting, RoutineView, routine_view
from debussy.cycle import Cycle, Cycles, Facts, Post, PostView
from debussy.kernel.instance import Archive


def _told(post: Post, data: str) -> str:
    """What an assignment of `post` is told first: the post's brief (the work to do there, ADR 0067), then the data of its birth."""
    return "\n\n".join(x for x in (post.brief, data) if x)


def ranked(board: Iterable[str], instance: Iterable[str], declared: Collection[str]) -> list[tuple[str, Literal["board", "instance"]]]:
    """The artifact types read first on a board, each with where its place comes from (card 556): the board's own list, then the instance's
    for the types the board declares and has not named. The one rule: what the instance names and the board does not declare is ignored."""
    own = list(board)
    return [(t, "board") for t in own] + [(t, "instance") for t in dict.fromkeys(instance) if t in declared and t not in own]


@dataclass(frozen=True)
class StewardPost:
    """A steward a board declares, read without drawing (`Posts.stewards`): the guard's (`state` empty) or a state's stage steward. Card reads
    it through its own protocol (`card.model.Declared`), so Board's interface does not grow."""

    state: str
    post: PostView
    brief: str = ""
    after: int = 0
    archiving: bool = False
    stalled: int = 0
    pool: int = 0
    tries: int = 0


class Posts:
    """What a board's posts give to the cards of each type of its cycle and to each of its states: an agent drawn
    by its post, and its brief. The cycle's judgement is the module Cycle's (`Boards.cycles`)."""

    def __init__(
        self,
        board: str,
        x: definition.Definition,
        cycle: Cycle,
        archive: Archive | None = None,
        own: Callable[[], str] = lambda: "",
    ):
        """`board`: the board's id; `x`: its definition, which a handler's brief describes; `cycle`: the cycle whose posts these are; `archive`:
        the instance's `[archive]`, whose archivist holds the stage steward's post at the final states that name none (ADR 0055); `own`: the
        id of the instance's own board, empty when it has none, asked only when a handler's brief is made (ADR 0101)."""
        self._board, self._x, self._cycle = board, x, cycle
        self._archive, self._own = archive, own

    def handler(self, type: str = "") -> Posting | None:
        """What a card of this type is given as its handler (its agent and its brief), or None when its type
        gives none. Where it works is no rule: the board's `workdir`."""
        t = self._cycle.type_of(Facts(type=type))
        if t.handler is None:
            return None
        role = t.handler.agent
        brief = _told(t.handler, prompts.handler(self._board, self._x, t, self._own()))
        return Posting(role=role, brief=brief, threshold=t.handler.threshold, tunable=t.handler.tunable)

    def stage(self, state: str) -> Posting | None:
        """What the stage steward of `state` is given (its agent and its brief), or None when the state names none
        or is not the board's (ADR 0040). A final state that names none has the instance's archivist, when it declares one, told after
        `[archive] after` (ADR 0055); a state that names its own keeps it. Where it works is no rule: the board's `workdir`."""
        s = next((s for s in self._cycle.states if s.id == state), None)
        if s is None:
            return None
        if s.steward is None:
            if not (self._archive and s.end):
                return None
            return Posting(
                role=self._archive.agent,
                brief="",
                after=self._archive.after,
                archiving=True,
                pruning=self._archive.prune,
            )
        brief, role = _told(s.steward, prompts.stage(self._board, self._x, state)), s.steward.agent
        return Posting(
            role=role,
            brief=brief,
            after=s.steward_after,
            threshold=s.steward.threshold,
            relieve_after=s.steward_relieve_after,
        )

    def stewards(self) -> list[StewardPost]:
        """The stewards the board declares, read without drawing an agent or reading a prompt: the guard (`[watch]`) if it has one, then
        each state of the cycle that has a stage steward, or, at a final state that names none, the instance's archivist (as `stage`
        has it). A post's brief is the file's own (`Post.brief`)."""
        w = self._x.watch
        found = [StewardPost("", PostView.of(w.steward), w.steward.brief, stalled=w.stalled, pool=w.pool, tries=w.tries)] if w else []
        for s in self._cycle.states:
            if s.steward is not None:
                found.append(StewardPost(s.id, PostView.of(s.steward), s.steward.brief, after=s.steward_after))
            elif self._archive and s.end:
                archivist = Post(STAGE_STEWARD, self._archive.agent)
                found.append(StewardPost(s.id, PostView.of(archivist), after=self._archive.after, archiving=True))
        return found

    def watch(self) -> Posting | None:
        """What a task steward is given (its agent, its brief, its pool and its threshold), or None when the
        board has no watch (ADR 0046). Where it works is no rule: the board's `workdir`."""
        w = self._x.watch
        if w is None:
            return None
        role = w.steward.agent
        return Posting(
            role=role,
            brief=_told(w.steward, prompts.task_steward(self._board, self._x, w.pool)),
            threshold=w.steward.threshold,
            pool=w.pool,
            stalled=w.stalled,
            tries=w.tries,
        )


@dataclass(frozen=True)
class Rules:
    """What is a board's own, its active definition read once (`Boards.rules`): its `name` and `icon`, what the posts of the cycle of its
    cards give (`cards`), and its `routines`, the cards it opens by itself (ADR 0041); `steward`: whether
    it has a Board Steward to tell (`steward = false`: none); `_cloned`: asks whether a clone was designated for it, read when `codes`
    needs it alone, since most who read the rules do not."""

    name: str
    icon: str
    cards: Posts
    routines: list[RoutineView] = field(default_factory=list)
    steward: bool = True
    recipes: dict[str, str] = field(default_factory=dict)
    repositories: bool = False
    _cloned: Callable[[], bool] = field(default=lambda: False, compare=False)

    @property
    def codes(self) -> bool:
        """Whether its cards move code forward: its file names a repository, or a clone was designated for it (a board of design or of
        writing says neither, and reads the Product only by default)."""
        return self.repositories or self._cloned()

    @classmethod
    def of(
        cls,
        board: str,
        x: definition.Definition,
        archive: Archive | None = None,
        own: Callable[[], str] = lambda: "",
        cloned: Callable[[], bool] = lambda: False,
    ) -> Rules:
        """`archive`: the instance's, for its cards' final states; `own`: the instance's own board, for its handlers' briefs."""
        return cls(
            name=x.name,
            icon=x.icon,
            cards=Posts(board, x, x.cards, archive=archive, own=own),
            routines=[routine_view(y) for y in x.routines],
            steward=x.steward is not None,
            recipes={r.id: r.label for r in x.recipes},
            repositories=bool(x.repositories),
            _cloned=cloned,
        )


def cycles(x: definition.Definition) -> Cycles:
    """What a board's definition gives of its cycles (`Boards.cycles`): the cycle of its cards, the columns of its
    cards' states, weighed by its `[activity]` and its `[watch]`."""
    return Cycles.of(x.cards, x.columns, x.activity, x.watch, x.targets)
