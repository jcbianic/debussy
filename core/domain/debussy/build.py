"""build: the composition root. It opens the one ledger and asks each brick to wire itself on it; it knows a brick only by its
interface (its package), never by its files or its adapters. The CLI and the gateway are handed what it builds; nothing else in
Debussy builds a brick.

    debussy = build()        # Debussy(sessions=…, assignments=…, boards=…, cards=…, journal=…, host=…, queue=…): every brick, on the ledger and on the real adapters the environment names
    debussy.sweep()          # the engine's pass, every brick's, in order
    debussy.journal.page("board:self")  # the journal at a scope (a card, a board, `*`): its lines as a person reads them, a UTC day a page
    debussy.instance.about()  # which Debussy runs, for which instance; its session, who may restart it (`debussy.instance`)
    debussy.runtime.updates()  # the Debussy that runs on this host: its versions, its restart and update cycle (`debussy.runtime`)
    debussy.extensions.report  # the extensions the instance declares, and how each loaded (`kernel.extension`)
    debussy.account.show()    # the Claude Code account the sessions run under; its login, its logout, its quota, the one expected (`debussy.account`)
    init_ledger()            # the ledger created and migrated (`debussy start`)

`queue_pressure(host)`: how loaded the machine is, as the queue reads it (Host's strain). `queue_terms(cards, boards)`: what
an owner's board asks of its jobs (its id, its share of the queue). `card_jobs(line)`: the live jobs of the queue, as Card is handed them
(each a wait of the card its session belongs to); `card_history(line)`: every job some sessions asked, live or ended, for the card's timeline. `queue_named(sessions, assignments, cards)`: who an owner is, its agent, card and board.
`marking(mark, stamp)`: where the ledger stands and where the instance's files the console's shell reads stand (`Keeper.stamp`), in one
mark: `Debussy.mark`, which the gateway watches (ADR 0087, amended); a step of the pass keeps the ledger's own.

Adding a brick: its field on `Debussy`, its `wire(ledger, settings)` call in `build`, its pass in `sweep`, its migrations in `schema`."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path

from debussy import account, agent, board, card, documents, git, host, ids, instance, library, plan, queue, runners, runtime, session
from debussy.account import QuotaSampled
from debussy.documents import Documents  # by name: on `Debussy`, `documents` is the field
from debussy.host import Host, Sampled  # by name: on `Debussy`, `host` is the field
from debussy.journal import Journal
from debussy.kernel.caller import Caller, engine, is_director
from debussy.kernel.clock import seconds
from debussy.kernel.errors import DomainError, refused
from debussy.kernel.extension import Extensions, condemned
from debussy.kernel.instance import Priority
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger, LedgerTime
from debussy.library import Upstream  # by name: on `Debussy`, `library` is the field
from debussy.plan import Plan
from debussy.queue import JobView, Named, Pressure, Queue, Swept, Terms  # by name: on `Debussy`, `queue` is the field
from debussy.runners import HUB
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import Tell


@dataclass(frozen=True)
class Debussy:
    """The bricks, wired on one ledger (`sessions`; `assignments` above them: a role held for an owner, played by sessions; `boards` above
    both: a board owns its steward; `cards` above them: a card owns its handler and asks its board which state it may enter; `host` beside the sessions: the machine they run on; `queue` beside them too: the line of the long commands they ask to run; `account`
    above them: the Claude Code account they run under, and its quota), the instance they run for (`debussy.instance`: its definition, its subjects, who may restart it), and the Debussy that runs it on
    this host (`debussy.runtime`: its version, its versions to take, its restart and update cycle, ADR 0064).
    An extension is handed the whole of it, but takes only the part `interface.json` lists, the members down to the verb and the names
    it imports (ADR 0057, card 515)."""

    sessions: session.Sessions
    assignments: agent.Assignments
    documents: Documents  # the documents an agent keeps, read and edited from its page (ADR 0068), beside Agent
    library: Upstream  # the instance's fonds, below the bricks: what it pulls from a library and keeps (the avatars: `library.avatars`, ADR 0116)
    boards: board.Boards
    cards: card.Cards
    plans: Plan  # what the Director means to do before a card is born (ADR 0110): the plan's intakes, above Board and Card
    journal: Journal  # the journal read at any scope, by the readers of Card and of Board (ADR 0070)
    host: Host
    queue: Queue
    instance: instance.Keeper
    runtime: runtime.Runtime
    runners: runners.Runners  # the register of the places where runs happen, the Hub's own among them (ADR 0106)
    account: account.Accounts
    settings: Settings  # where the state is and which instance runs: what an extension reads to wire itself
    mark: Callable[[bool], str | None]  # `Ledger.mark` and the instance's stamp (`marking`): what the gateway watches (ADR 0087)
    metered: Callable[
        [], AbstractContextManager[LedgerTime]
    ]  # `Ledger.metered`: what a scope took of the ledger's lock (the gateway's requests, the pass)
    reading: Callable[[], AbstractContextManager[None]]  # `Ledger.reading`: a scope whose reads wait for no lock (the gateway's, ADR 0095)
    extensions: Extensions  # the instance's extensions, loaded after the bricks (`kernel.extension`, ADR 0057)

    def ranking(self) -> session.Rank | None:
        """The order of what waits for a place, as the instance's `[priority]` says it (ADR 0038): a session by the kind of post the agent
        that plays it holds (its role is the agent's id), the board and the state of the card it works for, found through its agent (Session
        names none of them). None: the instance orders nothing. The kinds of post are the boards' and the instance's: read once for the pass, when
        it first ranks (Session ranks only when two sessions or more wait), never for a session."""
        priority = self.instance.definition.priority if self.instance.definition else Priority()
        if priority == Priority():
            return None
        places: dict[str, tuple[str, str]] = {}
        kinds: dict[str, str] | None = None

        def function(role: str) -> str:
            nonlocal kinds
            if not priority.posts:
                return ""
            if kinds is None:
                kinds = self.assignments.kinds()
            return kinds.get(role, "")

        def place(owner: str) -> tuple[str, str]:
            if owner not in places:
                holder = self.assignments.get(owner, named=False).assignment.owner if owner.startswith("assignment:") else owner
                kind, _, ref = holder.partition(":")
                if kind == "card":
                    known = self.cards.known([holder]).get(holder)
                    places[owner] = (known.board, known.state) if known else ("", "")
                else:
                    places[owner] = (ref, "") if kind == "board" else ("", "")
            return places[owner]

        return lambda owner, role: priority.rank(function(role), *place(owner))

    def sweep(
        self,
    ) -> dict[
        str,
        session.Swept | int | board.Synced | board.Opened | card.Released | Sampled | QuotaSampled | Swept | dict[str, LedgerTime] | None,
    ]:
        """The engine's pass over every brick, in order. Idempotent. Each agent brick gives Session, at the wiring, what its sessions are told at each launch
        (`terms`); its own, after it, tells the owner of a delegation that one of its runs ended (`report`: how many were told).
        `lock` says what each step took of the ledger's lock."""
        lock: dict[str, LedgerTime] = {}

        def step[T](name: str, run: Callable[[], T]) -> T:
            with self.metered() as took:
                done = run()
            lock[name] = took
            return done

        return {
            # Account's pass comes first: the PACE barrier of Session's pass judges the reading the probe has just made fresh (card 109)
            "quota": step("quota", self.account.sample),
            "runners": step("runners", self.runners.sweep),
            "sessions": step("sessions", lambda: self.sessions.sweep(self.ranking())),
            "assignments": step("assignments", self.assignments.report),
            "rewordings": step("rewordings", self.instance.sweep),
            "boards": step("boards", self.boards.sync),
            "plan": step("plan", self.plans.sync),
            "cards": step("cards", self.cards.sweep),
            "board": step("board", self.boards.sweep),
            "host": step("host", self.host.sample),
            "queue": step("queue", self.queue.sweep),
            "jobs": step("jobs", lambda: self.queue.report(self._told)),
            "lock": lock,
        }

    def _told(self, job: JobView) -> bool:
        """The end of a detached job, told to its owner when that is a session (its key is its id): it wakes, as at the end of a delegation's
        run. Any other owner (the Director, an engine entry) has no one to wake: it is marked told. False: refused (the pause), said again."""
        if ":" in job.owner or is_director(job.owner) or job.owner == "external":
            return True
        lasted = f", en {round(seconds(job.started_at, job.ended_at) / 60)} min" if job.started_at and job.ended_at else ""
        how = "perdu" if job.lost else "expiré" if job.state == "expired" else f"code {job.returncode}"
        text = f"Ton job {job.id} (`{job.command}`) a fini : {how}{lasted}. Sa sortie : `debussy run output --id {job.id}`."
        try:
            self.sessions.tell(Tell(name=job.owner, text=text), engine("sweep"))
        except DomainError:
            return False
        return True


