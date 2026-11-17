"""build: the composition root. It opens the one ledger and asks each brick to wire itself on it; it knows a brick only by its
interface (its package), never by its files or its adapters. The CLI and the gateway are handed what it builds; nothing else in
Debussy builds a brick.

    debussy = build()        # Debussy(sessions=…, assignments=…, boards=…, cards=…, lanes=…, host=…, queue=…): every brick, on the ledger and on the real adapters the environment names
    debussy.sweep()          # the engine's pass, every brick's, in order
    debussy.instance.about()  # which Debussy runs, for which instance; its session, who may restart it (`debussy.instance`)
    debussy.runtime.updates()  # the Debussy that runs on this host: its versions, its restart and update cycle (`debussy.runtime`)
    debussy.extensions.report  # the extensions the instance declares, and how each loaded (`kernel.extension`)
    debussy.account.show()    # the Claude Code account the sessions run under; its login, its logout, its quota, the one expected (`debussy.account`)
    init_ledger()            # the ledger created and migrated (`debussy start`)

`queue_pressure(host)`: how loaded the machine is, as the queue reads it (Host's strain). `queue_terms(cards, boards)`: what
an owner's board asks of its jobs (its id, its share of the queue).

Adding a brick: its field on `Debussy`, its `wire(ledger, settings)` call in `build`, its pass in `sweep`, its migrations in `schema`."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from debussy import account, agent, board, card, host, instance, lane, queue, runtime, session
from debussy.account import QuotaSampled
from debussy.host import Host, Sampled  # by name: on `Debussy`, `host` is the field
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError
from debussy.kernel.extension import Extensions
from debussy.kernel.instance import Priority
from debussy.kernel.settings import Settings
from debussy.queue import Pressure, Queue, Swept, Terms  # by name: on `Debussy`, `queue` is the field
from debussy.schema import open_ledger


@dataclass(frozen=True)
class Debussy:
    """The bricks, wired on one ledger (`sessions`; `assignments` above them: a role held for an owner, played by sessions; `boards` above
    both: a board owns its master; `cards` above them: a card owns its orchestrator and asks its board which state it may enter; `lanes`
    above the cards: a lane asks its board which state it may be born in; `host` beside the sessions: the machine they run on; `queue` beside them too: the line of the long commands they ask to run; `account`
    above them: the Claude Code account they run under, and its quota), the instance they run for (`debussy.instance`: its definition, its subjects, who may restart it), and the Debussy that runs it on
    this host (`debussy.runtime`: its version, its versions to take, its restart and update cycle, ADR 0064).
    An extension is handed the whole of it, its `settings` and its `extensions` included (ADR 0057)."""

    sessions: session.Sessions
    assignments: agent.Assignments
    boards: board.Boards
    cards: card.Cards
    lanes: lane.Lanes
    host: Host
    queue: Queue
    instance: instance.Keeper
    runtime: runtime.Runtime
    account: account.Accounts
    settings: Settings  # where the state is and which instance runs: what an extension reads to wire itself
    extensions: Extensions  # the instance's extensions, loaded after the bricks (`kernel.extension`, ADR 0057)

    def ranking(self) -> session.Rank | None:
        """The order of what waits for a place, as the instance's `[priority]` says it (ADR 0038): a session by the function of the agent
        that plays it (its role is the agent's id), the board and the state of the card it works for, found through its agent (Session
        names none of them). None: the instance orders nothing. The agents' functions are their files': read once for the pass, when
        it first ranks (Session ranks only when two sessions or more wait), never for a session."""
        priority = self.instance.definition.priority if self.instance.definition else Priority()
        if priority == Priority():
            return None
        places: dict[str, tuple[str, str]] = {}
        functions: dict[str, str] | None = None

        def function(role: str) -> str:
            nonlocal functions
            if not priority.functions:
                return ""
            if functions is None:
                functions = self.assignments.functions()
            return functions.get(role, "")

        def place(owner: str) -> tuple[str, str]:
            if owner not in places:
                holder = self.assignments.get(owner).assignment.owner if owner.startswith("assignment:") else owner
                kind, _, ref = holder.partition(":")
                if kind == "card":
                    card_ = self.cards.get(ref).card
                    places[owner] = (card_.board, card_.state)
                else:
                    places[owner] = (ref, "") if kind == "board" else ("", "")
            return places[owner]

        return lambda owner, role: priority.rank(function(role), *place(owner))

    def renewal(self, owner: str, role: str) -> session.Renewal | None:
        """When a session that waits gives way to a new one of its owner and role: its assignment's word (ADR 0042, D5), the pass's."""
        return self.assignments.renewal(owner, role)

    def sweep(self) -> dict[str, session.Swept | int | board.Synced | card.Released | lane.Woken | Sampled | QuotaSampled | Swept]:
        """The engine's pass over every brick, in order. Idempotent. An agent tells Session's when its sessions give way to a new one
        (`renewal`); its own, after it, tells the owner of a delegation that one of its runs ended (`report`: how many were told)."""
        return {
            "sessions": self.sessions.sweep(self.ranking(), self.renewal),
            "assignments": self.assignments.report(),
            "boards": self.boards.sync(),
            "cards": self.cards.sweep(),
            "host": self.host.sample(),
            "queue": self.queue.sweep(),
            "quota": self.account.sample(),
            "lanes": self.lanes.sweep(),  # the last: it reads the cards the others moved
        }


def queue_pressure(machine: Host) -> Callable[[], Pressure]:
    """How loaded the machine is, for the queue (which names no Host): Host's strain, read at each ask."""

    def pressure() -> Pressure:
        strain = machine.now().strain
        return Pressure(strain.level, strain.said)

    return pressure


