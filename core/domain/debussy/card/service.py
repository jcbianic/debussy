"""service: `Cards`, the deep module of the Card brick. Everything else (the ledger, the journal, the sessions a card owns) sits behind
its verbs:

  create(req, caller)           a new card: its title, brief, board and first state; the journal's first line says who created it;
                                its board's orchestrator started for it, if the board gives one
  get(key)                      a card, archived or not: its journal, the sessions it owns and its orchestrator, its artifacts and
                                decisions, and on a board the states it may be moved to and the decisions it awaits
  list(board=, state=, query=, archived=)  the cards not archived (by default), newest first, a page of them and how many match
  set_state(key, to, caller)    the card's state becomes `to` (a word its board admits), and the journal says so; the same word again
                                changes nothing; refused on an archived card
  archive(key, caller, reason)  out of the default lists and off its board, kept with its journal, which says who and why; nothing is
                                stopped, its sessions stay its own
  unarchive(key, caller, reason)  back in the lists and on its board (at its state: a stray if its board no longer declares it), its
                                state free to change again; the journal says who and why
  deposit(key, type, file, caller)   a file deposited on the card, of a type its board declares: kept in the media, written in the journal
  decide(key, req, caller)      a decision its board declares taken on the card, written in the journal and told to its orchestrator
  artifact(key, n)              where the file of the artifact at line `n` of its journal is kept
  write(key, req, caller)       a line of a kind its type declares written to its journal, told to its orchestrator
  tell(key, text, caller)       a message to its orchestrator, started on it if it has none (and its type gives one)
  relaunch(key, caller)         its orchestrator asked, in the brick's words, where the card is; started if it has none
  progress(key, text, caller)   where the card is, a line of the core's kind `progress`: the last one is shown with its activity
  on_board(board)               a board's cards not archived in its columns, each with the states it may be moved to (and why not)
                                and what it is doing now (its activity, ADR 0023)

The core gives a state no meaning (`model`): a card's board does. A card on a board is born in the board's first state and enters
another only when its board admits it (`Boards.admit`: a state it declares, from where the card is, what it takes to enter holding on
what the card gathered from its journal, its deposits and its decisions); the moves a card is shown are its board's judgement of each
state (`Boards.moves`), the same rule. The core moves no card of itself: its orchestrator does (ADR 0021). A card on no board takes any well-formed word. Each write reads what it decides on and writes in ONE transaction (BEGIN IMMEDIATE) under the ledger's lock, shared with the other
bricks wired on the same ledger."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

from debussy.board import (
    DIRECTOR_ONLY,
    FAILED,
    ORCHESTRATOR_ROLE,
    Boards,
    BoardView,
    CardTypeView,
    DecisionView,
    Facts,
    Orchestration,
    checked_id,
    checked_state,
)
from debussy.card import model as d
from debussy.card.media import Media
from debussy.card.model import CardEntry, Entry
from debussy.card.store import CardStore
from debussy.card.views import (
    ArtifactFile,
    ArtifactView,
    CardActivity,
    CardColumn,
    CardDetail,
    CardLane,
    CardListing,
    CardsOnBoard,
    CardView,
    Decide,
    Decided,
    DecisionTaken,
    DepositCount,
    EntryView,
    NewCard,
    PlacedCard,
    Write,
    Written,
)
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import now
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import checked_title
from debussy.session import Sessions, SessionView, Start, Tell, Told

TEXT_MAX = 4000  # a line written to a journal: a few paragraphs at most


class Cards:
    def __init__(self, ledger: Ledger, sessions: Sessions, boards: Boards, *, media: Path, clock: Callable[[], str] = now):
        """`media`: where the cards' artifacts are kept (`<runtime>/media/cards`)."""
        self._store, self._sessions, self._boards, self._clock = CardStore(ledger), sessions, boards, clock
        self._media = Media(media)
        self._lock = ledger.lock

    # ------------------------------------------------------------------------------------------------------------------ writes

    def create(self, req: NewCard, caller: Caller = DIRECTOR) -> CardView:
        title = checked_title(req.title, required=True)
        board = checked_id(req.board) if req.board.strip() else ""
        state = checked_state(req.state) if req.state.strip() else ""
        if req.type.strip() and not board:
            raise invalid("TYPE", "une carte sur aucun board n'a pas de type : c'est son board qui déclare ses types de carte")
        with self._lock, self._store.transaction():
            type = ""
            if board:
                first = self._boards.first(board)
                if state and state != first:
                    raise invalid("STATE", f"une carte du board {board} naît à {first}, pas à {state}")
                state, type = first, self._boards.card_type(board, req.type.strip()).id
            at = self._clock()
            c = self._store.add_card(
                CardEntry(
                    title,
                    at,
                    brief=req.brief.strip(),
                    board=board,
                    state=state,
                    updated_at=at,
                    requester=caller,
                    type=type,
                    state_at=at if state else "",
                )
            )
            self._store.write(Entry(c.id, at, caller, "created", title))
            if state:
                self._store.write(Entry(c.id, at, caller, "state", state))
        if board:
            self._orchestrate(c, caller)
        return CardView.of(c, self._names([caller]))

    def set_state(self, key: str, to: str, caller: Caller = DIRECTOR) -> CardView:
        state = checked_state(to)
        with self._lock, self._store.transaction():
            c = self._need(key)
            if c.archived_at is not None:
                raise refused("ARCHIVED", f"carte {c.id} archivée : son état ne change plus")
            if c.state != state:
                if c.board:
                    self._boards.admit(c.board, self._facts(c, self._store.journal(c.id)), state)
                at = self._clock()
                self._store.set_state(c.id, state, at)
                self._store.write(Entry(c.id, at, caller, "state", state))
            return self._view(self._need(key))

    def archive(self, key: str, caller: Caller = DIRECTOR, reason: str = "") -> CardView:
        """Out of the default lists and off its board; the card and its journal are kept, and the journal says who archived it and why.
        Idempotent: the first archiving stays. Nothing is stopped: the sessions it owns stay its own."""
        with self._lock, self._store.transaction():
            c = self._need(key)
            if c.archived_at is None:
                at = self._clock()
                self._store.archive(c.id, at, at)
                self._store.write(Entry(c.id, at, caller, "archived", reason.strip()))
            return self._view(self._need(key))

    def unarchive(self, key: str, caller: Caller = DIRECTOR, reason: str = "") -> CardView:
        """Back in the default lists and on its board, at the state it was archived at (a stray if its board no longer declares it), and
        its state may change again; the journal says who brought it back and why. Idempotent: a card not archived is left as it is."""
        with self._lock, self._store.transaction():
            c = self._need(key)
            if c.archived_at is not None:
                at = self._clock()
                self._store.archive(c.id, None, at)
                self._store.write(Entry(c.id, at, caller, "unarchived", reason.strip()))
            return self._view(self._need(key))

    def deposit(self, key: str, type: str, file: Path, caller: Caller = DIRECTOR) -> ArtifactView:
        """`file` deposited on the card as an artifact of `type`, which its board declares: copied into the media (with the lock
        released), then written in the journal. A deposit replaces nothing; the last of a type dates it."""
        with self._lock:
            c = self._live(key)
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, pas d'artefact (son board en déclare les types)")
        a = self._boards.artifact(c.board, Facts(type=c.type), type)
        name = self._media.keep(c.id, file)
        try:
            with self._lock, self._store.transaction():
                c = self._live(key)
                e = self._store.write(Entry(c.id, self._clock(), caller, "artifact", file.name, data={"type": a.id, "file": name}))
        except BaseException:
            self._media.drop(c.id, name)
            raise
        return ArtifactView.of(e, a.label, self._names([caller]))

    def decide(self, key: str, req: Decide, caller: Caller = DIRECTOR) -> Decided:
        """A decision taken on the card, if its board allows it (`Boards.allow`), written in the journal; then told to its orchestrator,
        unless it took it itself. The journal is the truth; the message wakes it, and a refused message leaves the decision taken."""
        with self._lock, self._store.transaction():
            c = self._live(key)
            if not c.board:
                raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, pas de décision (son board les déclare)")
            facts = self._facts(c, self._store.journal(c.id))
            ok = self._boards.allow(c.board, facts, req.decision, req.option, req.note, caller.kind == "director")
            note = req.note.strip()
            data = {"decision": ok.decision, "option": ok.option, "note": note, "green": "1" if ok.green else ""}
            e = self._store.write(Entry(c.id, self._clock(), caller, "decision", f"{ok.label} : {ok.option_label}", data=data))
        taken = DecisionTaken.of(e, self._names([caller]))
        text = f"Décision sur ta carte {c.id} « {c.title} » : {taken.text}" + (" (verte)" if ok.green else "") + "."
        told, why = self._tell_orchestrator(c, text + (f"\nNote : {note}" if note else ""), caller)
        return Decided(taken=taken, told=told, why=why)

    def write(self, key: str, req: Write, caller: Caller = DIRECTOR) -> Written:
        """A line written to the card's journal, of a kind its type declares and lets this caller write (`Boards.write`); the core's
        own kinds are its verbs'. Told to its orchestrator, unless it wrote it itself (as a decision)."""
        text = req.text.strip()
        if not text or len(text) > TEXT_MAX:
            raise invalid("TEXT", f"une ligne de journal : un texte de 1 à {TEXT_MAX} caractères")
        with self._lock, self._store.transaction():
            c = self._live(key)
            if not c.board:
                raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, son journal ne prend que ce que le core écrit")
            k = self._boards.write(c.board, Facts(state=c.state, type=c.type), req.kind, caller.kind)
            e = self._store.write(Entry(c.id, self._clock(), caller, k.id, text))
        told, why = self._tell_orchestrator(c, f"Au journal de ta carte {c.id} « {c.title} », {k.label} :\n{text}", caller)
        return Written(entry=EntryView.of(e, self._names([caller]), k.label), told=told, why=why)

    def tell(self, key: str, text: str, caller: Caller = DIRECTOR) -> Told:
        """A message to the card's orchestrator, woken even archived; when it has none, the message starts it, after what it is told
        first, if its board gives one."""
        with self._lock:
            c = self._need(key)
        o = self._boards.orchestration(c.board, c.type) if c.board else None
        if o is None:
            if (held := self._sessions.held(f"card:{c.id}", ORCHESTRATOR_ROLE)) is not None:  # one it has, whatever its board says now
                return self._sessions.tell(Tell(name=held.id, text=text), caller)
            where = f"le board {c.board} n'en donne pas à ses cartes ([orchestrator])" if c.board else "elle n'est sur aucun board"
            raise not_found("NO_ORCHESTRATOR", f"carte {c.id} : pas d'orchestrateur, {where}")
        return self._sessions.tell(self._address(c, o, text), caller)

    def relaunch(self, key: str, caller: Caller = DIRECTOR) -> Told:
        """The card's orchestrator asked, in the brick's words, where the card is, then to go on (ADR 0023); when the card has none,
        the orchestrator its type gives is started, told what it is told first."""
        with self._lock:
            c = self._need(key)
        orchestrator = self._sessions.held(f"card:{c.id}", ORCHESTRATOR_ROLE)
        return self.tell(key, d.relaunched(c) if orchestrator is not None else "", caller)

    def progress(self, key: str, text: str, caller: Caller = DIRECTOR) -> EntryView:
        """Where the card is, in a few words on one line: a line of the core's kind `progress` (ADR 0023), the last one shown with its
        activity. Refused on an archived card."""
        said = d.checked_progress(text)
        with self._lock, self._store.transaction():
            c = self._live(key)
            e = self._store.write(Entry(c.id, self._clock(), caller, "progress", said))
        return EntryView.of(e, self._names([caller]))

    # ------------------------------------------------------------------------------------------------------------------- reads

    def get(self, key: str) -> CardDetail:
        with self._lock:
            c = self._need(key)
            journal = self._store.journal(c.id)
            sessions = self._sessions.find(owner=f"card:{c.id}", archived=None)
            orchestrator = self._sessions.held(f"card:{c.id}", ORCHESTRATOR_ROLE)
        facts, on = self._facts(c, journal), c.board and c.archived_at is None
        t = self._boards.card_type(c.board, c.type if self._known(c) else "") if c.board else None
        kinds = {k.id: k.label for k in t.journal} if t else {}
        artifacts = {a.id: a.label for a in t.artifacts} if t else {}
        names = self._names([c.requester, *(e.actor for e in journal)])
        awaited = self._boards.awaited(c.board, facts) if on else []
        said = [e for e in journal if e.kind == "progress"]
        board = self._boards.view(c.board) if c.board else None
        doing = self._activity(c, journal, sessions, orchestrator, board, t, awaited, said[-1] if said else None, self._clock())
        return CardDetail(
            card=CardView.of(c, names),
            activity=doing,
            journal=[EntryView.of(e, names, kinds.get(e.kind, "")) for e in journal],
            sessions=sessions,
            orchestrator=orchestrator,
            type=t,
            writable=self._boards.writable(c.board, facts, "director") if on else [],
            artifacts=[ArtifactView.of(e, artifacts.get(e.data["type"], e.data["type"]), names) for e in journal if e.kind == "artifact"],
            decisions=[DecisionTaken.of(e, names) for e in journal if e.kind == "decision"],
            moves=self._boards.moves(c.board, facts) if on else [],
            awaited=awaited,
        )

    def artifact(self, key: str, n: str) -> ArtifactFile:
        """Where the file of the artifact at line `n` of the card's journal is kept, and the name it was deposited with."""
        with self._lock:
            c = self._need(key)
            e = self._store.entry(c.id, int(n)) if n.isdigit() else None
        if e is None or e.kind != "artifact":
            raise not_found("ARTIFACT", f"carte {c.id} : pas d'artefact {n!r}")
        path = self._media.path(c.id, e.data["file"])
        if not path.is_file():
            raise not_found("ARTIFACT", f"carte {c.id} : le fichier de l'artefact {n} n'est plus là ({path})")
        return ArtifactFile(path=str(path), name=e.text)

    def list(
        self, *, board: str = "", state: str = "", query: str = "", archived: bool | None = False, limit: int = 0, offset: int = 0
    ) -> CardListing:
        """The cards, newest first, narrowed by what is given (`query`: a text searched in the title and the brief; `archived`: by
        default the cards not archived, True the archived ones, None all). A page: `limit` cards (0: all) after `offset` skipped;
        `total` says how many match, whatever the page."""
        if limit < 0 or offset < 0:
            raise invalid("PAGE", f"page invalide : limit et offset comptent des cartes, pas {limit}, {offset}")
        with self._lock:
            found = self._store.listed(board=board, state=state, query=query, archived=archived, limit=limit, offset=offset)
            total = self._store.counted(board=board, state=state, query=query, archived=archived)
            names = self._names(c.requester for c in found)
            return CardListing(cards=[CardView.of(c, names) for c in found], total=total)

    def on_board(self, board: str) -> CardsOnBoard:
        """A board's cards not archived (the 500 newest), placed in its columns at their state, each with the states it may be moved to
        and why its board refuses the others (`Boards.moves`, asked for each card on what its journal holds) and the decisions it awaits
        (`Boards.awaited`); those at a state the board does not declare are
        `strays`. Its board is read from the ledger alone (`Boards.view`): the console polls it."""
        b = self._boards.view(board)  # the ledger's: what the board's page polls reads no file
        with self._lock:
            found = self._store.listed(board=b.id, limit=500)
            total = self._store.counted(board=b.id)
            weighed = self._store.weighed(c.id for c in found)
            said = self._store.progress(c.id for c in found)
            names = self._names(c.requester for c in found)
            owners = [f"card:{c.id}" for c in found]
            sessions = self._sessions.find(owners=owners, archived=None) if owners else []
        now, owned = self._clock(), {o: [s for s in sessions if s.owner == o] for o in owners}
        types = {x.id: x for x in b.types}
        facts = {c.id: self._facts(c, weighed[c.id]) for c in found}
        awaited = {c.id: self._boards.awaited(b.id, facts[c.id]) for c in found}
        placed = {
            c.id: PlacedCard(
                card=CardView.of(c, names),
                activity=self._activity(
                    c,
                    weighed[c.id],
                    owned[f"card:{c.id}"],
                    _held(owned[f"card:{c.id}"]),
                    b,
                    types.get(c.type) or b.types[0],
                    awaited[c.id],
                    said.get(c.id),
                    now,
                ),
                moves=self._boards.moves(b.id, facts[c.id]),
                awaited=awaited[c.id],
            )
            for c in found
        }
        at: dict[str, list[PlacedCard]] = {}
        for c in found:
            at.setdefault(c.state, []).append(placed[c.id])
        states = {s.id: s for s in b.states}
        columns = [
            CardColumn(
                id=col.id,
                label=col.label,
                lanes=[CardLane(state=s, label=states[s].label, start=states[s].start, cards=at.get(s, [])) for s in col.states],
                count=sum(len(at.get(s, [])) for s in col.states),
            )
            for col in b.columns
        ]
        strays = [placed[c.id] for c in found if c.state not in states]
        return CardsOnBoard(board=b.id, columns=columns, strays=strays, total=total)

    # --------------------------------------------------------------------------------------------------------------- internals

    def _orchestrate(self, c: CardEntry, caller: Caller) -> None:
        """The orchestrator of a new card started, if its board gives one; with the lock released, once the card is written. A refusal
        (the pause) leaves the card without one: the first message told to it starts it (`tell`)."""
        o = self._boards.orchestration(c.board, c.type)
        if o is None:
            return
        try:
            self._sessions.tell(self._address(c, o), caller)
        except DomainError:
            return

    @staticmethod
    def _address(c: CardEntry, o: Orchestration, text: str = "") -> Tell:
        """A tell to the card's orchestrator, the session the card holds in its role: started by it, with what its board says and its
        card as instructions, if it has none."""
        start = Start(title=f"Orchestrateur de la carte {c.id}", model=o.model, cwd=o.cwd, instructions=d.briefed(c, o.brief))
        return Tell(owner=f"card:{c.id}", role=ORCHESTRATOR_ROLE, name=d.orchestrator(c.id), text=text, start=start)

    def _names(self, parties: Iterable[Caller]) -> dict[str, str]:
        """The names of the sessions among `parties`, which a view shows by their names (`kernel.caller.shown`)."""
        return self._sessions.names(p.ref for p in parties if p.kind == "session")

    def _view(self, c: CardEntry) -> CardView:
        return CardView.of(c, self._names([c.requester]))

    @staticmethod
    def _activity(
        c: CardEntry,
        journal: Sequence[Entry],
        owned: Sequence[SessionView],
        orchestrator: SessionView | None,
        board: BoardView | None,
        type: CardTypeView | None,
        awaited: Sequence[DecisionView],
        said: Entry | None,
        now: str,
    ) -> CardActivity:
        """What the card is doing now (ADR 0023), from its state and its board's end states, the decisions it awaits that the Director
        alone takes, its type's orchestrator, the sessions it owns and their trees, and its journal (its deposits, its last progress):
        `journal` holds at least its deposits and its decisions."""
        active = sum(s.status in ("starting", "running") for s in owned) + sum(s.tree_active for s in owned)
        ends = {s.id for s in board.states if s.end} if board is not None else set()
        mine = [x for x in awaited if x.by == DIRECTOR_ONLY]
        entered = c.state_at or c.created_at
        deposits, _ = d.fold(journal)
        counts = Counter(e.data["type"] for e in journal if e.kind == "artifact")
        awaiting = d.awaiting_since([x.on for x in mine], deposits, {e.id: e.at for e in journal if e.id is not None}, entered)
        word = d.activity(
            end=c.state in ends,
            awaits=bool(mine),
            failed_first=board is not None and board.activity.first == FAILED,
            orchestrated=type is not None and type.orchestrator is not None,
            orchestrator=orchestrator.status if orchestrator is not None else "",
            active=active,
        )
        rested = (orchestrator.ended_at or orchestrator.started_at) if orchestrator is not None else ""
        since = {"awaits": awaiting, "failed": rested, "idle": rested, "queued": orchestrator.started_at if orchestrator else ""}
        threshold = board.activity.late if board is not None else 0
        return CardActivity(
            word=word,
            since=since.get(word) or entered,
            late=bool(mine) and bool(threshold) and d.minutes(awaiting, now) >= threshold,
            orchestrator=orchestrator.id if orchestrator is not None else "",
            orchestrator_name=orchestrator.name if orchestrator is not None else "",
            active=active,
            cost_usd=round(sum(s.tree_cost_usd for s in owned), 6),
            deposited=[DepositCount(id=a.id, label=a.label, count=counts[a.id]) for a in (type.artifacts if type else [])],
            progress=said.text if said is not None else "",
            progress_at=said.at if said is not None else "",
        )

    def _facts(self, c: CardEntry, journal: Iterable[Entry]) -> Facts:
        """What the card's board reads: where it is, its deposits and its decisions, by their place in the journal."""
        deposits, decisions = d.fold(journal)
        return Facts(state=c.state, type=c.type, deposits=deposits, decisions=decisions)

    def _known(self, c: CardEntry) -> bool:
        """Whether the card's board still declares its type (a type removed since: the board's first is read in its place)."""
        try:
            self._boards.card_type(c.board, c.type)
        except DomainError:
            return False
        return True

    def _tell_orchestrator(self, c: CardEntry, text: str, caller: Caller) -> tuple[str, str]:
        """`text` told to the card's orchestrator, with how to read the card again, unless it is the caller or there is none: what the
        telling came to (`Told.outcome`, empty: not told) and why (a refusal, a hold). The journal stays the truth."""
        orchestrator = self._sessions.held(f"card:{c.id}", ORCHESTRATOR_ROLE)
        if orchestrator is None or (caller.kind == "session" and caller.ref == orchestrator.id):
            return "", ""
        try:
            told = self._sessions.tell(Tell(name=orchestrator.id, text=f"{text}\nRelis-la : `debussy card show --id {c.id}`."), caller)
        except DomainError as err:
            return "", err.why
        return told.outcome, told.why

    def _live(self, key: str) -> CardEntry:
        c = self._need(key)
        if c.archived_at is not None:
            raise refused("ARCHIVED", f"carte {c.id} archivée : plus rien ne s'y dépose ni ne s'y décide")
        return c

    def _need(self, key: str) -> CardEntry:
        c = self._store.card(d.key(key))
        if c is None:
            raise not_found("UNKNOWN", f"pas de carte {key!r}")
        return c


def _held(owned: Sequence[SessionView]) -> SessionView | None:
    """The card's orchestrator among the sessions it owns (newest started first), the pick `Sessions.held` makes: the one in the role
    `card-orchestrator` not archived, else the newest archived. Applied to the sessions a board's page has already read."""
    held = [s for s in owned if s.role == ORCHESTRATOR_ROLE]
    return next((s for s in held if not s.archived), held[0] if held else None)