def queue_pressure(machine: Host) -> Callable[[], Pressure]:
    """How loaded the machine is, for the queue (which names no Host): Host's strain, read at each ask."""

    def pressure() -> Pressure:
        strain = machine.now().strain
        return Pressure(strain.level, strain.said)

    return pressure


def queue_terms(cards: card.Cards, boards: board.Boards) -> Callable[[str], Terms]:
    """What an owner's board asks of its jobs, for the queue (which names no board): the board its session works for, through Card's home
    (the card it belongs to, or the board whose steward it is), and that board's share of the queue, which Board keeps. The Director, an
    engine entry, a session of no board or one that does not exist: no group."""

    def terms(owner: str) -> Terms:
        if ":" in owner or is_director(owner) or owner == "external":  # a session is its bare id: any other party is no session's
            return Terms()
        try:
            home = cards.home(owner)
        except DomainError:
            return Terms()
        return Terms(home.board, boards.queue_share(home.board)) if home.board else Terms()

    return terms


def queue_named(sessions: session.Sessions, assignments: agent.Assignments, cards: card.Cards) -> Callable[[str], Named]:
    """Who an owner is, for the queue (which names no brick), read once when its job is deposited: the Director is « Directeur », a party
    that is no session is its key. A session is its agent first when an assignment plays it (`persona`), then its card and its board, through
    Card's home; with no agent it is its own name. A sub-session is not climbed up to its agent: it shows its session's name. Any refusal
    leaves the key."""

    def named(owner: str) -> Named:
        if is_director(owner):
            return Named("Directeur")
        if ":" in owner or owner == "external":
            return Named(owner)
        try:
            view = sessions.get(owner).session
            persona = assignments.persona(view.owner)
            home = cards.home(owner)
        except DomainError:
            return Named(owner)
        where = [(f"agent:{persona.id}", persona.name)] if persona else []
        if home.card:
            where.append((f"card:{home.card}", f"carte #{home.card}"))
        if home.board:
            where.append((f"board:{home.board}", home.board_name))
        return Named(persona.name if persona else sessions.names([owner]).get(owner, owner), tuple(where))

    return named