def queue_terms(cards: card.Cards, boards: board.Boards) -> Callable[[str], Terms]:
    """What an owner's board asks of its jobs, for the queue (which names no board): the board its session works for, through Card's home
    (the card it belongs to, or the board whose master it is), and that board's share of the queue, which Board keeps. The Director, an
    engine entry, a session of no board or one that does not exist: no group."""

    def terms(owner: str) -> Terms:
        if ":" in owner or owner in ("director", "external"):  # a session is its bare id: any other party is no session's
            return Terms()
        try:
            home = cards.home(owner)
        except DomainError:
            return Terms()
        return Terms(home.board, boards.queue_share(home.board)) if home.board else Terms()

    return terms


def held_by(cards: card.Cards, lanes: lane.Lanes) -> Callable[[str], tuple[int, int]]:
    """What goes with a board that is deleted, for Board (which names neither): how many cards and how many lanes it has, archived
    ones too."""
    return lambda board: (cards.held(board), lanes.held(board))


def purge_by(cards: card.Cards, lanes: lane.Lanes) -> Callable[[str], None]:
    """How a board that is deleted loses its work, for Board (which names neither): its lanes, which hold cards, then its cards, each
    brick removing its own tables and archiving its own sessions."""

    def purge(board: str) -> None:
        lanes.purge(board)
        cards.purge(board)

    return purge


def build(settings: Settings | None = None) -> Debussy:
    s = settings or Settings.from_env()
    ledger = open_ledger(s.ledger)
    sessions = session.wire(ledger, s)
    assignments = agent.wire(
        ledger,
        s,
        sessions,
        functions=(*board.FUNCTIONS, *instance.FUNCTIONS),
        labels={**board.FUNCTIONS, **instance.FUNCTIONS},
        posts=lambda: [*keeper.posts(), *boards.posts()],
        works=lambda id: cards.works(id),
        denied=card.DENIED,
    )  # the agents the bricks above declare, the posts they give and who holds them (the instance's first), their work, what none runs
    boards = board.wire(
        ledger, s, assignments, held=lambda id: held_by(cards, lanes)(id), purge=lambda id: purge_by(cards, lanes)(id)
    )  # a board deleted loses its cards and its lanes, which are wired below
    accounts = account.wire(ledger, s, sessions)
    extensions = Extensions()  # filled once the bricks are there, for an extension is handed them
    here = runtime.wire(ledger, s)
    keeper = instance.wire(
        s, sessions, assignments, here, boards=boards, queue_held=lambda: line.held(), extensions=lambda: extensions.report
    )  # the line is wired below
    cards = card.wire(
        ledger,
        s,
        sessions,
        assignments,
        boards,
        cycle_for=lambda b: boards.cycles(b),
        quota=lambda worst: accounts.within(worst),
        wake=lambda b, state: waking(boards, keeper.start, b, state),
    )  # a routine asks the quota; a request wakes its post; a card is judged by its board's cycles (ADR 0065, D10)
    machine = host.wire(ledger, s)
    line = queue.wire(
        ledger, s, pressure=queue_pressure(machine), terms_for=queue_terms(cards, boards)
    )  # the root reads the machine and the boards for it
    lanes = lane.wire(ledger, s, sessions, boards, cards, assignments, cycle_for=lambda b: boards.cycles(b))
    debussy = Debussy(
        sessions=sessions,
        assignments=assignments,
        boards=boards,
        cards=cards,
        lanes=lanes,
        host=machine,
        queue=line,
        instance=keeper,
        runtime=here,
        account=accounts,
        settings=s,
        extensions=extensions,
    )
    extensions.load(s.instance, debussy)  # a declared extension absent or at fault is reported, never fatal
    return debussy


def waking(boards: board.Boards, start: Callable[[str, Caller], object], id: str, state: str) -> Callable[[str, Caller], bool] | None:
    """Whom a card entering `state` of the board `id` is told to (ADR 0051): the post whose requests the board holds, when the state is
    where a request is born and reopened: the Instance Master (a new subject of it), or the Board Master (its conversation). Card names no
    post; it is handed this (`start`: the Instance Master's, a new subject). A refusal (the pause) is `False`: the card is told by a later pass."""
    if state != board.REQUEST_ENTRY or (to := boards.addressee(id)) is None:
        return None
    kind, ref = to

    def tell(text: str, caller: Caller) -> bool:
        try:
            start(text, caller) if kind == "instance" else boards.tell(ref, text, caller)
        except DomainError:
            return False
        return True

    return tell


@dataclass(frozen=True)
class LedgerState:
    """What `init_ledger` found and did: the file, its schema version, the version it came from (0: created now)."""

    path: Path
    version: int
    migrated_from: int

    @property
    def what(self) -> str:
        if self.migrated_from == 0:
            return "created"
        return "up to date" if self.migrated_from == self.version else f"migrated v{self.migrated_from} -> v{self.version}"


def init_ledger(settings: Settings | None = None) -> LedgerState:
    """Create the ledger if it is not there, apply the migrations it lacks. Idempotent."""
    s = settings or Settings.from_env()
    ledger = open_ledger(s.ledger)
    return LedgerState(s.ledger, ledger.version, ledger.migrated_from)
