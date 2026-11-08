"""identities — the Guildery's sessions as durable identities (docs/operating/session-module.md, slice 1).

An identity is what the Guildery calls by its name and that has a continuity: `card-<id>`, later `tm-self-3`, `governor@gov-ops`.
Each of its turns is one run (`claude -p`, new or resumed), decided here: a caller never says --resume, --session-id,
runtime/tell/, a lock or a runner. Its verbs:

  send(name, text, ...)   the one gesture that makes it work: start it (a first send carries its charter), write to it while
                          a run goes (the message waits for the run's end), resume it, or hold the message when a guard refuses
                          the turn (`tend` tries again); a `key` makes a send idempotent
  read(name, ...)         its view: state, activity, runs, cost, what waits, its last run (by name, or a run id or prefix)
  close(name, reason)     durable: no resume nor wake any more (memory/log/identities/closed/<name>.json); the run going is
                          stopped and what waited given back (archived too); `drain=True`: what was accepted is delivered first
  tend(name="")           the idempotent pass: finish the drains, deliver what waits, stop a stray run of a closed identity

The state lives in memory/log/identities/<name>.json (open or closing) and closed/<name>.json; the activity is derived from the
runs (runtime/sessions/, through Sessions) and the queues. A name without a file but with runs (a card of before the module) is
adopted: read as open from its runs, written at its first write. `list` and `interrupt` come with slice 2 (§ 4.3, § 4.4).

A strangler over Sessions (§ 6): the runs are still Sessions' (`open`, `tell`, `stop`, `output`, `list`, `wait`,
`control.deliver`), which in turn refuses to wake a closed identity on its old paths (§ 10).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping, Optional

from guildery.domain import session_life
from guildery.domain.session_life import Charter, Closure, Identity, RunFacts
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service.sessions import Session, SessionError, Sessions
from guildery.service.switches import supervisor_caller

__all__ = ["Identities", "Charter", "Closure", "Message", "Sent", "Closed", "View", "Change"]


@dataclass(frozen=True)
class Message:
    sender: str
    at: str
    text: str
    awaited: bool


@dataclass(frozen=True)
class Sent:
    outcome: str        # started | resumed | relieved | queued | held
    name: str
    run: str = ""
    generation: int = 0
    duplicate: bool = False
    cause: str = ""
    reason: str = ""


@dataclass(frozen=True)
class Closed:
    name: str
    state: str          # closing | closed
    closure: Closure
    unsent: tuple[Message, ...] = ()
    stopped: str = ""
    already: bool = False


@dataclass(frozen=True)
class View:
    name: str
    role: str
    thread: str
    state: str          # open | closing | closed
    activity: str       # none | running | idle | held | interrupted
    charter: Charter
    closure: Optional[Closure]
    generation: int
    session: str
    last: Optional[Session]
    runs: int
    cost_usd: float
    pending: int
    result: str
    adopted: bool = False
    steps: tuple = ()


@dataclass(frozen=True)
class Change:
    name: str
    what: str           # started | delivered | relieved | held | closed | stopped
    run: str = ""
    cause: str = ""
    reason: str = ""    # held: the guard's sentence (an addition to § 4: the tick says it in the card's journal)


class Identities:
    """The identities of one home, over its `sessions`. `clock` returns an aware datetime; `rules`: the lifetime rules by role
    (slice 1: session_life.DEFAULTS); `environ`: the caller's environment (who speaks: a supervisor never as the Director, a
    run of the identity closing itself)."""

    def __init__(self, sessions: Sessions, store: StateStore, settings: Settings, *, home: Path | str,
                 clock: Callable[[], datetime], rules: Optional[dict] = None, environ: Optional[Mapping[str, str]] = None) -> None:
        self._s, self._store, self._settings = sessions, store, settings
        self._home = Path(home)
        self._clock = clock
        self._rules = session_life.DEFAULTS if rules is None else rules
        self._environ = environ if environ is not None else {}
        runtime = Path(settings.get("RUNTIME") or self._home / "runtime")
        self._tell = runtime / "tell"
        self._locks = runtime / Path(session_life.LOCKS).name      # runtime/identities: the locks and the inboxes
        self._open_dir = self._home / session_life.IDENTITIES
        self._closed_dir = self._home / session_life.CLOSED

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Optional[Mapping[str, str]] = None,
                 warn: Callable[[str], None] = lambda text: None, *, supervised: bool = True) -> "Identities":
        """The module on the real adapters: Sessions.for_tree of the tree, its home's state."""
        env = dict(os.environ if environ is None else environ)
        sessions = Sessions.for_tree(code_root, env, warn, supervised=supervised)
        settings = Settings.load(Path(code_root), env)
        home = Path(settings.get("GUILDERY_HOME") or code_root)
        return cls(sessions, StateStore(home), settings, home=home, clock=lambda: datetime.now(PARIS), environ=env)

    # ------------------------------------------------------------------ send

    def send(self, name: str, text: str, *, sender: str = "engine", charter: Optional[Charter] = None,
             awaited: bool = False, fresh: bool = False, key: str = "") -> Sent:
        """A message to the identity `name`, delivered in a turn: started (no run yet; a first send carries the `charter`),
        queued (a run goes: delivered at its end), resumed (idle), or held (a guard refuses the turn: it waits, `tend` tries
        again). `awaited`: someone waits on the answer, the turn lifts the pace and the queue (never PAUSE, the hard stop, an
        unknown quota, NO_BUILD/NO_IMPROVE). `key`: already seen, no message is added (`duplicate`), the delivery is tried.
        SessionError: 1 unknown (no file, no run, no charter); 2 invalid (name, sender, empty text, a frozen field of the charter
        given otherwise, a sender the charter does not list); 3 CLOSED (closing or closed: nothing written), 3 supervisor."""
        role, thread = self._parse(name)
        if sender not in session_life.SENDERS:
            raise SessionError(f"sender: one of {'|'.join(session_life.SENDERS)}", 2)
        if not text.strip():
            raise SessionError("empty message", 2)
        if sender == "director":
            who = supervisor_caller(self._home, self._environ, self._settings)
            if who:
                raise SessionError(f"refusing to send as the Director: {who} is a supervisor, its word is never the Director's", 3, "supervisor")
        if charter is not None and charter.where != "local":
            raise SessionError("an identity in the cloud comes with slice 8 (docs/operating/session-module.md § 16)", 2)
        with self._store.lock(self._locks / f"{name}.lock"):
            ident, runs, unreadable = self._load(name)
            if unreadable:
                raise SessionError(session_life.wake_refusal(None, "tell", unreadable=True) or "", 3, "CLOSED")
            if ident is None and not runs:
                if charter is None:
                    raise SessionError(f"unknown identity: {name} (no file, no run, no charter)", 1)
                ident = Identity(name=name, role=role, thread=thread, state="open", created_at=self._now(),
                                 created_by=self._caller(), charter=charter)
            elif ident is None:
                ident = self._adopted(name, role, thread, runs, charter)
            why = session_life.wake_refusal(ident, "tell")
            if why:
                raise SessionError(why, 3, "CLOSED")
            if charter is not None:
                faults = session_life.charter_faults(ident.charter, charter)
                if faults:
                    raise SessionError(f"charte de {name} : {', '.join(faults)} diffère (champ figé)", 2)
                ident = replace(ident, charter=session_life.merged(ident.charter, charter))
            if sender not in ident.charter.senders:
                raise SessionError(f"{sender} may not write to {name} (its charter: {'|'.join(ident.charter.senders)})", 2)
            last = session_life.last_run(runs)
            duplicate = bool(key) and key in ident.keys and bool(runs or self._inbox(name))
            first = not self._file(name).exists()
            ident = session_life.with_key(ident, key)
            self._save(ident, first)
            if duplicate:
                return self._deliver(ident, runs, fresh, duplicate=True)
            if last is not None and self._rule(name).continuity == "resume" and not fresh:
                return self._queue(ident, last, text, sender, awaited)
            self._write_inbox(name, sender, text, awaited)
            return self._deliver(ident, runs, fresh)

    def _queue(self, ident: Identity, last: RunFacts, text: str, sender: str, awaited: bool) -> Sent:
        """A message to an identity that has runs: into its Claude session's queue (Sessions.tell), resumed when no run goes."""
        try:
            told = self._s.tell(last.id, text, sender=sender, awaited=awaited, hold=True)
        except SessionError as e:
            if e.code in (1, 2) or not e.cause:
                raise
            return Sent("held", ident.name, cause=e.cause, reason=e.reason)
        if told.outcome == "held":
            return Sent("held", ident.name, cause=told.cause, reason=told.reason)
        return Sent(told.outcome, ident.name, run=told.run, generation=len(ident.lineage))

    # ------------------------------------------------------------------ read

    def read(self, name: str, *, steps: int = 0, wait_s: Optional[float] = None) -> View:
        """The identity `name` (or the one a run id or unique prefix names) as it stands; nothing is written (`wait_s`: until its
        run is over, at most that long, which settles the run, as Sessions.wait does). SessionError 1 unknown."""
        name = self._named(name)
        ident, runs, unreadable = self._load(name)
        if unreadable:
            raise SessionError(f"identity {name}: unreadable state (memory/log/identities/{name}.json)", 1)
        if ident is None and not runs:
            raise SessionError(f"unknown identity: {name}", 1)
        last = session_life.last_run(runs)
        if wait_s is not None and last is not None and last.status == "running":
            self._s.wait(last.id, timeout_s=wait_s)
            ident, runs, _ = self._load(name)
        return self._view(name, ident, runs, steps)

    def _view(self, name: str, ident: Optional[Identity], runs: list[RunFacts], steps: int = 0) -> View:
        role, thread = self._parse(name)
        records = {s.id: s for s in self._records(name)}
        last = session_life.last_run(runs)
        pending = len(self._pending(name, runs))
        if last is None:
            activity = "held" if pending else "none"
        elif last.status == "running":
            activity = "running"
        else:
            activity = "held" if pending else "idle"
        adopted = ident is None or ident.adopted
        ident = ident or self._adopted(name, role, thread, runs, None)
        done = [records[r.id] for r in runs if r.status != "running"]
        found = ()
        if steps > 0 and last is not None:
            found = self._s.output(last.id, steps=steps, settle=False).steps
        lastrec = records.get(last.id) if last else None
        finished = max(done, key=lambda s: (s.started_at, s.id)) if done else None
        return View(name=name, role=role, thread=thread, state=ident.state, activity=activity, charter=ident.charter,
                    closure=ident.closed or ident.closing, generation=len({r.session for r in runs}),
                    session=(last.session if last else ""), last=lastrec, runs=len(runs),
                    cost_usd=round(sum(s.cost_usd or 0 for s in done), 6), pending=pending,
                    result=finished.result if finished else "", adopted=adopted, steps=tuple(found))

    # ------------------------------------------------------------------ close

    def close(self, name: str, reason: str, *, by: str, note: str = "", drain: bool = False) -> Closed:
        """Declare the identity finished, for `reason` (one of session_life.REASONS), by `by`. Closed at once: its run going
        stopped (its supervisor reaps what it left running), what waited moved to closed/<name>.unsent/ and given back in
        `unsent`, the file moved to closed/, one `session.closed` event. `drain=True` with a run going or messages accepted: it is
        `closing` (no new message; what was accepted is delivered; `tend` closes it). Closed from a run of its own: a drain.
        Already closed: `already`, the first closure. SessionError 1 unknown, 2 an unknown reason."""
        if reason not in session_life.REASONS:
            raise SessionError(f"reason: one of {'|'.join(session_life.REASONS)}", 2)
        self._parse(name)
        with self._store.lock(self._locks / f"{name}.lock"):
            ident, runs, unreadable = self._load(name)
            if unreadable:
                raise SessionError(f"identity {name}: unreadable state, closed by hand (memory/log/identities/{name}.json)", 1)
            if ident is None and not runs:
                raise SessionError(f"unknown identity: {name}", 1)
            if ident is not None and ident.state == "closed":
                return Closed(name, "closed", ident.closed, already=True)
            role, thread = self._parse(name)
            ident = ident or self._adopted(name, role, thread, runs, None)
            mine = self._environ.get("GUILDERY_SESSION_ID", "")
            drain = drain or (bool(mine) and any(r.id == mine for r in runs))
            closure = Closure(self._now(), by, reason, note)
            last = session_life.last_run(runs)
            going = last is not None and last.status == "running"
            if drain and (going or self._pending(name, runs)):
                if ident.state != "closing":
                    ident = replace(ident, state="closing", closing=closure)
                    self._save(ident, not self._file(name).exists())
                    self._store.log("session.closing", name=name, reason=reason, by=by, note=note)
                return Closed(name, "closing", ident.closing)
            return self._finalize(ident, runs, closure)

    def _finalize(self, ident: Identity, runs: list[RunFacts], closure: Closure) -> Closed:
        last = session_life.last_run(runs)
        stopped = ""
        if last is not None and last.status == "running":
            self._s.stop(last.id)
            stopped = last.id
        unsent = self._give_back(ident.name, runs)
        done = replace(ident, state="closed", closed=closure, closing=ident.closing)
        self._store.write(self._closed_dir / f"{ident.name}.json", session_life.doc_of(done))
        self._file(ident.name).unlink(missing_ok=True)
        cost = round(sum(r.cost_usd for r in runs if r.status != "running"), 6)
        self._store.log("session.closed", name=ident.name, reason=closure.reason, by=closure.by, note=closure.note, runs=len(runs),
                        cost_usd=cost, unsent=len(unsent), stopped=stopped)
        return Closed(ident.name, "closed", closure, unsent=tuple(unsent), stopped=stopped)

    def _give_back(self, name: str, runs: list[RunFacts]) -> list[Message]:
        """The messages that waited (the inbox, the queue of each of its Claude sessions), moved to closed/<name>.unsent/, oldest
        first."""
        files = sorted(self._pending(name, runs), key=lambda f: (f.name, str(f)))
        out, into = [], self._closed_dir / f"{name}.unsent"
        for f in files:
            meta, body = self._store.frontmatter(f.read_text(errors="replace"))
            out.append(Message(str(meta.get("from") or "director"), str(meta.get("at") or ""), body.rstrip("\n"),
                               str(meta.get("awaited", "")).strip().lower() != "false"))
            target, n = into / f.name, 1
            while target.exists():
                target, n = into / f"{f.stem}-{n}{f.suffix}", n + 1
            self._store.write(target, f.read_bytes())
            f.unlink()
        return out

    # ------------------------------------------------------------------ tend

    def tend(self, name: str = "") -> list[Change]:
        """The idempotent pass, on `name` or on every open or closing identity: a closing one with no run left delivers what was
        accepted, then is closed; an open idle one delivers what waits (or holds it again); a run going for a closed identity is
        stopped. Nothing due: nothing happens."""
        names = [self._named(name)] if name else sorted(p.stem for p in self._open_dir.glob("*.json"))
        out: list[Change] = []
        for n in names:
            try:
                self._parse(n)
            except SessionError:
                continue
            with self._store.lock(self._locks / f"{n}.lock"):
                out += self._tend_one(n)
        strays = {} if name else self._strays()
        for n, run in strays.items():
            with self._store.lock(self._locks / f"{n}.lock"):
                self._s.stop(run)
            out.append(Change(n, "stopped", run=run))
        return out

    def _tend_one(self, name: str) -> list[Change]:
        ident, runs, unreadable = self._load(name)
        if ident is None and not runs:
            return []
        move = session_life.next_move(ident, runs, len(self._pending(name, runs)), self._rule(name), self._now(), unreadable=unreadable)
        if move.kind == "stop-stray":
            last = session_life.last_run(runs)
            self._s.stop(last.id)
            return [Change(name, "stopped", run=last.id)]
        if move.kind == "finalize":
            done = self._finalize(ident, runs, ident.closing)
            return [Change(name, "closed", cause=done.closure.reason)]
        if move.kind not in ("start", "resume"):
            return []
        role, thread = self._parse(name)
        sent = self._deliver(ident or self._adopted(name, role, thread, runs, None), runs, False)
        what = {"started": "started", "resumed": "delivered", "held": "held"}.get(sent.outcome)
        return [Change(name, what, run=sent.run, cause=sent.cause, reason=sent.reason)] if what else []

    def _strays(self) -> dict[str, str]:
        """The runs going for a closed identity (a race with an old path): identity name -> run."""
        out = {}
        for s in self._s.list(status="running", settle=False):
            n = str(s.raw.get("identity") or "") or session_life.name_of(s.role, s.thread)
            if n and (self._closed_dir / f"{n}.json").exists():
                out[n] = s.id
        return out

    # ------------------------------------------------------------- delivery

    def _deliver(self, ident: Identity, runs: list[RunFacts], fresh: bool, *, duplicate: bool = False) -> Sent:
        """The turn `next_move` says: a start carrying the inbox, a resume carrying the queue, or nothing (a run goes: the
        message waits for its end). A guard's refusal (a SessionError with a cause) is a `held`; anything else raises."""
        name = ident.name
        inbox = self._inbox(name)
        last = session_life.last_run(runs)
        move = session_life.next_move(ident, runs, len(self._pending(name, runs)), self._rule(name), self._now(), fresh=fresh)
        if move.kind == "start":
            return self._start(ident, inbox, duplicate)
        if move.kind == "resume":
            if inbox:   # accepted before a run existed: they join its Claude session's queue
                for f in inbox:
                    self._store.write(self._tell / move.session / f.name, f.read_bytes())
                    f.unlink()
            try:
                told = self._s.control.deliver(last.id)
            except SessionError as e:
                if not e.cause:
                    raise
                return Sent("held", name, duplicate=duplicate, cause=e.cause, reason=e.reason)
            return Sent(told.outcome, name, run=told.run, generation=len(ident.lineage), duplicate=duplicate)
        return Sent("queued", name, run=last.id if last and last.status == "running" else "", generation=len(ident.lineage),
                    duplicate=duplicate)

    def _start(self, ident: Identity, inbox: list[Path], duplicate: bool) -> Sent:
        """A new run carrying the inbox: its first message as is, each next one under `## <at> · <sender>`."""
        read = [self._store.frontmatter(f.read_text(errors="replace")) for f in inbox]
        parts = []
        for i, (meta, body) in enumerate(read):
            text = body.rstrip("\n")
            parts.append(text if i == 0 else f"\n\n## {meta.get('at', '')} · {meta.get('from', 'engine')}\n{text}")
        awaited = any(str(meta.get("awaited", "")).strip().lower() != "false" for meta, _ in read)
        c = ident.charter
        try:
            s = self._s.open(ident.role, "".join(parts), cwd=c.cwd, model=c.model, effort=c.effort, budget_usd=c.run_budget_usd,
                             alert_usd=c.alert_usd, tools=c.tools, thread=ident.thread, items=c.items, release=c.release, dept=c.dept,
                             context=c.context, board=c.board, permissions=c.permissions, force=awaited, identity=ident.name)
        except SessionError as e:
            if not e.cause:
                raise
            return Sent("held", ident.name, duplicate=duplicate, cause=e.cause, reason=e.reason)
        for f in inbox:
            self._store.write(f.parent / "sent" / f.name, f.read_bytes())
            f.unlink()
        n = len(ident.lineage) + 1
        gen = session_life.Generation(n, s.session, s.id, self._now(), "start" if n == 1 else "fresh")
        self._save(replace(ident, lineage=ident.lineage + (gen,)), False)
        return Sent("started", ident.name, run=s.id, generation=n, duplicate=duplicate)

    # ------------------------------------------------------------- internal

    def _now(self) -> str:
        return self._clock().isoformat(timespec="seconds")

    def _parse(self, name: str) -> tuple[str, str]:
        try:
            n = session_life.parse(name)
        except ValueError as e:
            raise SessionError(str(e), 2) from None
        return n.role, n.thread

    def _caller(self) -> str:
        return self._environ.get("GUILDERY_SESSION_ID", "") or "engine"

    def _rule(self, name: str) -> session_life.Rule:
        return session_life.rule_for(self._rules, name)

    def _file(self, name: str) -> Path:
        return self._open_dir / f"{name}.json"

    def _named(self, name: str) -> str:
        """`name` itself when it names an identity (a file or runs), else the identity of the run whose id it is or starts."""
        try:
            session_life.parse(name)
            if self._file(name).exists() or (self._closed_dir / f"{name}.json").exists() or self._records(name):
                return name
        except ValueError:
            pass
        found = [s for s in self._s.list(settle=False) if name and s.id.startswith(name)]
        exact = [s for s in found if s.id == name]
        if len(exact or found) != 1:
            self._parse(name)
            return name
        s = (exact or found)[0]
        return str(s.raw.get("identity") or "") or session_life.name_of(s.role, s.thread) or name

    def _load(self, name: str) -> tuple[Optional[Identity], list[RunFacts], bool]:
        """(the identity file read or None, its runs, whether a file is there but unreadable). closed/ wins over the top folder."""
        runs = [_facts(s) for s in self._records(name)]
        for f in (self._closed_dir / f"{name}.json", self._file(name)):
            if f.exists():
                found = session_life.identity_of(self._store.read(f))
                return found, runs, found is None
        return None, runs, False

    def _records(self, name: str) -> list[Session]:
        """Its runs: those whose record names it (`identity`), or, for a record of before the module, of its role and thread."""
        out = []
        for s in self._s.list(settle=False):
            mine = s.raw.get("identity")
            if mine == name or (not mine and session_life.name_of(s.role, s.thread) == name):
                out.append(s)
        return out

    def _adopted(self, name: str, role: str, thread: str, runs: list[RunFacts], charter: Optional[Charter]) -> Identity:
        """An identity read from its runs (no file yet): open, its charter the one given or its last run's scope and cwd."""
        if charter is None:
            recs = self._records(name)
            last = max(recs, key=lambda s: (s.started_at, s.id)) if recs else None
            scope = last.scope if last else {}
            charter = Charter(cwd=last.cwd if last else "", items=tuple(scope.get("items") or ()), release=str(scope.get("release") or ""),
                              dept=str(scope.get("dept") or ""))
        sessions, gens = [], []
        for r in sorted(runs, key=lambda r: (r.started_at, r.id)):
            if r.session not in sessions:
                sessions.append(r.session)
                gens.append(session_life.Generation(len(gens) + 1, r.session, r.id, r.started_at, "adopted"))
        first = min((r.started_at for r in runs), default=self._now())
        return Identity(name=name, role=role, thread=thread, state="open", created_at=first, created_by="adopted", charter=charter,
                        lineage=tuple(gens), adopted=True)

    def _save(self, ident: Identity, first: bool) -> None:
        self._store.write(self._file(ident.name), session_life.doc_of(ident))
        if first and ident.adopted:
            self._store.log("session.adopted", name=ident.name, runs=len(ident.lineage))

    def _inbox(self, name: str) -> list[Path]:
        return sorted((self._locks / f"{name}.inbox").glob("*.md"))

    def _pending(self, name: str, runs: list[RunFacts]) -> list[Path]:
        """The messages accepted and not delivered: the inbox, and the queue of each of its Claude sessions."""
        out = self._inbox(name)
        for session in sorted({r.session for r in runs if r.session}):
            out += sorted((self._tell / session).glob("*.md"))
        return out

    def _write_inbox(self, name: str, sender: str, text: str, awaited: bool) -> None:
        now = self._clock()
        folder = self._locks / f"{name}.inbox"
        stamp = int(now.strftime("%Y%m%d%H%M%S")) * 10**9 + now.microsecond * 1000
        while (folder / f"{_stamp(stamp)}.md").exists():
            stamp += 1
        quiet = "" if awaited else "awaited: false\n"
        self._store.write(folder / f"{_stamp(stamp)}.md", f"---\nfrom: {sender}\nat: {self._now()}\nto: {name}\n{quiet}---\n{text}\n")


def _stamp(n: int) -> str:
    text = str(n)
    return f"{text[:8]}T{text[8:]}"


def _facts(s: Session) -> RunFacts:
    ctx = s.raw.get("context_tokens")
    return RunFacts(id=s.id, status=s.status, session=s.session, started_at=s.started_at, ended_at=s.ended_at,
                    cost_usd=float(s.cost_usd or 0), context_tokens=ctx if isinstance(ctx, int) else 0)