def _board_of(cards: card.Cards, owner: str) -> str | None:
    """The board an owner leads to: `board:<id>` itself, a card (`card:<n>`) the board it is on; None for any other owner or a card unknown."""
    kind, _, ref = owner.partition(":")
    if kind == "board":
        return ref
    if kind == "card":
        known = cards.known([owner]).get(owner)
        return known.board if known else None
    return None


def delegation_team(cards: card.Cards, boards: board.Boards) -> Callable[[str], list[str] | None]:
    """The team a delegation's birth is bounded to (ADR 0079), for Agent (which names no board): the root owner of its chain says the board,
    a card (`card:<n>`) through the board it is on, a board (`board:<id>`) itself, and that board's team is Board's. The Director, the
    instance, `hr`, a conversation of the ADR 0050 and a card that does not exist: no bound."""

    def team(owner: str) -> list[str] | None:
        id = _board_of(cards, owner)
        return boards.team(id) if id is not None else None

    return team


def team_members(cards: card.Cards, boards: board.Boards) -> Callable[[str], tuple[str, list[str]] | None]:
    """The whole team of an owner, for Agent's documents (card 420): the owner's board (as `delegation_team` finds it) as `board:<id>`, and
    its team bounded or not. None for an owner that leads to no board, or to one that does not exist."""

    def members(owner: str) -> tuple[str, list[str]] | None:
        id = _board_of(cards, owner)
        agents = boards.team(id, whole=True) if id is not None else None
        return (f"board:{id}", agents) if agents is not None else None

    return members


def board_guidance(cards: card.Cards, boards: board.Boards) -> Callable[[str, str], str]:
    """What the board an owner leads to tells an agent of its team (ADR 0121), for Agent (which names no board): the root owner of a chain
    says the board (as `team_members` finds it), and the text is Board's (`Boards.guidance`). Empty for a root that leads to no board:
    the Director, the instance, a card that does not exist."""

    def guidance(root: str, agent: str) -> str:
        id = _board_of(cards, root)
        return boards.guidance(id, agent) if id is not None else ""

    return guidance


