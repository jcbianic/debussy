"""lots: `BoardLots`, the lots of a board, set, renamed, removed and talked over (ADR 0123), what `Boards.lots` is. The ledger keeps them (card
568), the board's file does not.

    on_board(board)                 its lots, open ones first, with no count of cards: what Card asks (`card.board.Board.lots`)
    set(key, req, caller)           a new one, its goal changed, or its state, the Director's alone
    rename(key, name, to, caller)   one renamed, its cards and its conversations following in one transaction, an open one's steward then told: the
                                    Director's alone
    remove(key, name, caller)       one that carries no card removed, its steward's conversations archived
    talk(key, lot)                  the conversations with its steward (card 598)

A message to a lot's steward goes through `Boards.tell` (`lot=`), which asks `_tell` and writes the line. The cards a lot carries are Card's to
count, with the ledger's lock released."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from typing import Any

from debussy.agent import Assignments, AssignmentView, Attachment, Birth, Conversation, Told
from debussy.board import model as d
from debussy.board import prompts
from debussy.board import reading as rd
from debussy.board.journal import BoardJournal
from debussy.board.model import Lot, confined
from debussy.board.reading import Reading
from debussy.board.records import BoardEntry
from debussy.board.store import BoardStore
from debussy.board.views import Lots, LotTalk, LotView, SetLot
from debussy.card import fold
from debussy.journal import Journal
from debussy.kernel.caller import DIRECTOR, Caller, is_director
from debussy.kernel.errors import DomainError, not_found, refused
from debussy.kernel.text import checked_text, clipped_title, opening_title


def _engaged(talk: AssignmentView) -> bool:
    """A conversation at work, or with a message that waits to be run (held back by the machine, the quota or a runner)."""
    return talk.working or bool(talk.current and talk.current.pending)


class BoardLots:
    def __init__(
        self,
        reading: Reading,
        journal: BoardJournal,
        lock: Any,
        store: BoardStore,
        agents: Assignments,
        journals: Journal,
        *,
        message: Callable[..., Told],
    ):
        """`message`: a message to a steward of the board, its line in the journal written too (`Boards.tell`): what a renaming tells goes by it."""
        self._reading, self._journal, self._lock, self._store = reading, journal, lock, store
        self._agents, self._journals, self._message = agents, journals, message

    def on_board(self, board: str) -> list[LotView]:
        """The board's lots, open ones first, from the ledger alone and with no count of cards: the verb Card asks (ADR 0065, D5; ADR 0123 D5)."""
        with self._lock:
            return [LotView(name=x.name, goal=x.goal, state=x.state) for x in self._store.lots(board)]

    def set(self, key: str, req: SetLot, caller: Caller = DIRECTOR) -> Lots:
        """One of the board's lots set: a new one is born open (the Director's alone when `req.state` is said), one set again, found by its
        name folded, keeps its first spelling and takes the goal said. Landing it, abandoning it or reopening it is the Director's: refused
        to a session (DIRECTOR). A lot's steward (`confined`) writes one thing here, the goal of its own open lot (card 635): the rest is
        refused to it (DIRECTOR). Each change leaves a line `lot` in the board's journal, a goal's with the former and the new. Returns the board's lots."""
        name, goal = d.checked_lot(req.name, req.goal or "")
        steward = self._is_lot_steward(caller)
        if req.state is not None and not is_director(caller):
            raise refused("DIRECTOR", "seul le Directeur fait atterrir un lot, l'abandonne ou le rouvre")
        with self._lock:
            board = rd.without_model(self._reading.need(key))
        owned = self._agents.owned_by([f"board:{board}"])[f"board:{board}"]  # read before the lock (card 635)
        born = max((a.id for a in owned.assignments), default=0)
        with self._lock, self._store.transaction():
            b = self._reading.need(key)
            id = rd.without_model(b)
            folded = fold(name)
            before = self._store.lot(id, folded)
            if steward:
                mine = {a.key for a in self._of_lot(owned.assignments, before)} if before else set()
                its = any(s.id == caller.ref and s.owner in mine for s in owned.sessions)
                if not (its and before and before.state == "open" and req.goal is not None and req.state is None):
                    raise refused("DIRECTOR", "un steward de lot n'écrit ici que l'objectif de son lot ouvert : le reste est au Directeur")
            was = before.state if before else "open"
            state = req.state or was
            now = d.Lot(before.name if before else name, goal if req.goal is not None else before.goal if before else "", state, born)
            self._store.set_lot(id, folded, now)
            acts = (["created"] if not before else ["goal"] if now.goal != before.goal else []) + (
                ["opened" if state == "open" else state] if state != was else []
            )
            for act in acts:
                text = f"{now.name} : « {before.goal} » → « {now.goal} »" if before and act == "goal" else now.name
                self._journal.write(id, caller, "lot", text, {"act": act})
        return self._lot_views(b, self._reading.carried(b.id))

    def rename(self, key: str, name: str, to: str, caller: Caller = DIRECTOR) -> Lots:
        """The board's lot `name` (found folded), whatever its state, renamed `to`: the same lot, its goal, state, cards (archived ones
        too) and conversations following, in one transaction. An open lot's steward is then told both names (`_align`), why not being
        `untold`; no card's handler is told and the journals keep the former name. The
        Director's alone (REFUSED `DIRECTOR`); `to` follows the rule of a new lot's name; NOT_FOUND `LOT`; REFUSED `LOT_TAKEN` when
        another lot holds `to` once folded, whatever its state: two lots are never merged. The same spelling writes nothing. One line
        `lot` in the board's journal. Returns the board's lots."""
        if not is_director(caller):
            raise refused("DIRECTOR", "seul le Directeur renomme un lot")
        to, _ = d.checked_lot(to)
        with self._lock, self._store.transaction():
            b = self._reading.need(key)
            id = rd.without_model(b)
            folded = fold(name.strip())
            there = self._store.lot(id, folded)
            if not there:
                raise not_found("LOT", f"le board {id} n'a pas de lot {name!r}")
            changed = there.name != to
            if changed:
                taken = self._store.lot(id, fold(to))
                if taken and fold(to) != folded:
                    state = {"open": "ouvert", "landed": "atterri", "abandoned": "abandonné"}[taken.state]
                    raise refused("LOT_TAKEN", f"le board {id} a déjà le lot « {taken.name} » ({state}) : deux lots ne se fusionnent pas")
                self._store.rename_lot(id, folded, fold(to), to)
                self._reading.read_cards(lambda c: c.relot(id, there.name, to), 0)
                # in this order: first the conversations a removed lot of the new name left are set aside (no lot's name has a `/`,
                # so none takes them back), then this lot's own follow it
                self._agents.rethread(f"board:{id}", f"lot:{to}", f"lot:{to}/retiré")
                self._agents.rethread(
                    f"board:{id}",
                    f"lot:{there.name}",
                    f"lot:{to}",
                    after=there.born_after,
                    rebrief=lambda brief: prompts.relotted(brief, id, b.name, to),  # a session born later starts from it
                )
                self._journal.write(id, caller, "lot", f"{there.name} → {to}", {"act": "renamed"})
        untold = self._align(key, id, replace(there, name=to), there.name, caller) if changed and there.state == "open" else ""
        return self._lot_views(b, self._reading.carried(id)).model_copy(update={"untold": untold})

    def _align(self, key: str, id: str, lot: Lot, former: str, caller: Caller) -> str:
        """The steward of `lot`, renamed from `former`, told to align: after its conversation at work or waiting to run, so that two alignments
        never cross, else in a new one. Why it was not told, empty when it was or the board has no such post; the renaming holds."""
        try:
            at_work = next((a.name for a in self._lot_conversations(id, lot) if _engaged(a) and not a.archived), "")
            self._message(key, prompts.lot_renamed(former, lot.name), caller, conversation=at_work, new=not at_work, lot=lot.name)
        except DomainError as e:
            return "" if e.code == "NO_LOT_STEWARD" else e.why
        return ""

    def remove(self, key: str, name: str, caller: Caller = DIRECTOR) -> Lots:
        """One of the board's lots removed, found by its name folded, if it carries no card (archived ones count: their history holds):
        REFUSED `CARRIED` otherwise. A lot that is not open is removed by the Director alone (REFUSED `DIRECTOR`): a session could else remove it,
        then declare it open. The cards are counted by Card, this lock released; so that no card takes the lot meanwhile (Card checks the
        lot and writes under its own lock, and the count waits for it), an open lot is shown landed for the count (one transaction), then
        removed, or opened again in its place with the goal it holds by then, a gesture of another caller in the window being kept.
        Returns the board's lots."""
        folded = fold(name.strip())
        if self._is_lot_steward(caller):
            raise refused("DIRECTOR", "un steward de lot ne retire aucun lot : c'est au Directeur")
        with self._lock, self._store.transaction():
            b = self._reading.need(key)
            id = rd.without_model(b)
            there = self._store.lot(id, folded)
            if not there:
                raise not_found("LOT", f"le board {id} n'a pas de lot {name!r}")
            if there.state != "open" and not is_director(caller):
                raise refused("DIRECTOR", "seul le Directeur retire un lot atterri ou abandonné")
            if there.state == "open":
                self._store.set_lot(id, folded, Lot(there.name, there.goal, "landed"))

        def reopen() -> None:
            if there.state == "open":
                with self._lock, self._store.transaction():
                    now = self._store.lot(id, folded)
                    if now and now.state == "landed":
                        self._store.set_lot(id, folded, Lot(now.name, now.goal, "open"))

        try:
            n = self._reading.carried(id).get(there.name, 0)
        except BaseException:
            reopen()
            raise
        if n:
            reopen()
            raise refused("CARRIED", f"le lot {there.name!r} porte {n} carte{'s' if n > 1 else ''} : on ne retire qu'un lot vide")
        try:
            owned = self._agents.owned_by([f"board:{id}"])[f"board:{id}"].assignments
            talks = [a for a in owned if a.thread == f"lot:{there.name}" and not a.archived]  # its steward's conversations go with it
            given = self._agents.owned_by([x.key for x in talks]).values()  # and what each delegated, which an archive takes too
            if any(_engaged(x) for x in talks) or any(
                s.live or s.pending for o in given for s in o.sessions
            ):  # all asked before any is archived: nothing brings one back
                raise refused("WORKING", f"une conversation du lot {there.name!r} travaille : arrêtez d'abord son run")
            for x in talks:
                self._agents.archive(x.key, caller, "lot retiré")
        except BaseException:
            reopen()  # WORKING: the steward is at work, the lot stays as it was
            raise
        with self._lock, self._store.transaction():
            if self._store.drop_lot(id, folded):
                self._journal.write(id, caller, "lot", there.name, {"act": "removed"})
        return self._lot_views(b, self._reading.carried(id))

    def talk(self, key: str, lot: str) -> LotTalk:
        """The conversations of a lot's steward, as `LotTalk` says it: what the console of the lot's page reads. NOT_FOUND `LOT` for a lot
        the board has not."""
        with self._lock:
            b = self._reading.need(key)
        id, there = self._lot_of(b, lot)
        try:
            post = rd.read(b).lots
        except DomainError:
            post = None
        mine, steward = self._lot_conversations(id, there), post.agent if post else ""
        return LotTalk(conversations=mine, steward=steward, steward_name=self._agents.agent_names([steward])[steward] if steward else "")

    def _tell(
        self, key: str, text: str, caller: Caller, lot: str, conversation: str, new: bool, files: list[Attachment] | None
    ) -> tuple[Told, str]:
        """The message to the steward of `lot`, in one of its conversations (see `Boards.tell`); with the lot's name as the board spells it."""
        if not files:
            checked_text(text)
        with self._lock:
            b = self._reading.need(key)
        id, there = self._lot_of(b, lot)
        x = rd.read(b)
        if x.lots is None:
            raise refused(
                "NO_LOT_STEWARD",
                f'le board {id} n\'a pas de steward de lot : son fichier le déclare, [lots] steward = "<agent>", dans le fichier du board',
            )
        if there.state != "open":
            why = "a atterri" if there.state == "landed" else "est abandonné"
            raise refused("LOT_NOT_OPEN", f"le lot {there.name!r} {why} : ses conversations se lisent, elles reprennent quand on le rouvre")
        preface = ""
        if not new:  # the choice is made here, among the lot's own: Agent picks by the thread, which a former lot of the name shares
            mine = self._lot_conversations(id, there)
            if not conversation:
                aimed = next((a for a in mine if not a.archived), None)
                new = aimed is None
            else:
                aimed = next((a for a in mine if a.name == conversation), None)
                if aimed is None:
                    raise not_found("CONVERSATION", f"pas de conversation {conversation!r} avec le steward du lot {there.name!r}")
            if aimed is not None and self._briefed_otherwise(id, aimed, there.name):
                preface = prompts.lot_name(there.name)
        birth = Birth(
            role=x.lots.agent,
            owner=f"board:{id}",
            title=opening_title(text) or clipped_title(f"Steward du lot {there.name}"),
            cwd=self._reading.folder_of(id),  # the board's folder, not its clone: it reads cards, not code
            brief="\n\n".join(p for p in (x.lots.brief, prompts.lot(id, x.name, there.name)) if p),
            threshold=x.lots.threshold,
            thread=f"lot:{there.name}",
        )
        told = self._agents.tell(
            Conversation(
                text=text, at=birth, director_only=True, conversation=conversation, new=new, files=list(files or []), preface=preface
            ),
            caller,
        )
        return told, there.name

    def _lot_of(self, b: BoardEntry, name: str) -> tuple[str, Lot]:
        """The board's lot `name` (found folded) with the board's id: NOT_FOUND `LOT` when it has none."""
        with self._lock:
            id = rd.without_model(b)
            there = self._store.lot(id, fold(name.strip()))
        if not there:
            raise not_found("LOT", f"le board {id} n'a pas de lot {name!r}")
        return id, there

    def _briefed_otherwise(self, board: str, talk: AssignmentView, lot: str) -> bool:
        """Whether the session that will read the next message of `talk` may know the lot by another name than `lot`: one due starts a new
        session, told the name again; else what it was last told under is what the board's journal says."""
        if talk.due or talk.current is None:
            return True
        with self._lock:
            lines = self._journals.of_each([f"board:{board}"], ["told"])
        named = [e.data.get("lot") for found in lines.values() for e in found if e.data.get("session") == talk.current.id]
        return not named or named[-1] != lot

    def _lot_conversations(self, board: str, lot: Lot) -> list[AssignmentView]:
        """The conversations of the lot's steward, archived ones too, newest first: the board's assignments of the thread `lot:<name>`
        born after the lot was declared."""
        return self._of_lot(self._agents.owned_by([f"board:{board}"])[f"board:{board}"].assignments, lot)

    @staticmethod
    def _of_lot(assignments: Sequence[AssignmentView], lot: Lot) -> list[AssignmentView]:
        return [a for a in assignments if a.thread == f"lot:{lot.name}" and a.id > lot.born_after]

    def _is_lot_steward(self, caller: Caller) -> bool:
        """Whether the caller is a session of a confined thread (`confined`): a lot's steward, or what it delegated (card 598)."""
        return caller.kind == "session" and confined(self._agents.chains.roots([caller.ref]).get(caller.ref, ("", False, ""))[2])

    def _lot_views(self, b: BoardEntry, carried: Mapping[str, int] | None = None) -> Lots:
        """The board's lots, open ones first, each with the cards it carries (`carried`, by name, read from Card: none given, none counted)."""
        got = carried or {}
        with self._lock:
            kept = self._store.lots(b.id)
        return Lots(board=b.id, lots=[LotView(name=x.name, goal=x.goal, state=x.state, cards=got.get(x.name, 0)) for x in kept])
