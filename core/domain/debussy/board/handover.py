"""handover: `Handover`, the conversations that hold a board's posts, from their birth to their relief (ADR 0042). Private to the brick.

  steward_birth(board, x, brief, title)    a conversation of the Board Steward, as it is born
  tell(key, text, caller, conversation, new, files)    a message to the Board Steward, in one of its conversations; the line `told` is the
                                           caller's to write
  relieve_named(key, name, why, text, caller)    a post relieved now by the Director, whatever its threshold
  relieved()                               the pass's part: the worn ones asked for their handover, then relieved; those relieved, by name
  relief_count(cards, board, state, a)     the cards a stage steward's relief by the count reads, and what its notices say

Agent is called with the lock released. The line `handover` is written in a transaction of its own once the relief is made, so a relief
refused writes nothing."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from debussy.agent import (
    Assignments,
    AssignmentTell,
    AssignmentView,
    Attachment,
    Birth,
    Conversation,
    Leave,
    Relief,
    Told,
)
from debussy.board import definition, poste, prompts
from debussy.board import model as d
from debussy.board import reading as rd
from debussy.board.journal import BoardJournal
from debussy.board.model import post_of
from debussy.board.reading import Reading
from debussy.board.records import BoardEntry
from debussy.board.reliefs import Cause
from debussy.board.store import BoardStore
from debussy.card import Cards
from debussy.kernel.caller import Caller, engine, is_director
from debussy.kernel.errors import DomainError, not_found, refused
from debussy.kernel.text import checked_text, clipped_title, opening_title

STAGE_TALK = "stage-talk:"


def relief_count(cards: Cards, board: str, state: str, a: AssignmentView) -> int:
    """The cards that entered `state` of `board` since the birth of `a`, its stage steward: the count its relief reads (`steward_relieve_after`)
    and its notices say. The only place that reads it."""
    return cards.entered(board, state, a.born_at)


class Handover:
    def __init__(
        self,
        reading: Reading,
        journal: BoardJournal,
        lock: Any,
        store: BoardStore,
        agents: Assignments,
        *,
        cwd: str,
        refused: Callable[[], None],
    ):
        """`cwd`: the instance's repository, where a Board Steward works; `refused`: a relief did not go, the pass over the folder that asks for it
        is not settled (`Boards.sync`)."""
        self._reading, self._journal, self._lock, self._store = reading, journal, lock, store
        self._agents, self._cwd, self._refused = agents, cwd, refused

    def steward_birth(self, board: str, x: definition.Definition | None, brief: str, title: str) -> Birth:
        """A conversation of the board's steward, a relief of its Board Steward's post (ADR 0039, 0042): its agent the post's
        (the core's, to write a file not there yet or repair one that does not read), its post's threshold."""
        post = x.steward if x else None
        role = post.agent if post else d.STEWARD_ROLE
        return Birth(
            role=role,
            owner=f"board:{board}",
            title=title,
            cwd=self._cwd,
            brief="\n\n".join(x for x in (post.brief if post else "", brief) if x),
            threshold=post.threshold if post else 0,
            relief=True,
            thread="steward",
        )

    def _requests_of(self, board: str) -> str:
        """The id of the board that holds the requests of `board`'s Board Steward: the instance's own board when it has one (ADR 0101), else
        the board of post whose `for` names it; empty when there is none yet."""
        if own := self._reading.own():
            return own
        return next((b.id for b in self._store.listed() if poste.addressee_of(b.definition) == ("steward", board)), "")

    def tell(
        self, key: str, text: str, caller: Caller, conversation: str = "", new: bool = False, files: list[Attachment] | None = None
    ) -> Told:
        """The message to the steward, in the conversation it names, its agent born when there is none to speak to (to repair the
        board's file, if it no longer reads); refused when the board has no steward."""
        if not files:
            checked_text(text)
        with self._lock:
            b = self._reading.need(key)
            groups = tuple(self._store.groups(b.id))
            requests = self._requests_of(b.id)
        problem = rd.problem(b.definition)
        x = None if problem else rd.parsed(b.definition)
        if x is not None and x.steward is None:
            raise refused("NO_STEWARD", f"le board {b.id} n'a pas de steward (steward = false dans son fichier) : personne à qui parler")
        name = x.name if x else b.name
        brief = prompts.brief(b.id, x, groups, requests, self._reading.own()) if x else prompts.repair(b.id, problem)
        why = f"{prompts.unreadable(b.id, problem)}\n\n---" if problem else ""
        birth = self.steward_birth(b.id, x, brief, opening_title(text) or clipped_title(f"Steward du board {name}"))
        if (stage := self._stage_of(b.id, caller)) and not conversation and not new:
            # a stage steward (the lander) speaks in a conversation of its own post, born at its first message, then reused
            birth = birth.model_copy(update={"thread": f"{STAGE_TALK}{stage}", "relief": False})
        told = self._agents.tell(
            Conversation(
                text=text, at=birth, director_only=False, conversation=conversation, new=new, files=list(files or []), preface=why
            ),
            caller,
        )  # the conversation's own role, whatever the board names now; a conversation at its threshold holds the message
        return self._relieved_now(b, told, caller) if told.outcome == "held" else told

    def _stage_of(self, board: str, caller: Caller) -> str:
        """The state whose stage steward `caller` is a session of (thread `stage:<state>`, among the board's assignments); empty for the
        Director, the engine and any other session."""
        if caller.kind != "session":
            return ""
        owned = self._agents.owned_by([f"board:{board}"])[f"board:{board}"]
        mine = {s.owner for s in owned.sessions if s.id == caller.ref}
        return next((a.thread.removeprefix("stage:") for a in owned.assignments if a.key in mine and a.thread.startswith("stage:")), "")

    def _relieved_now(self, b: BoardEntry, told: Told, caller: Caller) -> Told:
        """A message held for the relief of its conversation (its context reached its threshold): that conversation is relieved at once,
        someone waits, so it writes no handover; what is told back is the relief that took `told`'s message. `told` itself when it is
        not (paused, or it leaves already: the pass relieves it)."""
        held = self._agents.owned_by([f"board:{b.id}"])[f"board:{b.id}"].assignments
        a = next((a for a in held if a.current and a.current.id == told.session), None)
        if a is None or a.current is None or a.current.leaving:
            return told
        cause = self._worn(b, a)
        birth = self._birth_of(b, a) if cause is not None else None
        if birth is None:
            return told
        try:
            return self._relieve(b.id, a, birth, "", caller, cause=cause)
        except DomainError:
            self._refused()
            return told

    def _relieve(
        self,
        board: str,
        a: AssignmentView,
        birth: Birth,
        text: str,
        caller: Caller,
        cause: Cause | None,
        files: list[Attachment] | None = None,
        waits: bool = False,
    ) -> Told:
        """`a`, a relief of one of the board's posts, relieved for `cause` (ADR 0042, D5): a new relief of its name, `birth`'s, is told the
        cause and the handover `a` wrote on its last run, whole, else the end of its last run that said something, then `text`, then what
        waited; once relieved, the same is written in the board's journal signed by its session. `waits`: not while the quota holds."""
        assert a.current is not None
        written = a.current.leaving == "wrote"
        said = self._agents.handover(a.key)
        if not written:
            said = d.handed_over(said)
        told = "\n\n".join(x for x in (prompts.handover(a.name, said, cause, written), text.strip()) if x)
        tell = AssignmentTell(name=a.name, text=told, birth=birth, files=files or [])
        relief = self._agents.tell(Relief(key=a.key, tell=tell, why=prompts.archived_why(a.name, cause), waits=waits), caller)
        with self._lock, self._store.transaction():  # once relieved: a relief refused (the pause, a run that goes on) writes nothing
            self._journal.write(board, Caller("session", a.current.id), "handover", prompts.handover_line(a.name, said, written))
        return relief

    def relieve_named(self, key: str, name: str, why: str, text: str, caller: Caller) -> Told:
        """The board's post `name` (a steward's assignment: a stage steward, a task steward or a conversation of the Board Steward)
        relieved now, whatever its threshold (ADR 0042, D5): a new one of its post as the board's file gives it, told its handover,
        then `text`, then what waited; the former is archived with `why`. Refused while it or a session below it works (WORKING):
        the relief would archive a run that goes on. Not found when it has no assignment alive or the board no longer gives its post.
        The Director's alone."""
        if not is_director(caller):
            raise refused("DIRECTOR_ONLY", "seul le Directeur relève un steward")
        with self._lock:
            b = self._reading.need(key)
        a = next(
            (x for x in self._agents.owned_by([f"board:{b.id}"])[f"board:{b.id}"].assignments if x.name == name and not x.archived), None
        )
        birth = self._birth_of(b, a) if a is not None and a.current is not None else None
        if a is None or birth is None:
            raise not_found("STEWARD", f"le board {b.id} n'a pas de steward vivant {name!r}")
        if a.working:
            raise refused("WORKING", f"{name} travaille : arrêtez d'abord son run")
        return self._relieve(b.id, a, birth, text, caller, cause=Cause(reason=why))

    def relieved(self) -> list[str]:
        """The pass's part (ADR 0042, D5): each relief of a board's posts whose session is worn (`_worn`) asked for its last run, then
        relieved once that run is over; the ones relieved, by name."""
        with self._lock:
            boards = self._store.listed()
        of = [f"board:{b.id}" for b in boards]
        owned = self._agents.owned_by(of, archived=False) if boards else {}  # every board's posts in one read
        return [name for b in boards for name in self._relieve_due(b, owned[f"board:{b.id}"].assignments, engine("sweep"))]

    def _relieve_due(self, b: BoardEntry, held: Sequence[AssignmentView], caller: Caller) -> list[str]:
        """The posts of the board `b` (`held`: its assignments) moved on in their relief: a worn one is asked to leave, one whose last run
        is over is relieved, whatever its cause became (what waits for it would wait for ever); the names of those relieved. A post the
        board no longer gives, or one that cannot move on now (paused, quota closed, at work), is left to the next pass. A relief writes
        only its own board's assignments: the caller may read every board's at once, before."""
        done = []
        for a in held:
            if a.current is None or a.current.leaving == "asked":
                continue
            cause = self._worn(b, a)
            if cause is None and not a.current.leaving:
                continue
            birth = self._birth_of(b, a)
            if birth is None:
                continue
            try:
                if not a.current.leaving:
                    assert cause is not None
                    self._agents.tell(Leave(key=a.key, text=prompts.leave(cause)), caller)
                else:
                    self._relieve(b.id, a, birth, "", caller, cause=cause, waits=True)
                    done.append(a.name)
            except DomainError:
                self._refused()
        return done

    def _worn(self, b: BoardEntry, a: AssignmentView) -> Cause | None:
        """Why `a`, a post's session, is to be relieved now, None when it is not: a stage steward whose state says `steward_relieve_after`,
        at rest once that many cards entered the state since its birth, else at its context threshold with a message waiting (ADR 0042,
        D5 amended). The count is read first: it is the cause said when both are reached."""
        if a.archived:
            return None  # an archived one waits for no relief: what is told to it is Session's to deliver
        post = post_of(a.thread)
        leaves = a.current is not None and a.current.leaving  # asked already: what runs below it no longer hides the count
        if (leaves or not a.working) and post is not None and post.startswith("stage:") and not rd.problem(b.definition):
            state = next((s for s in rd.parsed(b.definition).cards.states if f"stage:{s.id}" == post), None)
            if state and state.steward_relieve_after:
                cards = self._reading.read_cards(lambda c: relief_count(c, b.id, state.id, a), 0)
                if cards >= state.steward_relieve_after:
                    return Cause(cards=cards, state=state.id)
        return Cause() if a.due and a.current and a.current.pending else None

    def _birth_of(self, b: BoardEntry, a: AssignmentView) -> Birth | None:
        """The birth of the relief of `a`, by the post its thread says: a conversation of the steward, a state's stage steward or a task steward; None
        for another or a post the board no longer gives."""
        problem = rd.problem(b.definition)
        x = None if problem else rd.parsed(b.definition)
        if a.thread == "steward":
            if x is not None and x.steward is None:  # `steward = false` since its conversations began: no post to relieve
                return None
            with self._lock:
                groups = tuple(self._store.groups(b.id))
                requests = self._requests_of(b.id)
            brief = prompts.brief(b.id, x, groups, requests, self._reading.own()) if x else prompts.repair(b.id, problem)
            return self.steward_birth(b.id, x, brief, (a.current.title if a.current else "") or a.title)
        post = post_of(a.thread) if x is not None else None
        if post is None:
            return None
        cards = self._reading.rules(b.id).cards
        o = cards.watch() if post == "watch" else cards.stage(post.removeprefix("stage:"))
        if o is None:
            return None
        return Birth(
            role=o.role,
            owner=f"board:{b.id}",
            title=a.title,
            cwd=self._reading.workdir(b.id),
            brief=o.brief,
            threshold=o.threshold,
            relief=True,
            thread=a.thread,
        )