def product_clone(boards: board.Boards, s: Settings) -> Path | None:
    """Where the Product's clone is on this machine: the first board whose default repository is the instance's `product` and whose
    clone is there (None when the instance names no Product or none is cloned). Read on demand, never polled."""
    product = s.instance.product if s.instance else None
    if not product:
        return None
    for b in boards.list().boards:
        for r in boards.repositories(b.id):
            if r.default and r.repository == product and r.present:
                return Path(r.path)
    return None


def _job(j: queue.JobView) -> card.Job:
    """A job of the queue as Card is handed it: its three stamps (the start only once it has run), how it ended and its code."""
    return card.Job(
        j.id,
        j.owner,
        j.command,
        j.requested_at,
        j.started_at or "",
        j.place or 0,
        j.ended_at or "",
        j.ending,
        j.returncode,
        j.detached,
        j.cwd,
    )


def card_history(line: queue.Queue) -> Callable[[Sequence[str]], list[card.Job]]:
    """Every job these sessions asked, live or ended, for Card's timeline (the cold path: the ledger alone, by the owner index)."""
    return lambda owners: [_job(j) for j in line.of(owners)]


def card_jobs(line: queue.Queue) -> Callable[[], list[card.Job]]:
    """The jobs that wait or run, for Card (which names no Queue): read at each ask, by the queue's own list, none that ended."""

    def jobs() -> list[card.Job]:
        return [_job(j) for j in line.list(history=0)]

    return jobs


def build(settings: Settings | None = None) -> Debussy:
    s = settings or Settings.from_env()
    debussy = _wired(s, open_ledger(s.ledger))
    debussy.extensions.load(
        s.instance, debussy, faults=condemned(s.runtime).get("failed")
    )  # a declared extension absent or at fault is reported, never fatal
    return debussy


