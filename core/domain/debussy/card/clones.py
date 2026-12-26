"""clones: `Clones`, the clone of a board's repository as the Director sees and tidies it (cards 254 and 554), what `Cards.clones` is. Which side a
branch is on and which are drawn is a rule, `clone.py`'s, pure; here is what it is judged on: the refs and the worktrees of the clone as git
says them, the cards of the board with their live sessions, their folders and their pull requests, and for a branch no card owns the pull
request GitHub has of it. Git and GitHub are asked with the ledger's lock released.

    tree(board, repository)       the shape of the clone (the default repository's unless `repository` says): its trunk and its branches, each at
                                  work or at rest, read from its refs, never fetched
    tidy(board, branches, repository, caller)   the worktrees of these branches retired, the Director's alone: one at a time, each read again
                                  just before, never forced, no branch touched; what was removed, what was kept and why"""

from __future__ import annotations

import builtins
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from debussy.agent import Assignments
from debussy.artifact import Artifacts
from debussy.card import branches as bs
from debussy.card import clone as cl
from debussy.card import journal as j
from debussy.card import model as d
from debussy.card.arming import Arming
from debussy.card.board import Board as Boards
from debussy.card.model import GitHub
from debussy.card.reading import Reading
from debussy.card.store import CardStore
from debussy.card.views import ArmablePull, CloneKept, CloneTidied, CloneTree
from debussy.card.workplace import Workplace
from debussy.cycle import Cycles
from debussy.git import Pull, Ref, WorktreeState, is_pull
from debussy.journal import Journal
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, not_found, refused
from debussy.session import Sessions, SessionView
from debussy.worksite import Worksites