def _wired(s: Settings, ledger: Ledger) -> Debussy:
    """Every brick wired on `ledger`, the extensions not loaded yet. On a ledger new on this machine, the bricks adopt what the instance's
    repository carries as they wire (ADR 0076, D7): whoever creates the ledger wires them, `init_ledger` too."""
    register = runners.wire(ledger, s.runtime / "runners")  # the register of the runners, below the bricks
    sessions = session.wire(
        ledger,
        s,
        runners=register,
        terms=lambda owner, role: assignments.terms(owner, role),
        labels=lambda owners: assignments.labels(owners),
        pace=lambda runner: (
            accounts.holds() if runner == HUB else ""
        ),  # a runner's quota is unknown until its account is read there (ADR 0085)
    )  # the quota's pace holds a run back, said by Account from the ledger alone; an assignment says at each launch of its sessions when they give way and the tools they must have, and how a person reads them
    draft = instance.drafting(s)  # the instance's draft when its folder is a repository of its own (card 331); else None: written in place
    upstream = library.wire(
        s,
        draft,
        names=lambda ids: assignments.agent_names(ids),
        files=lambda: assignments.installs(),
        holders=lambda: library.inverted(assignments.installs()),
        called=lambda: {library.bare(c.name) for c in sessions.skill_calls()},
    )  # the one upstream of the instance, the fonds: Agent's kinds and Board's declare theirs on it; it asks the agents for their names, their files and the skills each installs by these ports
    assignments = agent.wire(
        ledger,
        s,
        sessions,
        labels={**board.FUNCTIONS, **instance.FUNCTIONS},
        posts=lambda: [*keeper.posts(), *boards.posts()],
        recruits=lambda: boards.recruited(),
        works=lambda id: cards.works(id),
        denied=card.DENIED,
        reads=git.READS,
        places=lambda owners: {**boards.named(owners), **plans.named(owners), **{o: k.title for o, k in cards.known(owners).items()}},
        threads=board.THREADS,
        team=lambda owner: delegation_team(cards, boards)(owner),
        members=lambda owner: team_members(cards, boards)(owner),
        guidance=lambda root, agent: board_guidance(cards, boards)(root, agent),
        paused=lambda owner: any(k.aside for k in cards.known([owner]).values()),
        upstream=upstream,
        draft=draft,
    )  # the agents the bricks above declare, the posts they give and who holds them (the instance's first), their work, what none runs
    docs = documents.wire(
        s, draft, kept=lambda id: assignments.kept(id), repo=lambda: product_clone(boards, s)
    )  # the documents an agent keeps: it gives what an agent keeps (`kept`), the boards where the Product's clone is
    boards = board.wire(
        ledger,
        s,
        assignments,
        cards=lambda: cards,
        quota=lambda worst: accounts.within(worst),
        upstream=upstream,
        draft=draft,
    )  # a board deleted loses its cards, which are wired below
    accounts = account.wire(ledger, s, sessions, server=lambda name: assignments.server(name))
    extensions = Extensions()  # filled once the bricks are there, for an extension is handed them
    here = runtime.wire(ledger, s)
    keeper = instance.wire(
        s,
        sessions,
        assignments,
        here,
        boards=boards,
        queue_held=lambda: line.held(),
        closed=lambda: accounts.quota().closed,
        quota_queued=lambda: cards.quota_queued(),
        carded=lambda: cards.list(limit=1).total > 0,
        extensions=lambda: extensions.report,
        upstream=upstream,
        draft=draft,
        mark=ledger.mark,
    )  # the line is wired below
    cards = card.wire(
        ledger,
        s,
        sessions,
        assignments,
        boards,
        cycle_for=lambda b: boards.cycles(b),
        post_of=board.post_of,
        confined=board.confined,
        wake=lambda b, state: waking(boards, keeper.start, b, state),
        jobs=lambda: card_jobs(line)(),
        history=lambda owners: card_history(line)(owners),
        runners=register,
    )  # a request wakes its post; a card is judged by its board's cycles (ADR 0065, D10); its jobs are the queue's
    journal = Journal(ledger, readers=(cards.reader(), boards.reader()))  # what each owner's lines say is its reader's
    machine = host.wire(ledger, s)
    line = queue.wire(
        ledger,
        s,
        pressure=queue_pressure(machine),
        terms_for=queue_terms(cards, boards),
        named_for=queue_named(sessions, assignments, cards),
    )  # the root reads the machine, the boards and the agents for it
    plans = plan.wire(
        ledger,
        file=s.instance.folder / "plans" / "plan.toml" if s.instance else None,
        boards=boards,
        cards=cards,
        agents=assignments,
        directors=s.directors.logins,
        runners=register,
    )  # above Board and Card, beside the instance's module; its file is read where the boards' folder is
    return Debussy(
        sessions=sessions,
        assignments=assignments,
        library=upstream,
        documents=docs,
        boards=boards,
        cards=cards,
        plans=plans,
        journal=journal,
        host=machine,
        queue=line,
        instance=keeper,
        runtime=here,
        runners=register,
        account=accounts,
        settings=s,
        mark=marking(ledger.mark, keeper.stamp),
        metered=ledger.metered,
        reading=ledger.reading,
        extensions=extensions,
    )


def marking(mark: Callable[[bool], str | None], stamp: Callable[[], str]) -> Callable[[bool], str | None]:
    """`mark` (`Ledger.mark`), followed by `stamp` (`Keeper.stamp`): a mark that moves when the ledger or one of the instance's files
    the console's shell reads moves, so that the console reads those files again when they move, as it does a read of the ledger, and
    not on a timer (ADR 0087, amended). None, as the ledger's, while its lock is held and `wait` is False (the stamp is then not read)."""

    def marked(wait: bool) -> str | None:
        found = mark(wait)
        return None if found is None else f"{found}.{stamp()}"

    return marked


def waking(boards: board.Boards, start: Callable[[str, Caller], object], id: str, state: str) -> Callable[[str, Caller], bool] | None:
    """Whom a card entering `state` of the board `id` is told to (ADR 0051): the post whose requests the board holds, when the state is
    where a request is born and reopened: the Instance Steward (a new subject of it), or the Board Steward (its conversation). Card names no
    post; it is handed this (`start`: the Instance Steward's, a new subject). A refusal (the pause) is `False`: the card is told by a later pass."""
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
    """What `init_ledger` found and did: the file, its schema version, and the version it came from (0: created now)."""

    path: Path
    version: int
    migrated_from: int

    @property
    def what(self) -> str:
        if self.migrated_from == 0:
            return "created"
        return "up to date" if self.migrated_from == self.version else f"migrated v{self.migrated_from} -> v{self.version}"


IDS_FROM = "v0.2.0-nightly.14"  # the version that still gives the files their emitted ids (ADR 0076): the way through for a ledger that never got them


def _before_ids(path: Path) -> bool:
    """Whether the ledger at `path` never had its files given their emitted ids: made before migration `ids.SCHEMA_V2` (card 58), or still
    holding a correspondence in `id_rekey`. Read only, on a connection that cannot write: the file is left as it was."""
    if not path.is_file():
        return False
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        version = int(conn.execute("PRAGMA user_version").fetchone()[0])
        if 0 < version < MIGRATIONS.index(ids.SCHEMA_V2) + 1:
            return True
        has = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'id_rekey'").fetchone()
        return bool(has and conn.execute("SELECT EXISTS (SELECT 1 FROM id_rekey)").fetchone()[0])
    finally:
        conn.close()


def init_ledger(settings: Settings | None = None) -> LedgerState:
    """Create the ledger if it is not there, apply the migrations it lacks. Idempotent. The one opener that migrates: `debussy start`
    calls it before the services start, and at each restart while they are down (an update is one). A ledger behind this code is
    migrated by the instance's own Debussy alone (`its_own_debussy`): a checkout started on it is refused, the file left as it was.
    A ledger whose files never got their emitted ids (before `ids.SCHEMA_V2`, or `id_rekey` not empty) is refused first (LEDGER_BEFORE_IDS,
    ADR 0076, card 249), unread but for a read-only probe: it goes through `IDS_FROM` once."""
    s = settings or Settings.from_env()
    if _before_ids(s.ledger):  # before anything opens, migrates or writes it
        raise refused(
            "LEDGER_BEFORE_IDS",
            f"Le ledger {s.ledger} date d'avant les ids émis (carte 58) : cette version ne sait plus les donner aux fichiers de l'instance. "
            f"Rien n'a été touché. Épingle d'abord {IDS_FROM} (le pin de debussy dans le pyproject.toml de l'instance), démarre-la une "
            "fois, puis monte de version.",
        )
    try:
        ledger = open_ledger(s.ledger)
    except DomainError as e:
        if e.code != "LEDGER_BEHIND":
            raise
        its_own_debussy(s, Path(__file__))
        ledger = open_ledger(s.ledger, migrate=True)
    if ledger.migrated_from == 0:
        _wired(s, ledger)  # a ledger new on this machine: its boards and agents adopted now; the services will find it made, and adopt none
    runtime.wire(ledger, s).serve()  # this Debussy is the ledger's engine from now on: what a session's CLI is compared to
    return LedgerState(s.ledger, ledger.version, ledger.migrated_from)


def _installs(venv: Path, code: Path) -> bool:
    """Whether `code` is of the Debussy `venv` installs: a file inside it, or one of the checkout it installs by its path (`debussy
    instance init --dev`: a `.pth` of its packages names a folder above `code`). That checkout is the instance's pin, as a tag is."""
    if venv.resolve() in code.parents:
        return True
    for pointer in venv.glob("lib/python*/site-packages/*.pth"):
        try:
            named = [Path(line.strip()) for line in pointer.read_text(errors="replace").splitlines() if line.strip()]
        except OSError:
            continue
        if any(folder in code.parents for folder in named):
            return True
    return False


def its_own_debussy(s: Settings, code: Path) -> None:
    """Refused (LEDGER_NOT_ITS_DEBUSSY) when the instance installs its own Debussy (a `.venv` in its folder, where its version is
    pinned) and `code`, a file of the Debussy that runs, is not the one it installs: the schema of an instance's ledger moves with the
    version it pins, never with a branch's code. Without an instance, or one that installs none, any Debussy migrates its ledger."""
    own = s.instance.folder / ".venv" if s.instance else None
    if own is None or not own.is_dir() or _installs(own, code.resolve()):
        return
    raise refused(
        "LEDGER_NOT_ITS_DEBUSSY",
        f"{s.ledger} is behind this code, which is not the Debussy the instance installs ({own}): only that one migrates its "
        "ledger, when the instance updates. Run this code on a ledger of its own (DEBUSSY_RUNTIME=$(mktemp -d))",
    )