class Clones:
    def __init__(
        self,
        store: CardStore,
        lock: Any,
        journals: Journal,
        artifacts: Artifacts,
        reading: Reading,
        sessions: Sessions,
        agents: Assignments,
        boards: Boards,
        worksite: Worksites,
        workplace: Workplace,
        arming: Arming,
        gh: GitHub,
        *,
        cycle_for: Callable[[str], Cycles],
        clock: Callable[[], str],
    ):
        """The objects `Cards` holds, and the callables it is given: `gh`, GitHub, asked the open pull requests of a repository; `arming`, what
        arming one of them would meet; `workplace`, which cards work elsewhere than at the Hub, whose folder is not on this host."""
        self._store, self._lock, self._journals, self._artifacts, self._reading = store, lock, journals, artifacts, reading
        self._sessions, self._agents, self._boards, self._worksite = sessions, agents, boards, worksite
        self._workplace, self._arming, self._gh, self._cycle_for, self._clock = workplace, arming, gh, cycle_for, clock
        self._tidying: set[str] = set()  # the clones a tidy is working in, one at a time each
        self._tidy_lock = threading.Lock()

    def tree(self, board: str, repository: str = "") -> CloneTree:
        """The shape of the clone of one of the board's repositories (the default one unless `repository` says), read from its refs with the
        lock released and never fetched: its trunk and its branches, each at work or at rest. A board with no repository is `absent`, a clone
        that is not there `missing`, a git that does not answer `mute`; a repository the board does not have is refused."""
        rules = self._boards.rules(board)
        ids, chosen = self._chosen(board, repository)
        at = self._clock()
        if chosen is None:
            return cl.unread(board, rules.name, "absent", "", ids, "", at)
        if not chosen.present:
            return cl.unread(board, rules.name, "missing", chosen.id, ids, chosen.path, at)
        cards, heads = self._tied(board, chosen.id, chosen.default, chosen.path)
        shape = self._worksite.clone(Path(chosen.path), lambda t: cl.drawn(t, cards), heads)
        if not shape.answered:
            return cl.unread(board, rules.name, "mute", chosen.id, ids, chosen.path, at)
        named = cl.off(shape, cards)
        pulls, why = (
            self._off_pulls(chosen.repository, named) if named else ({}, "")
        )  # GitHub is asked for the group alone, the lock released
        return cl.read(board, rules.name, chosen.id, ids, chosen.path, shape, cards, at, pulls, why)

    def tidy(
        self, board: str, branches: Sequence[str], repository: str = "", caller: Caller = DIRECTOR, *, within: float | None = None
    ) -> CloneTidied:
        """Retire the worktrees of `branches` in the clone of one of the board's repositories (card 554), the names a confirmation showed:
        one at a time, never forced, no branch touched (ADR 0063 D3, amended). Before each removal the worktree is read again (git), so are the
        live sessions and the card (reopened, archived, no longer delivered: `changed`); which card owns which branch is read once, at the
        start. A name that is no longer *spent* is `changed`; a worktree is kept for its reason (`clone.stays`) or `refused` by git; no removal
        starts after `clone.TIDY_BUDGET` seconds (`within`), the rest is `left`. One tidy at a time in a clone: another is refused
        (`TIDYING`). The Director's alone: it writes into his clone. The lock released."""
        d.director_only(caller, "nettoyer les worktrees du clone")
        _, chosen = self._chosen(board, repository)
        if chosen is None or not chosen.present:
            raise not_found("CLONE", f"board {board} : pas de clone à nettoyer")
        root = Path(chosen.path)
        with self._tidy_lock:
            if chosen.path in self._tidying:
                raise refused("TIDYING", f"board {board} : un nettoyage est déjà en cours dans ce clone")
            self._tidying.add(chosen.path)
        try:
            return self._tidied(board, chosen, root, branches, cl.TIDY_BUDGET if within is None else within)
        finally:
            with self._tidy_lock:
                self._tidying.discard(chosen.path)

    def _chosen(self, board: str, repository: str) -> tuple[builtins.list[str], Any]:
        """The ids of the board's repositories and the one asked for (the default unless `repository` says; None for a board with none); a
        repository the board does not have is refused."""
        repositories = self._boards.repositories(board)
        ids = [r.id for r in repositories]
        chosen = next((r for r in repositories if (r.id == repository if repository else r.default)), None)
        if repository and chosen is None:
            raise not_found("REPOSITORY", f"board {board} : pas de dépôt {repository!r} ; ses dépôts : {', '.join(ids) or 'aucun'}")
        return ids, chosen

    def _tied(self, board: str, repository: str, default: bool, path: str) -> tuple[builtins.list[cl.Tied], builtins.list[Ref]]:
        """Every card of the board, finished and archived ones too, with the head it asks of this clone (`branches.wanted`, GitHub never
        asked) in the same order; for each, whether it is open and delivered, its live sessions (every live session of the instance, climbed to
        the card that owns it by `agents.chains.roots`, never the console's page), its pull request deposited, and its folder (`Worksites.home`, a path
        resolved on the file system; empty for a card that works elsewhere than at the Hub, `Workplace.runners`). The ledger is read in groups,
        never card by card. The lock released."""
        rules = self._cycle_for(board).cards
        ends = [s.id for s in rules.states if s.end]
        with self._lock:
            live = self._store.listed(board=board, outside=ends)
            every = self._store.listed(board=board, archived=None)
        owners = [d.owner(c.id) for c in every]
        declared = self._journals.of_each(owners, ("branch",))
        deposits = self._artifacts.of_each(d.owner(c.id) for c in live)
        titles = {r.id: r.repository for r in self._boards.repositories(board)}
        by_owner = {o: c.id for c, o in zip(every, owners, strict=True)}
        mine: dict[int, builtins.list[SessionView]] = {}
        alive = self._sessions.find(statuses=cl.ALIVE, archived=False)  # the live sessions of the instance, a few: never the console's page
        roots = self._agents.chains.roots([v.id for v in alive]) if alive else {}
        for v in alive:
            if v.id in roots and roots[v.id][0] in by_owner:
                mine.setdefault(by_owner[roots[v.id][0]], []).append(v)
        opened = {c.id for c in live}
        runners = self._workplace.runners(every)
        cards, heads = [], []
        for c, owner in zip(every, owners, strict=True):
            [w] = bs.wanted(c.id, [(repository, default, path, titles.get(repository, ""))], j.declared(declared[owner]))
            held = [(n, a.deposit.url) for n, a in sorted(deposits.get(owner, {}).items()) if is_pull(a.deposit.url)]
            pull = (bs.pulls_of(held, titles).get(repository) or [(0, "")])[-1][1]
            delivered = bool(c.state) and rules.outcome(c.state) == "success"
            home = self._worksite.home(str(c.id)) if runners.get(c.id) == "" else ""  # elsewhere, its folder is not on this host
            cards.append(cl.Tied(c.id, c.title, c.id in opened, tuple(mine.get(c.id, ())), pull, home, delivered))
            heads.append(w.head)
        return cards, heads

    def _off_pulls(self, repository: str, names: builtins.list[str]) -> tuple[dict[str, ArmablePull], str]:
        """The open pull request of each branch of `names` (its head, not from a fork), with what arming it would meet, from one `gh pr list`
        of the repository; GitHub refusing is no failure of the read: no pull request, and its words. Past `LIMIT` open pull requests, a
        branch shows without its own."""
        try:
            listed = self._gh.pulls(repository, (), "", False)
        except DomainError as e:
            return {}, e.why
        heads: dict[str, Pull] = {}
        for p in listed:
            if p.state == "open" and not p.cross and p.head in names:
                heads.setdefault(p.head, p)
        with self._lock:
            return {name: self._arming._annotated(repository, p) for name, p in heads.items()}, ""

    def _tidied(self, board: str, chosen: Any, root: Path, branches: Sequence[str], budget: float) -> CloneTidied:
        started = time.monotonic()
        cards, heads = self._tied(board, chosen.id, chosen.default, chosen.path)
        shape = self._worksite.clone(root, lambda _: (), heads)  # no worktree read here: each is read just before its removal
        spent = {b.name: b for b in cl.read("", "", chosen.id, (), chosen.path, shape, cards, "").spent} if shape.answered else {}
        owner = cl.own(shape, cards)
        removed: builtins.list[str] = []
        kept: builtins.list[CloneKept] = []
        left = 0
        for name in dict.fromkeys(branches):
            b = spent.get(name)
            if b is None or name not in owner:
                kept.append(CloneKept(branch=name, why="changed"))
                continue
            if time.monotonic() - started >= budget:
                left += 1
                continue
            c = self._fresh(owner[name])  # a gesture lasts: the card is read again before its worktree goes
            if c.open:
                kept.append(CloneKept(branch=name, why="changed"))
                continue

            here = self._cwds(
                self._sessions.find(statuses=cl.ALIVE, archived=False)
            )  # a gesture lasts: the sessions are read again before each removal

            def keep(s: WorktreeState, c: cl.Tied = c, here: tuple[str, ...] = here) -> str:
                return cl.stays(c, replace(s, path=str(Path(s.path).resolve())), here)

            why, said = self._worksite.retire(root, Path(b.worktree), keep)
            if not why:
                removed.append(name)
            else:
                kept.append(CloneKept(branch=name, card=c.card, worktree=b.worktree, why=why, said=said))
        return CloneTidied(removed=removed, kept=kept, left=left)

    def _fresh(self, c: cl.Tied) -> cl.Tied:
        """The card of `c` as it is now: whether it is open (neither archived nor at an end state) and delivered."""
        with self._lock:
            now = self._reading.need(str(c.card))
        cards = self._cycle_for(now.board).cards
        ended = bool(now.state) and any(s.end for s in cards.states if s.id == now.state)
        return replace(c, open=not now.archived_at and not ended, delivered=bool(now.state) and cards.outcome(now.state) == "success")

    @staticmethod
    def _cwds(alive: Sequence[SessionView]) -> tuple[str, ...]:
        """Where the live sessions were launched, resolved: what a tidy may not take away."""
        return tuple(sorted({str(Path(v.cwd).resolve()) for v in alive if v.cwd}))
