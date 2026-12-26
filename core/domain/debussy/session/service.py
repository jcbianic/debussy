"""service: `Sessions`, the deep module of the Session brick. Its verbs for callers, one pass for the engine; everything else (the
ledger, the barriers, the runner, the batching of messages, the roll-up, the links of a tree) sits behind them.

  tell(req, caller)          one act: start, resume, queue or hold, as the session's state asks; to a name, or to the session an
                             owner holds in a role (started by the tell if none, its start options and instructions used then only)
  get(key, steps=, wait_s=)  a session: its runs, its messages, its latest steps; cheap, read again and again by the console
  skill_calls(role)          the skills the runs of all sessions (or of a role) called: each ended run's stream read once and kept (V17),
                             a live run's at each call
  trace(key)                 what its runs did, read from their streams and its folder: dearer, asked for when it is shown
  list(status=, owner=, …)   a page of sessions for the console: with their count, the capacity and the summary
  find(owner=, role=, …)     the sessions a brick above asks for, and nothing else
  held(owner, role)          the session an owner holds in a role, or None: what a tell addressed by owner and role speaks to
  recast(role, to)           every session of a role takes another, in the transaction the caller holds open (never its own): how many
  capacity()                 the runs going, the cap, what waits, the pause
  ceilings()                 the cap on the runs and where it comes from (the ledger's, else `DEBUSSY_CAP`, else 4), the budget (ADR 0049)
  set_ceilings(req, caller)  the Director's: set the cap or hand it back to the environment's, set the budget or lift it; the next decision reads it
  stop(key, caller, reason)  interrupt the live run, the reason kept on it; the session stays, wakeable
  archive(key, caller, why)  out of the default lists, its name free; still wakeable by its uuid
  annotate(key, title, caller)  change its title, only that; never wakes it, works on an archived one
  leave(key, text, caller)   asked for its last run: the pass launches `text` alone, what is told meanwhile waits for its relief
  hand_over(key, req, why)   archived, and what waits for it told after the text of the tell `req` makes: a relief, a brick above's act
  trail(key, limit=)         the acts on a session, newest first: who declared each, which verb, how it went (a refusal too); cheap
  tree(key)                  the family of a session: its root, every sub-session below, who said what to whom, its links
  names(ids)                 the names of these sessions, for a brick above that shows them as parties
  ended(after)               the runs that ended (done, failed, lost) after a cursor a brick above keeps, and the next cursor: what it
                             learns in its own pass of what ended here (ADR 0016, D2); no cursor yet: none, and the cursor of now
  rate_limits()              what the last run that read them saw of the account's rate limits (Claude Code's `rate_limit_event`)
  sweep(rank=)               the pass: settle runs whose process ended (a sub-session's end told to its owner), deliver what waits,
                             in the order `rank` gives (a brick above's word on what a session works for), else the oldest first;
                             a session past the threshold its owner's word gives (`terms`, at the wiring: `LaunchTerms`) gives way to a new one, as a tell's does;
                             a run missing a tool its owner expects is failed and killed (`LaunchTerms.expects`)

`tell` outcomes: `started` (a new session), `resumed` (a new run of a session with none going), `queued` (a run is going: the
message is read by the next run, in order), `held` (a soft barrier holds it: kept, the pass delivers it). A hard barrier refuses (a
`refused` DomainError) and writes nothing but a line of the trail. Every act writes exactly one line (`_act`), the pass's
delivery of a run included, with the engine as its actor. The rules are `model` and `barriers`, pure; this module reads what
they need and writes what they decide, in ONE transaction (BEGIN IMMEDIATE), so two processes (the gateway, a CLI inside a session)
never decide on the same state. A run's process is launched after the commit, and its failure is written in a second one.
Reads (`get`, `trace`, `list`, `tree`, `names`) never write, except `get(wait_s=…)`, which settles the session's runs while it waits.

The lock serialises this process's use of its one connection, and only that: a run's process is launched after the commit that
decided it and killed after the commit that stopped it, and what is read from the runner (a run's stream, its process), or from
the runtime (PAUSE) is read, all with the lock released, so a slow process or read never holds back the
gateway's other routes or its pass. A brick above calls these verbs with the lock released for the same reason: it is re-entrant,
and a verb called under it could not release it before its launch or its kill."""

from __future__ import annotations

import builtins
import contextlib
import hashlib
import json
import os
import secrets
import threading
import time
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path
from typing import Any, NamedTuple

from debussy.kernel.caller import DIRECTOR, Bearer, Called, Caller, Owner, engine, is_director, pair, shown
from debussy.kernel.caller import key as party_key
from debussy.kernel.clock import new_id, now, shifted
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.instance import debussy_build
from debussy.kernel.media import Media
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import checked_text, checked_title
from debussy.runners import HUB, Runners
from debussy.session import barriers, tree
from debussy.session import model as d
from debussy.session import trace as tr
from debussy.session.model import (
    PERIODS,
    CapSource,
    Event,
    Message,
    Period,
    Run,
    SessionEntry,
    SessionState,
    checked_budget,
    checked_cap,
    may_set_ceilings,
)
from debussy.session.places import LOCAL, PlaceKey, is_key, keyed, located
from debussy.session.runner import AgentRunner, Launch, LaunchError, Ref, Traits
from debussy.session.store import SORTS, SessionStore
from debussy.session.views import (
    Archived,
    Capacity,
    Ceilings,
    CostByModel,
    Detail,
    Ended,
    FamilyCostView,
    HarnessView,
    InForceView,
    Kit,
    LaunchTerms,
    Listing,
    MessageView,
    RateLimits,
    RateWindowView,
    RunCalls,
    RunEnded,
    RunModelView,
    RunView,
    SentView,
    ServerCalls,
    ServerDay,
    ServerSeen,
    ServerTool,
    ServerUsage,
    SessionView,
    SetCeilings,
    SkillCalls,
    Start,
    StepView,
    Stopped,
    Summary,
    Swept,
    Tell,
    Told,
    Trace,
    TrailLine,
    Tree,
    Verbatim,
)

CATCH_UP = 5  # runs whose stream one pass reads, of those whose skills nothing kept
CATCH_UP_AFTER_S = 60  # an ended run is left this long: a run stopped may still be writing


@dataclass(frozen=True)
class _Launching:
    """A run written in the ledger, its process not started yet."""

    run: Run
    launch: Launch
    resume: bool
    resume_as: str = ""  # the id the harness resumes the session by: the session's own, or the one its harness gave it


class _Refusal(Exception):
    """Raised inside `Sessions._acting` by an act that is refused: its line of the trail is kept, and `error` raised after the commit."""

    def __init__(self, error: DomainError, line: Event):
        super().__init__(error)
        self.error, self.line = error, line


type Rank = Callable[[str, str], tuple[int, ...]]
"""What a brick above says of a waiting session, from its owner (`<kind>:<ref>`) and its role: where it stands in the line, the lowest first."""

type TermsFor = Callable[[str, str], LaunchTerms | None]
"""What a brick above says of the sessions an owner holds in a role, given once at the wiring and read before every act that may launch a
run, the lock released: when they give way to a new one, the tools they must have (None: nothing to say)."""


@cache
def _launcher(build: Callable[[], tuple[str, str]]) -> str:
    """The Debussy launching a run, `version` or `version@commit`: what the run keeps of it. Read once from `build` (`debussy_build`): this
    process runs the code that was installed when it started, whatever an update has installed since."""
    version, commit = build()
    return f"{version}@{commit}" if commit else version


type LabelsFor = Callable[[Sequence[str]], Mapping[str, Called]]
"""What a brick above says of how to read the sessions of each owner (`<kind>:<ref>`), given once at the wiring and read with the lock
released: the owner's label, which shows a session instead of its name, who plays, for whom and for what (`kernel.caller.Called`); an owner
it says nothing of keeps its sessions' names. It must
never ask Session to show a party (`names`), or the calculation turns in a circle."""


class Sessions:
    def __init__(
        self,
        ledger: Ledger,
        runner: AgentRunner,
        *,
        media: Path,
        roots: Mapping[str, Path] | None = None,
        model: str = "sonnet",
        cap: int = 4,
        cap_from_env: bool = False,
        paused: Callable[[], bool] = lambda: False,
        pace: Callable[[str], str] = lambda runner: "",
        terms: TermsFor | None = None,
        labels: LabelsFor | None = None,
        directors: Callable[[], Mapping[str, str]] = dict,
        clock: Callable[[], str] = now,
        new_id: Callable[[], str] = new_id,
        runners: Runners | None = None,
    ):
        self._runners = runners
        self._store, self._runner, self._media = SessionStore(ledger), runner, Media(media)
        self._roots = {k: os.path.abspath(v) for k, v in (roots or {}).items()}
        self._terms = terms
        self._say = labels
        self._directors = directors
        self._model, self._cap, self._cap_from_env, self._paused, self._pace, self._clock, self._new_id = (
            model,
            cap,
            cap_from_env,
            paused,
            pace,
            clock,
            new_id,
        )
        self._seen_live: set[str] = set()  # the runs this process saw live and has not settled
        self._recheck: str | None = ""  # since when an ended run may be left to catch up; None: none
        self._lock = ledger.lock  # one connection per process, shared by its threads (the gateway's routes, its pass) and the other bricks
        self._history = threading.Lock()  # the streams of ended runs read for their skills, by one ask at a time (`skill_calls`)
        # the last answers of `servers_seen`, by what was asked, and the mark they were read at
        self._seen: tuple[tuple[int, str], dict[tuple[tuple[str, ...], int], _Seen]] = ((-1, ""), {})

    def tell(self, req: Tell, caller: Caller = DIRECTOR) -> Told:
        paused, pace, terms = self._paused(), self._pace(self._runner_of(req)), self._terms_of(req)
        with self._acting():
            told, launching = self._tell(req, caller, paused, pace, terms)
        if launching is not None and not self._launch(launching):
            return Told(outcome="held", session=told.session, name=told.name, why="le lancement a échoué : repris par la passe")
        return told

    def stop(self, key: str, caller: Caller = DIRECTOR, reason: str = "") -> Stopped:
        """Interrupt the live run, if any, and keep `reason` on it: the session stays, and `tell` wakes it."""
        with self._acting():
            s = self._need(key)
            live = [r for r in self._store.runs(s.id) if r.live]
            at = self._clock()
            for r in live:
                self._store.save_run(replace(r, status="stopped", ended_at=at, stop_reason=reason))
            self._refresh(s.id)
            self._act("stop", caller, s.id, live[0].id if live else "", detail=reason, at=at)
        for r in live:  # written first: a pass in another process now reads the run as ended, not as lost
            self._runner.kill(self._ref(r, s))
        return Stopped(session=s.id, name=s.name, killed=live[0].id if live else "")

    def archive(self, key: str, caller: Caller = DIRECTOR, reason: str = "") -> Archived:
        """Out of the default lists, its name free for a new session. Idempotent: the first archiving stays. Nothing is stopped."""
        with self._acting():
            s, at = self._need(key), self._clock()
            a = d.archive(s, at, reason)
            if a is not s:
                if s.last_ask:  # a request not read yet goes with the leaving: it is read by no run
                    self._store.deliver([s.last_ask], "", at)
                self._store.save_session(a)
                self._act("archive", caller, s.id, detail=reason, at=at)
            return Archived(session=a.id, name=a.name, archived_at=a.archived_at or at)

    def retire(self, owners: Sequence[str], caller: Caller = DIRECTOR, reason: str = "") -> int:
        """Every session not archived of these owners (`<kind>:<ref>`) stopped if it runs, then archived, for a brick above whose owner
        goes (it is deleted, with what it held): how many. Every run is stopped before any session is archived, so that a run that cannot
        be stopped refuses and leaves them all archivable by a second ask."""
        found = self.find(owners=owners, archived=False) if owners else []  # none named is none, not all
        for s in found:
            if s.live:
                self.stop(s.id, caller, reason)
        for s in found:
            self.archive(s.id, caller, reason)
        return len(found)

    def leave(self, key: str, text: str, caller: Caller = DIRECTOR) -> Told:
        """The session `key` asked for its last run before its relief (ADR 0042, D5 ter): `text` is written and the pass launches it,
        alone; anything else told to it waits for `hand_over`. Asked once: again changes nothing. Refused under the pause, or while a run
        of it goes on, so that no other run can start afterwards."""
        paused = self._paused()
        with self._acting():
            s, at = self._need(key), self._clock()
            told = Told(outcome="held", session=s.id, name=s.name, why="la session part : elle attend son dernier run")
            if s.last_ask or s.archived:
                return told
            refusal = barriers.admit(self._facts(paused, "", runner=s.runner))
            if isinstance(refusal, barriers.Refused):
                raise _Refusal(refused(refusal.code, refusal.why), Event(at, caller, "leave", s.id, outcome="refused", detail=refusal.code))
            if any(r.live for r in self._store.runs(s.id)):
                why = f"{s.name} travaille : arrêtez d'abord son run"
                raise _Refusal(refused("WORKING", why), Event(at, caller, "leave", s.id, outcome="refused", detail="WORKING"))
            ask = self._store.add_message(Message(s.id, at, checked_text(text), by=caller))
            assert ask.id is not None
            self._store.save_session(replace(s, last_ask=ask.id))
            self._act("leave", caller, s.id, at=at)
        return told

    def hand_over(self, key: str, req: Tell, reason: str, caller: Caller = DIRECTOR) -> Told:
        """The session `key` archived with `reason`, and what waits for it told after `req`'s text in the tell `req` makes (to another
        session, which it may start), in one transaction: a relief, a brick above's act (ADR 0042, D5). Its files are read where `key`
        keeps them. Refused, and nothing written, when the tell is (the pause)."""
        paused, pace, terms = self._paused(), self._pace(self._runner_of(req)), self._terms_of(req)
        with self._acting():
            s, at = self._need(key), self._clock()
            pending = self._store.pending(s.id)
            self._store.save_session(d.archive(s, at, reason))
            self._act("archive", caller, s.id, detail=reason, at=at)
            passed = [m for m in pending if m.id != s.last_ask]  # its request is its own: the relief is not asked to leave
            text = d.SEPARATOR.join(x for x in (req.text.strip(), *(m.body for m in passed)) if x)
            waited = [
                self._media.path(s.id, f) for m in passed for f in m.names
            ]  # kept for the new message as `_succeed` keeps them: no bound
            self._store.deliver([m.id for m in pending if m.id is not None], "", at)
            told, launching = self._tell(req.model_copy(update={"text": text}), caller, paused, pace, terms, waited)
            if told.session != s.id:
                self._carry_title(s, self._need(told.session), at)
        if launching is not None and not self._launch(launching):
            return Told(outcome="held", session=told.session, name=told.name, why="le lancement a échoué : repris par la passe")
        return told

    def annotate(self, key: str, title: str, caller: Caller = DIRECTOR) -> SessionView:
        """The session's title changed (empty clears it), for the Director, its owner and the session itself; nothing else of it changes,
        no run or message is touched, nothing is woken, and an archived session can be retitled. The first verb to enforce rights."""
        with self._acting():
            s, at, title = self._need(key), self._clock(), title.strip()
            directors = d.directors_title(self._store.events(s.id))
            if not d.may_annotate(s, caller, directors):
                code, why = (
                    ("DIRECTOR_TITLE", f"{s.name} : le Directeur a donné ce titre, lui seul le change")
                    if directors and caller.kind == "session" and d.may_annotate(s, caller)
                    else ("NOT_YOURS", f"{s.name} : seuls le Directeur, son propriétaire et elle-même peuvent la retitrer")
                )
                raise _Refusal(refused(code, why), Event(at, caller, "annotate", s.id, outcome="refused", detail=code))
            self._store.save_session(replace(s, title=checked_title(title)))
            self._act("annotate", caller, s.id, detail=title, at=at)
        with self._lock:
            [x] = self._store.listed(id=s.id)
        return self._labelled([self._view(x)])[0]

    def sweep(self, rank: Rank | None = None) -> Swept:
        """The engine's pass, idempotent: settle the live runs, then wake what waits (held starts, queued messages), each in its own
        transaction, its run launched once that one is committed. `rank` (given by the brick above that knows what a session works
        for) orders those that wait: the lowest first, the oldest first among equals; none: the oldest first. The word of
        each one's owner (`terms`, given at the wiring) says when it gives way to a new one, its context read at the end of the run that
        just settled, and what its run must have (`LaunchTerms`)."""
        seen = set(self._seen_live)
        with self._lock:
            live = self._store.live_runs()
        running = {r.id for r in live}
        if gone := seen - running:  # ended elsewhere, stopped by this process or another: nothing kept what it called
            self._recheck = self._clock()
            self._seen_live -= gone
        self._seen_live |= running
        settled = 0
        for run in live:
            if self._settle(run):
                settled += 1
                self._seen_live.discard(run.id)
        self._catch_up_skills()
        self._stop_overdue(live)  # once settled: a last run that ended while the engine was off keeps what it wrote
        delivered, paused = 0, self._paused()
        with self._lock:
            cut = {s.id: s for s in self._store.cut()}  # those the quota cut, recorded before the status existed too
            if any(s.status != "held" for s in cut.values()):  # a write only for one not rolled up yet: no write lock taken at rest
                with self._store.transaction():
                    cut = {s.id: s for s in self._store.cut()}  # read again in the transaction that writes on it
                    for s in cut.values():
                        if s.status != "held":
                            self._refresh(s.id)
            waiting = self._store.waiting()
            waiting += [s for s in cut.values() if s.id not in {w.id for w in waiting}]
            runners = {s.runner for s in waiting}
            budgets = {r: self._budget(r) for r in runners}
        paces = {r: self._pace(r) for r in runners}
        if rank is not None and len(waiting) > 1:
            ranks = {s.id: rank(party_key(s.owner), s.role) for s in waiting}
            waiting.sort(key=lambda s: ranks[s.id])
        read: dict[str, barriers.Facts] = {}  # what the barriers read of a runner: once for all those it holds, again after one it lets go
        for s in waiting:
            with self._lock:  # the barriers read a session's runner alone: once closed, no word is worth reading after
                if s.runner not in read:
                    read[s.runner] = self._facts(paused, paces[s.runner], budgets[s.runner], s.runner)
                admission = barriers.admit(read[s.runner])
                s = self._keep_hold(s, admission)
                if not isinstance(admission, barriers.Go):
                    continue
            del read[s.runner]
            r = self._word(party_key(s.owner), s.role)
            if r is not None and r.refused and not r.paused and s.last_ask:  # past every barrier: its last run cannot start
                self._give_up(s)
            if r is not None and (r.paused or r.refused):
                continue  # its owner is put aside, or refused (a hook it names, ADR 0118): nothing launches, what waits waits for the resumption, which also re-arms a cut one (ADR 0059, D3, ADR 0094, D5)
            with self._acting():
                go = isinstance(barriers.admit(self._facts(paused, paces[s.runner], budgets[s.runner], s.runner)), barriers.Go)
                s = self._need(s.id)
                if go and s.id in cut and not s.last_ask:
                    go = self._rearm(s)
                if go and not s.last_ask and r is not None and d.renews(s.context, r.at) and self._store.pending(s.id):
                    if r.hold:  # it waits for its relief, a brick above's act (`hand_over`)
                        continue
                    s = self._succeed(s, r, engine("sweep"), self._clock())
                launching = self._prepare(s, engine("sweep"), r) if go else None
                if launching is not None:
                    self._act("deliver", engine("sweep"), s.id, launching.run.id)
            if launching is not None and self._launch(launching):
                delivered += 1
        return Swept(settled=settled, delivered=delivered)

    def _give_up(self, s: SessionEntry) -> None:
        """The pass's part: the request of a last run its owner refuses to launch is read by no run, so that the session leaves in
        silence and its relief takes place."""
        with self._acting():
            at = self._clock()
            if self._store.deliver([self._need(s.id).last_ask], "", at):
                self._act("leave", engine("sweep"), s.id, outcome="refused", detail="REFUSED", at=at)

    def _stop_overdue(self, live: Sequence[Run]) -> None:
        """The pass's part: a last run going for too long is stopped, so that the relief takes place without it. `live`: the runs that were
        going when the pass began, so that a pass at rest reads nothing for it."""
        for r in live:
            if not d.overdue(r, self._clock()):
                continue
            with self._lock:
                run = self._store.run(r.id)  # as it settled
                leaves = run is not None and run.live and self._need(run.session).last_ask
            if leaves:
                self.stop(r.session, engine("sweep"), "dernier run trop long : la relève n'attend plus")

    def _keep_hold(self, s: SessionEntry, admission: barriers.Admission) -> SessionEntry:
        """Inside the lock: what holds `s` says its row, written when it changes (a barrier that lets it go, or none of the soft ones: nothing
        holds it). A pass that finds the same admission writes nothing, and opens no transaction."""
        code, why = (admission.code, admission.why) if isinstance(admission, barriers.Held) else ("", "")
        if (s.hold_code, s.hold_why) != (code, why):
            with self._store.transaction():
                return self._store.hold(s, code, why, self._clock() if code else "")
        return s

    def _rearm(self, s: SessionEntry) -> bool:
        """Inside a transaction: the note of a resumption told to `s`, whose latest run the quota cut, so that it waits no more and
        the pass launches it (what waited for it is read with the note, in one run). False, nothing written, when it is no longer so."""
        runs = self._store.runs(s.id)
        at = self._clock()
        if not runs or any(r.live for r in runs) or not d.resumable(runs[-1], at):
            return False
        kind = d.cut(runs[-1])
        self._store.add_message(Message(s.id, at, d.CUT_NOTES[kind], by=engine("sweep")))
        self._act("tell", engine("sweep"), s.id, detail=f"reprise après {'le quota' if kind == 'quota' else 'la veille'}", at=at)
        return True

    def get(self, key: str, *, steps: int = 0, wait_s: float | None = None) -> Detail:
        """A session: its runs, its messages, and with `steps` the last steps of its latest run. With `wait_s`, first wait that long at
        most for its live runs to end (settling them as it goes)."""
        if wait_s:
            deadline = time.monotonic() + wait_s
            while True:
                with self._lock:
                    live = [r for r in self._store.runs(self._need(key).id) if r.live]
                if not [r for r in live if not self._settle(r)] or time.monotonic() >= deadline:
                    break
                time.sleep(0.1)
        with self._lock:
            [x] = self._store.listed(id=self._need(key).id)
            runs = self._store.runs(x.entry.id)
            served = self._store.served(r.id for r in runs)
            messages = self._store.messages(x.entry.id)
            ends = self._store.ends(messages)
            named = self._store.names(m.by.ref for m in messages if m.by.kind == "session")
            shown = d.in_force(runs, self._traits(x.entry.harness).holds_birth)
            given = shown[-1] if shown else d.NOT_KEPT
            persona, text = self._store.instructions(given.digest)
        names = self._read(named, (party_key(m.by) for m in messages))
        seen: list[StepView] = []
        if steps and runs:
            last = runs[-1]
            seen = [StepView.model_validate(x) for x in self._runner.observe(self._ref(last, x.entry), steps).steps]
        return Detail(
            session=self._labelled([self._view(x)])[0],
            runs=[
                RunView.model_validate(r).model_copy(
                    update={
                        "models": [RunModelView.model_validate(m) for m in d.run_costs(r, served.get(r.id, ()), x.entry.model)],
                        "applied": f.applied,
                        "cut": d.cut(r),
                    }
                )
                for r, f in zip(runs, shown, strict=True)
            ],
            messages=[MessageView.of(m, names, ends) for m in messages],
            steps=seen,
            instructions=InForceView(
                kept=given.digest is not None,
                agent=Kit.model_validate_json(x.entry.kit).agent if x.entry.kit else "",
                run=given.run,
                persona=persona,
                text=text,
                brief=MessageView.of(messages[0], names).preamble if messages else "",
            ),
        )

    def attachment(self, key: str, name: str) -> Path:
        """Where a file attached to a message of the session is kept; only a name one of its messages carries is served."""
        with self._lock:
            sid = self._need(key).id
            if not any(name in m.names for m in self._store.messages(sid)):
                raise not_found("FILE", f"pas de fichier {name!r} dans cette session")
        return self._media.path(sid, name)

    def bearer(self, token: str) -> Bearer | None:
        """Who a run's token proves, while its run lives: found by the token's hash, under the lock. None for a token unknown or of a run
        that is over: a token dies with its run. The gateway is the only one that checks a token."""
        with self._lock:
            run = self._store.live_run_of(hashlib.sha256(token.encode()).hexdigest()) if token else None
            if run is None and token and self._runners is not None:
                order = self._runners.taken_with(token)
                found = self._store.run(order.ref) if order is not None and order.kind.startswith("run.") else None
                run = found if found is not None and found.live else None
        return Bearer(run.session, run.id) if run else None

    def held(self, owner: str, role: str) -> SessionView | None:
        """The session `owner` holds in `role` (`session:<name>`, `<kind>:<ref>`…), or None: the one not archived first, the newest
        started, else the newest archived. The pick a `tell` addressed by owner and role makes, for a brick above that shows it."""
        with self._lock:
            found = self._store.held(self._owner(owner), role) if owner and role else None
            view = SessionView.of(self._store.listed(id=found.id)[0]) if found else None
        return self._labelled([view])[0] if view else None

    def recast(self, role: str, to: str) -> int:
        """Every session of `role`, archived ones too, takes the role `to`: how many. Written in the transaction the caller holds open
        (a brick above that renames what it plays), never in one of its own: it refuses outside one. It writes no line of the
        trail; the caller's own line is the audit. The role stays free text: Session names no agent."""
        with self._lock:
            if not self._store.in_transaction():
                raise RuntimeError("sessions are recast in their caller's transaction")
            return self._store.recast(role, to)

    def ended(self, after: int | None) -> Ended:
        """The runs that ended after `after` (a cursor this read gave), the oldest first: a run settled done, failed or lost, never one
        stopped on purpose. `after` None (a brick above that never read): none, and the cursor of now, to read from it on. A cheap read
        of the ledger, the pass's."""
        with self._lock:
            if after is None:
                return Ended(cursor=self._store.last_line())
            found = self._store.settled(after)
            cursor = found[-1][0] if found else after
            found = [x for x in found if not d.cut(x[1])]
            named = self._store.names(s.owner.ref for _, _, s in found if s.owner.kind == "session")
        names = self._read(named, (party_key(s.owner) for _, _, s in found))
        runs = [
            RunEnded(
                session=s.id,
                name=s.name,
                owner=party_key(s.owner),
                owner_name=shown(s.owner, names),
                role=s.role,
                n=r.n,
                status=r.status,
                result=d.result_end(r),
            )
            for _, r, s in found
        ]
        return Ended(cursor=cursor, runs=runs)

    def trail(self, key: str, limit: int = 50) -> builtins.list[TrailLine]:
        """The acts on a session, newest first, `limit` of them (0: all): who declared each, which verb, on which run, how it went,
        refusals included. A cheap read of the ledger. A refused tell to a session that does not exist yet is on no trail."""
        if limit < 0:
            raise invalid("PAGE", f"page invalide : limit compte des actes, pas {limit}")
        with self._lock:
            s = self._need(key)
            events = self._store.events(s.id, limit)
            named = self._store.names(e.actor.ref for e in events if e.actor.kind == "session")
        names = self._read(named, (party_key(e.actor) for e in events))
        return [TrailLine.of(e, names) for e in events]

    def trace(self, key: str, runs: Collection[str] | None = None) -> Trace:
        """What a session's runs did, read from their streams: each run's words and tools, and for the session where it works, the
        files changed, the skills, the tools, the connectors, the permission mode and how full the context is. Dearer than `get`
        (it reads every run's stream), it is read with the lock released. `runs`, run ids, narrows it to those runs: only their streams
        are read, and every count is of them alone (a session that lives hundreds of runs is not read whole); none read, an empty trace."""
        with self._lock:
            s = self._need(key)
            kept = [r for r in self._store.runs(s.id) if runs is None or r.id in runs]
        return tr.digest(s.id, [(r, self._runner.observe(self._ref(r, s)).trace) for r in kept], located(s.cwd, self._roots))

    def verbatim(self, key: str, run: int | None = None, step: int | None = None) -> Verbatim:
        """The whole of what a session's runs said and did: every text in full, and the messages each run read, read again from their
        streams at each call (nothing is kept: a stream weighs megabytes) with the lock released. `run` is the number of a run, `step`
        the index of a step among those of that run (the one `trace` places there): `step` asks for `run`. A run whose stream is not
        read says so (`read` False) rather than answering short."""
        if step is not None and run is None:
            raise invalid("INVALID", "un pas se demande avec son run : --run n")
        with self._lock:
            s = self._need(key)
            kept = [r for r in self._store.runs(s.id) if run is None or r.n == run]
            if not kept:
                raise not_found("NOT_FOUND", f"pas de run {run} dans la session {key!r}")
            messages = self._store.messages(s.id) if step is None else []
            ends = self._store.ends(messages)
            named = self._store.names(m.by.ref for m in messages if m.by.kind == "session")
        names = self._read(named, (party_key(m.by) for m in messages))
        told = {r.id: [MessageView.of(m, names, ends) for m in messages if m.run == r.id] for r in kept}
        return tr.verbatim(s.id, [(r, self._runner.verbatim(self._ref(r, s)), told[r.id]) for r in kept], step)

    def skill_calls(self, role: str = "") -> builtins.list[SkillCalls]:
        """The skills the runs of the sessions of `role` (all of them when empty) called, archived ones too, each with its calls and the
        start of the run of its last call. A run's stream is read once, after its end, and what it called kept (table `run_skills`);
        a live run is read at each call and never kept. Streams are read with the lock released: the first read of an instance reads
        its whole history, none is repeated after; who asks for all of them meanwhile waits for it, and finds it kept. A role's few are
        read at once, by the side of it: at worst twice, and kept once."""
        with contextlib.nullcontext() if role else self._history:
            with self._lock:
                ended, live = self._store.runs_to_read(role)
                refs = {r.id: self._ref(r, self._need(r.session)) for r in [*ended, *live]}
            read = {id: Counter(self._runner.skills(ref)) for id, ref in refs.items()}
            for i in range(0, len(ended), 100):
                with self._lock, self._store.transaction():
                    self._store.keep_run_skills((r.id, read[r.id]) for r in ended[i : i + 100])
        with self._lock:
            kept = self._store.kept_skills(role)
        return [SkillCalls(name=n, calls=c, last=at) for n, c, at in d.skills_added(kept, [(r.started_at, read[r.id]) for r in live])]

    def calls(self, day: str) -> builtins.list[RunCalls]:
        """What the runs that started on the UTC day `day` called: their skills and the MCP servers really called, each with its
        number, a run that called neither left out. The ledger alone: a run says it once ended."""
        with self._lock:
            rows = self._store.calls(day)
        return [RunCalls(session=s, at=at, skills=skills, servers=servers) for s, at, skills, servers in rows]

    def servers_seen(self, roles: Iterable[str], days: int = 30) -> dict[str, builtins.list[ServerSeen]]:
        """What the runs of each of `roles` that ended in the last `days` days said of each MCP server, by role, then by server and by
        whether the run was given it (see `ServerSeen`); a role that said nothing has none. A read of the ledger alone, one whatever the
        number of roles, and a live run says nothing. Every page asks it of every agent (the instance's attention), so an answer is kept
        until what it is made of moves (`SessionStore.servers_mark`, read at each ask) or a run it counts leaves the window."""
        asked = tuple(dict.fromkeys(roles))
        if not asked:
            return {}
        with self._lock:
            mark, since = self._store.servers_mark(), _before(self._clock(), days)  # before the rows: what moves meanwhile moves it on
            at, kept = self._seen
            if at != mark:
                kept = {}
                self._seen = mark, kept
            held = kept.get((asked, days))
            if held is None or not held.since <= since < held.until:
                rows = self._store.servers_seen(asked, since)
                said = [(r["role"], ServerSeen.model_validate(dict(r))) for r in rows]
                held = kept[asked, days] = _Seen(since, rows[0]["oldest"] if rows else "9", said)
        found: dict[str, builtins.list[ServerSeen]] = {r: [] for r in asked}
        for role, seen in held.said:
            found[role].append(seen)
        return found

    def server_usage(self, server: str, days: int = 30) -> ServerUsage:
        """What the ended runs of the last `days` days (today included) called of the MCP server `server` (ADR 0098, D11): its calls day
        by day, the zeros too; its tools, from the runs that kept the detail, with the roles that called them and the start of the last
        run; where the detail starts (`since`); and what the runs of before it called, with no detail. A read of the ledger alone."""
        now = self._clock()
        stamps = [shifted(now, -(days - 1 - i) * 86400)[:10] for i in range(days)]
        first = stamps[0]
        with self._lock:
            by_day = {d: (o, k) for d, o, k in self._store.server_days(server, first)}
            rows = self._store.server_tools(server, first)
            since = self._store.tools_since()
            before = self._store.server_before(server, first)
        series = [ServerDay(day=x, ok=by_day.get(x, (0, 0))[0], ko=by_day.get(x, (0, 0))[1]) for x in stamps]
        tools: dict[str, ServerTool] = {}
        for tool, role, ok, ko, last in rows:
            got = tools.get(tool)
            tools[tool] = (
                ServerTool(tool=tool, ok=ok, ko=ko, roles=[role], last=last)
                if got is None
                else ServerTool(tool=tool, ok=got.ok + ok, ko=got.ko + ko, roles=[*got.roles, role], last=max(got.last, last))
            )
        return ServerUsage(days=series, tools=list(tools.values()), since=since, before=ServerCalls(ok=before[0], ko=before[1]))

    def _catch_up_skills(self) -> None:
        """The pass's part: what nothing kept of ended runs (those of before, those stopped), a few a pass, the latest first, their
        streams read with the lock released. A run stopped is never settled: its servers are kept here, whoever read its skills first. Once none is left, the
        ledger is not asked again until a run ends without the pass."""
        if (since := self._recheck) is None:
            return
        before = shifted(self._clock(), seconds=-CATCH_UP_AFTER_S)
        with self._lock:
            found = self._store.runs_without_skills(before, CATCH_UP)
            refs = [(r, self._ref(r, self._need(r.session))) for r in found]
        read = [(r.id, Counter(self._runner.skills(ref))) for r, ref in refs]
        traces = [(r, self._runner.observe(ref).trace) for r, ref in refs if r.status == "stopped"]
        if read:
            with self._lock, self._store.transaction():
                self._store.keep_run_skills(read)
                for r, t in traces:
                    self._keep_servers(r, t)
                self._store.mark_served(r.id for r, _ in traces)
            if traces:  # written after their end, which the mark of `servers_seen` does not count
                self._seen = (-1, ""), {}
        if len(found) < CATCH_UP and since < before and self._recheck == since:
            self._recheck = None

    def _keep_servers(self, r: Run, t: tr.RunTrace) -> None:
        """Inside a transaction: what an ended run said of each MCP server."""
        saw = tr.seen_servers(t, json.loads(r.servers) if r.servers else None)
        self._store.keep_run_servers(
            r.id, [(x.server, x.status, x.ok, x.ko, x.given) for x in saw], [(x.server, n, o, k) for x in saw for n, o, k in x.tools]
        )

    def list(
        self,
        *,
        status: str = "",
        owner: str = "",
        role: str = "",
        thread: str = "",
        archived: bool | None = False,
        query: str = "",
        roots: bool = False,
        sort: str = "started",
        asc: bool = False,
        limit: int = 0,
        offset: int = 0,
    ) -> Listing:
        """The sessions, newest first, narrowed by what is given: `status` is one status or a group (`ongoing`, `ended`), `query` a text
        searched in the name, id, folder, role, thread and owner, and in what a person reads of the owner (`Called`: the agent, what it works for), `roots` the roots of their trees, the ones no session owns (each
        session says how many sub-sessions it has: they are listed with `owner="session:<name>"`, and what its tree does and costs). By default the ones not archived; `archived=None` for all. `sort` orders
        by `started`, `cost`, `status` (what runs first) or `name`, descending unless `asc`. A page: `limit` sessions (0: all) after
        `offset` skipped some; `total` says how many match, whatever the page; `summary` is the state of all the sessions."""
        capacity, named = self.capacity(), self._named(query)
        with self._lock:
            groups = d.STATUS_GROUPS
            if status and status not in d.SESSION_STATUSES and status not in groups:
                raise invalid("STATUS", f"statut invalide {status!r} : {'|'.join([*d.SESSION_STATUSES, *groups])}")
            if limit < 0 or offset < 0:
                raise invalid("PAGE", f"page invalide : limit et offset comptent des sessions, pas {limit}, {offset}")
            if sort not in SORTS:
                raise invalid("SORT", f"tri invalide {sort!r} : {'|'.join(SORTS)}")
            narrowed: dict[str, Any] = {
                "status": "" if status in groups else status,
                "statuses": groups.get(status, ()),
                "owner": self._owner(owner) if owner else None,
                "role": role,
                "thread": thread,
                "archived": archived,
                "query": query,
                "roots": roots,
                "named": named,
                "places": self._roots,  # a search finds a session by the path the views show, not only by its key
            }
            found = self._store.listed(**narrowed, sort=sort, asc=asc, limit=limit, offset=offset)
            at = self._clock()
            listing = Listing(
                sessions=[self._view(x) for x in found],
                capacity=capacity,
                total=self._store.counted(**narrowed),
                summary=Summary(
                    statuses=self._store.by_status(),
                    spent_day=self._store.spent(_before(at, 1)),
                    spent_week=self._store.spent(_before(at, 7)),
                ),
            )
        return listing.model_copy(update={"sessions": self._labelled(listing.sessions)})

    def find(
        self,
        *,
        owner: str = "",
        owners: Sequence[str] = (),
        role: str = "",
        statuses: Sequence[str] = (),
        archived: bool | None = False,
        limit: int = 0,
    ) -> builtins.list[SessionView]:
        """The sessions a brick above asks for, newest first: those `owner` names (`<kind>:<ref>`, `session:<name>`), or any of
        `owners`, in `role`, in any of `statuses` (none given: any), not archived by default (`archived=None`: all), `limit` of them (0: all); each says what its tree does and
        costs. The sessions alone: no count, no capacity, no summary, which are the console's page (`list`)."""
        if limit < 0:
            raise invalid("PAGE", f"page invalide : limit compte des sessions, pas {limit}")
        with self._lock:
            narrowed = self._owner(owner) if owner else None
            several = self._owners(owners)
            found = [
                self._view(x)
                for x in self._store.listed(
                    owner=narrowed, owners=several, role=role, statuses=tuple(statuses), archived=archived, limit=limit
                )
            ]
        return self._labelled(found)

    def states(self, ids: Iterable[str]) -> dict[str, SessionState]:
        """What works and what waits among these sessions, by id: status, messages waiting, trees, why the last run failed or was cut
        (`SessionState`). One read of the ledger whatever their number, no label (it is the name) and no owner's name: what a brick
        above reads often. An id that answers to no session is left out."""
        with self._lock:
            return self._store.states(ids)

    def by_model(self, owners: Sequence[str]) -> CostByModel:
        """What the sessions these owners hold (`<kind>:<ref>`) cost, with every session below them, split by model and by family:
        what a run says each model served, else its cost to the model its session asked for, estimated. The ledger alone: cheap."""
        with self._lock:
            held = self._owners(owners)
            found = self._store.runs_below(held) if held else []
            served = self._store.served(r.id for r, _ in found)
        shares = [c for r, asked in found for c in d.run_costs(r, served.get(r.id, ()), asked)]
        models = d.costs_by_model(shares)
        families = d.costs_by_model([replace(m, model=m.family) for m in models])
        return CostByModel(
            total_usd=round(sum(m.cost_usd for m in models), 6),
            models=[RunModelView.model_validate(m) for m in models],
            families=[FamilyCostView(family=f.model, cost_usd=f.cost_usd, estimated=f.estimated) for f in families],
        )

    def harnesses(self, runner: str = "") -> Sequence[HarnessView]:
        """The harnesses a session may run on, as the runner says them (`Traits`), the default first: each with the model its sessions get
        when none is named (the instance's, where the harness takes Debussy's models), and why it cannot launch, if it cannot."""
        return [
            HarnessView(
                harness=t.harness,
                name=t.name,
                default=i == 0,
                models=t.models,
                model=self._model if t.models else "",
                unheld=list(t.unheld),
                why=self._runner.ready(t.harness, runner),
            )
            for i, t in enumerate(self._runner.traits())
        ]

    def _traits(self, harness: str) -> Traits:
        """What the harness of a session is; one no adapter runs any more (a row of a harness since removed) is read with every default."""
        return next((t for t in self._runner.traits() if t.harness == harness), Traits(harness, harness))

    def capacity(self, runner: str = HUB) -> Capacity:
        """The runs going at this runner (the Hub's by default), the most that may, the messages that wait for a place there, and the
        pause (PAUSE, read before the lock: a file; the instance's)."""
        paused, pace = self._paused(), self._pace(runner)
        with self._lock:
            usd, period, spent = self._budget(runner)
            return Capacity(
                runner=runner,
                running=self._store.count_live_runs(runner),
                cap=self._current_cap(runner)[0],
                waiting=self._store.count_pending(runner),
                paused=paused,
                budget_usd=usd,
                period=period,
                spent=spent,
                budget_held=barriers.budget_reached(usd, spent),
                pace_held=pace,
                budget_recomputed=self._budget_recomputed(usd, period),
            )

    def ceilings(self, runner: str = HUB) -> Ceilings:
        """The ceilings on the runs of a runner (the Hub's by default): the cap and where it comes from, the budget and what is spent of it. A read of the ledger: cheap, open to every caller."""
        with self._lock:
            return self._ceilings(runner)

    def set_ceilings(self, req: SetCeilings, caller: Caller = DIRECTOR) -> Ceilings:
        """Set what the machine's runs may be: the cap (or hand it back to the environment's, `reset_cap`), the budget over a sliding
        period (or lift it, `no_budget`). The Director's, read by the next decision with no restart. Lowering a ceiling stops no run: it
        holds what would start (ADR 0049)."""
        with self._lock:
            director = self._director_of(req.runner)
        may_set_ceilings(caller, director)
        if (req.cap is not None and req.reset_cap) or (req.budget_usd is not None and req.no_budget):
            raise invalid("CEILINGS", "un plafond se règle ou se rend, pas les deux : `cap` ou `reset_cap`, `budget_usd` ou `no_budget`")
        if req.period is not None and req.budget_usd is None:
            raise invalid("CEILINGS", "une période se règle avec un montant : `budget_usd`")
        sets_cap, sets_budget = req.cap is not None or req.reset_cap, req.budget_usd is not None or req.no_budget
        if not (sets_cap or sets_budget):
            raise invalid("CEILINGS", "un plafond à régler : un `cap` ou `reset_cap`, un `budget_usd` ou `no_budget`")
        cap = None if req.cap is None else checked_cap(req.cap)
        budget = None if req.budget_usd is None else checked_budget(req.budget_usd, req.period)
        by, at = caller.ref, self._clock()  # signed on its own row: Session writes no Journal
        with self._lock, self._store.transaction():
            if sets_cap:
                self._store.set_ceiling_cap(cap, req.runner, by, at)
            if sets_budget:
                self._store.set_ceiling_budget(budget, req.runner, by, at)
            return self._ceilings(req.runner)

    def rate_limits(self) -> RateLimits | None:
        """What the last run that read them saw of the account's rate limits; None when no run has. A read of the ledger: cheap."""
        with self._lock:
            r = self._store.last_rate_limits()
            if r is None or r.rate_limits_at is None:
                return None
            s = self._need(r.session)
        windows = [RateWindowView(**w) for w in json.loads(r.rate_limits)]
        name = self._read({s.id: (s.name, party_key(s.owner))})[s.id]
        return RateLimits(seen_at=r.rate_limits_at, session=s.id, session_name=name, run=r.id, windows=windows)

    def names(self, ids: Iterable[str]) -> dict[str, str]:
        """What a person reads of each of these parties, by its key, for a brick above that shows one (`kernel.caller.shown`): a session's
        id, the label its owner gives (`labels`, at the wiring), else its name, which stays its address; a named Director's key
        (`director:<login>`), their display name (`directors`, at the wiring). A key that answers to neither is left out (it is then
        shown as it is). The owners are asked once the lock is released."""
        keys = {*ids}
        named: dict[str, tuple[str, str]] = {}
        if sessions := [k for k in keys if ":" not in k and not is_director(k)]:
            with self._lock:
                named = self._store.names(sessions)
        return self._read(named, keys)

    def sent(self, ids: Iterable[str]) -> builtins.list[SentView]:
        """The messages these sessions told, in the ledger's order, each with the session it went to and its name: a read of the ledger,
        by an index, that writes nothing. No session, nothing."""
        with self._lock:
            return [SentView.of(m, name) for m, name in self._store.sent(ids)]

    def runs_of(self, roots: Iterable[str]) -> dict[str, builtins.list[tuple[str, int, str, float]]]:
        """For each of these root sessions, the runs of its whole tree, itself included, as (session, n, started_at, cost_usd): one
        read of the ledger, no name, label or message, no cut at `MAX_SESSIONS`. What a caller that only sums runs reads instead of `tree` per root."""
        with self._lock:
            return self._store.runs_of(sorted(set(roots)))

    def _read(self, named: Mapping[str, tuple[str, str]], keys: Iterable[str] = ()) -> dict[str, str]:
        """`named` (id to name and owner's key) as a person reads it: the owner's label when it gives one, else the name; and the display name
        of each named Director among `keys`. Lock released."""
        said = self._labels(o for _, o in named.values())
        people = {k for k in keys if is_director(k)} - {party_key(DIRECTOR)}
        known = self._directors() if people else {}
        return {**{id: said[o].label if o in said else n for id, (n, o) in named.items()}, **{k: known[k] for k in people if k in known}}

    def _named(self, query: str) -> tuple[Owner, ...]:
        """The owners a person would name with this text: its words are in their label, their agent or what they work for. Lock released."""
        text = query.strip().lower()
        if not text:
            return ()
        with self._lock:
            owners = self._store.owners()
        said = self._labels(owners).items()
        return tuple(Owner(*pair(o)) for o, c in said if any(text in v.lower() for v in (c.label, c.agent_name, c.for_name, c.place_name)))

    def _labels(self, owners: Iterable[str]) -> Mapping[str, Called]:
        """The labels the owners give (`labels`), none without a seam; read with the lock released, before anything that shows a party."""
        asked = sorted(set(owners))
        return self._say(asked) if self._say is not None and asked else {}

    def _labelled(self, views: builtins.list[SessionView]) -> builtins.list[SessionView]:
        """`views` with what their owner says of them (`Called`), a session whose owner says nothing keeping its name. Lock released."""
        said = self._labels(v.owner for v in views)
        return [v.model_copy(update=vars(said[v.owner])) if v.owner in said else v for v in views]

    def tree(self, key: str, under: Mapping[str, str] = {}) -> Tree:
        """The family of a session: from `key` up through its owners (while an owner is a session) to the root, then the whole tree below
        it, depth first, with every message told to a session of it. `under` draws sessions below others (session id to the id it hangs
        from), for a brick above that owns them otherwise. A read: nothing is written."""
        with self._lock:
            focus = self._need(key)
            s = self._root(focus)
            found, runs, said = self._store.family(s.id, tree.MAX_SESSIONS + 1, under)
            partial = len(found) > tree.MAX_SESSIONS
            found = found[: tree.MAX_SESSIONS]
            ids = {x.id for x in found}
            who = (
                {x.owner.ref for x in found if x.owner.kind == "session"}
                | set(under.values())
                | {m.by.ref for m in said if m.by.kind == "session"}
            )
            named = {**self._store.names(who), **{x.id: (x.name, party_key(x.owner)) for x in found}}
            kept = [m for m in said if m.session in ids]
        names = self._read(named, (*(party_key(x.owner) for x in found), *(party_key(m.by) for m in kept)))
        return tree.assemble(focus.id, s.id, found, runs, kept, names, partial=partial, under=under)

    def trees(self, keys: Iterable[str]) -> dict[str, Tree]:
        """The tree of each of these sessions by id, each the head of its family (a session no session owns), as `tree` tells it but
        with no message: one read of the ledger and one of the labels whatever their number, which a caller that sums or replays the
        work of many sessions reads instead of `tree` for each. An id that answers to no session is left out."""
        with self._lock:
            families = self._store.families(keys, tree.MAX_SESSIONS + 1)
            who = {x.owner.ref for found, _ in families.values() for x in found if x.owner.kind == "session"}
            named = {
                **self._store.names(who),
                **{x.id: (x.name, party_key(x.owner)) for found, _ in families.values() for x in found},
            }
        names = self._read(named, (party_key(x.owner) for found, _ in families.values() for x in found))
        return {
            root: tree.assemble(root, root, found[: tree.MAX_SESSIONS], runs, [], names, partial=len(found) > tree.MAX_SESSIONS)
            for root, (found, runs) in families.items()
        }

    def _root(self, s: SessionEntry) -> SessionEntry:
        """The head of a session's family: up through its owners while an owner is a session (a cycle stops it). Inside the lock."""
        seen = {s.id}
        while s.owner.kind == "session" and (up := self._store.session(s.owner.ref)) is not None and up.id not in seen:
            seen.add(up.id)
            s = up
        return s

    @contextmanager
    def _acting(self) -> Iterator[None]:
        """The lock and the transaction of an act. An act that is refused raises `_Refusal`: what it wrote stays, its line of the trail
        is written, and the error is raised once all that is committed. Any other error rolls everything back, the trail included."""
        refusal: _Refusal | None = None
        with self._lock, self._store.transaction():
            try:
                yield
            except _Refusal as r:
                self._store.log(r.line)
                refusal = r
        if refusal is not None:
            raise refusal.error

    def _act(
        self, verb: str, caller: Caller, session: str = "", run: str = "", *, outcome: str = "ok", detail: str = "", at: str = ""
    ) -> None:
        """The one place a line of the trail is written (inside a transaction): every act of this module goes through it."""
        self._store.log(Event(at or self._clock(), caller, verb, session, run, outcome, detail))

    def _tell(
        self, req: Tell, caller: Caller, paused: bool, pace: str, terms: LaunchTerms | None, carried: Sequence[Path] = ()
    ) -> tuple[Told, _Launching | None]:
        """Inside the act: decide, write, and say what to launch once committed. `paused`: PAUSE, and `pace`: what the quota's pace holds back, read before the lock.
        `carried`: files already kept (a relief's), copied to the message as they are, outside the bound a person's tell has."""
        at = self._clock()
        s, name, start = self._destination(req, caller)
        title = checked_title(start.title) if s is None and start is not None else ""
        harness = d.checked_harness(start.harness, [t.harness for t in self._runner.traits()]) if s is None and start is not None else ""
        runner = start.runner if s is None and start is not None else ""
        if runner and self._runners is None:
            raise not_found("RUNNER", f"atelier {runner!r} inconnu")
        if runner and self._runners is not None:
            self._runners.usable(runner)
        instructions = start.instructions if s is None and start is not None else ""
        d.check_files([len(f.data) for f in req.files])
        if not instructions.strip() and not req.files:
            checked_text(req.text)  # a text may be blank only when the tell starts a session with instructions
        body = d.SEPARATOR.join(x for x in (instructions, req.text if req.text.strip() else "") if x)
        admission = barriers.admit(self._facts(paused, pace, runner=s.runner if s is not None else runner))
        if isinstance(admission, barriers.Refused):
            raise _Refusal(
                refused(admission.code, admission.why),
                Event(at, caller, "tell", s.id if s else "", outcome="refused", detail=f"{admission.code} {name}"),
            )
        created = s is None
        if s is None:
            assert start is not None
            s = SessionEntry(
                id=self._new_id(),
                name=name,
                started_at=at,
                owner=self._owner(start.owner, caller),
                requester=caller,
                cwd=self._keyed(start.cwd, known=True, runner=runner),
                model=start.model or self._model,
                effort=start.effort,
                harness=harness,
                runner=runner,
                role=start.role,
                title=title,
                thread=start.thread,
                args=json.dumps(start.args) if start.args else "",
                kit=self._keyed_kit(start.kit).model_dump_json() if start.kit is not None else "",
            )
            self._store.save_session(s)
            self._act("create", caller, s.id, at=at)
        live = next((r for r in self._store.runs(s.id) if r.live), None)
        leaving = bool(s.last_ask)
        due = not created and not leaving and live is None and terms is not None and d.renews(s.context, terms.at)
        if terms is not None and terms.paused:
            if not isinstance(admission, barriers.Held):
                admission = barriers.Held("ASIDE", "propriétaire mis de côté : le message attend sa reprise")
        elif terms is not None and terms.refused:
            if not isinstance(admission, barriers.Held):
                admission = barriers.Held("REFUSED", terms.refused)
        elif due and terms is not None and terms.hold:
            admission = barriers.Held("RELIEF", "contexte plein : la session attend sa relève")
        elif due and terms is not None and not isinstance(admission, barriers.Held):
            s = self._succeed(s, terms, caller, at)
            created = True
        kept = [self._media.write(s.id, f.name, f.data) for f in req.files] + [self._media.keep(s.id, p) for p in carried]
        self._store.add_message(
            Message(
                s.id, at, body, by=caller, files="\n".join(kept), ended=req.ended if caller.kind == "session" else 0, lead=len(instructions)
            )
        )
        if leaving:  # even during its last run: nothing but the request is read by it
            self._act("tell", caller, s.id, at=at)
            return Told(outcome="held", session=s.id, name=s.name, why="la session part : le message attend sa relève"), None
        if live is not None:
            self._act("tell", caller, s.id, live.id, at=at)
            return Told(outcome="queued", session=s.id, name=s.name, run=live.id, n=live.n), None
        if isinstance(admission, barriers.Held):
            if admission.code in barriers.CODES:
                self._store.hold(s, admission.code, admission.why, at)
            self._act("tell", caller, s.id, at=at)
            return Told(outcome="held", session=s.id, name=s.name, why=admission.why), None
        launching = self._prepare(s, caller, terms)
        assert launching is not None
        run = launching.run
        self._act("tell", caller, s.id, run.id, at=at)
        return Told(outcome="started" if created else "resumed", session=s.id, name=s.name, run=run.id, n=run.n), launching

    def _destination(self, req: Tell, caller: Caller) -> tuple[SessionEntry | None, str, Start | None]:
        """Inside the transaction: the session a tell speaks to (None: a new one), the name a new one takes, and the start options it
        has. By owner and role the holder is told whatever the start options say; by name, `model.target` decides."""
        start = req.start
        if not (req.owner or req.role):
            name = req.name or (self._free_name() if start is not None else "")
            found = self._store.named(name) if start is not None else self._store.session(name)
            target = d.target(name, found, start is not None)
            me = self._store.session(caller.ref) if target is None and caller.kind == "session" else None
            if me is not None and d.serves(self._root(me).owner):
                raise _Refusal(
                    refused("FREE_SESSION", d.free_session_why(me.name)),
                    Event(self._clock(), caller, "tell", me.id, outcome="refused", detail=f"FREE_SESSION {name}"),
                )
            return target, name, start
        if not (req.owner and req.role):
            raise invalid("ADDRESS", "une adresse par propriétaire et rôle donne les deux : owner et role")
        owner = self._owner(req.owner, caller)
        held = self._store.held(owner, req.role)
        if held is not None:
            return held, held.name, start
        if start is None:
            raise not_found(
                "UNKNOWN", f"pas de session {req.role!r} pour {req.owner!r} : donnez de quoi la démarrer (--create, --cwd, --model…)"
            )
        if (start.owner and self._owner(start.owner, caller) != owner) or (start.role and start.role != req.role):
            raise invalid("ADDRESS", "les options de démarrage contredisent l'adresse : owner et role sont ceux de l'adresse")
        if req.name and not d.valid_name(req.name):
            raise invalid("NAME", f"nom invalide {req.name!r} : minuscules, chiffres, . _ - (64 au plus)")
        name = req.name if req.name and not self._store.name_taken(req.name) else self._free_name()
        return None, name, start.model_copy(update={"owner": req.owner, "role": req.role})

    def _carry_title(self, old: SessionEntry, new: SessionEntry, at: str) -> None:
        """Inside a transaction: when the title of `old` is the Director's and `new` takes it over (the same title), `new` is written an
        `annotate` line of the Director's, so that his title stays his on the session that follows: the rule stays one fold of the trail."""
        if new.title == old.title and d.directors_title(self._store.events(old.id)):
            self._act("annotate", DIRECTOR, new.id, detail=f"repris de {old.name}", at=at)

    def _succeed(self, s: SessionEntry, r: LaunchTerms, caller: Caller, at: str) -> SessionEntry:
        """Inside a transaction: `s` archived, and a new session of its owner and role, with its name and options, in its place; told
        first `r.instructions` and where `s` stopped (`model.succession_note`), then what waited for `s`, its files read where `s` keeps
        them. What waited is delivered on `s`: its successor reads it."""
        pending, runs, why = self._store.pending(s.id), self._store.runs(s.id), d.renewed(s.context, r.at)
        kept_archived = s.archived  # an archived session answers and stays out of the lists: its successor is born archived
        self._store.save_session(d.archive(s, at, why))
        self._act("archive", caller, s.id, detail=why, at=at)
        n = SessionEntry(
            id=self._new_id(),
            name=s.name if not self._store.name_taken(s.name) else self._free_name(),
            started_at=at,
            owner=s.owner,
            requester=caller,
            cwd=s.cwd,
            model=s.model,
            effort=s.effort,
            harness=s.harness,
            runner=s.runner,
            role=s.role,
            title=s.title,
            thread=s.thread,
            args=s.args,
            kit=s.kit,
        )
        if kept_archived:
            n = d.archive(n, at, why)
        self._store.save_session(n)
        self._act("create", caller, n.id, detail=f"prend la suite de {s.id}", at=at)
        self._carry_title(s, n, at)
        brief = r.instructions.strip()
        first = d.SEPARATOR.join(x for x in (brief, d.succession_note(s, runs[-1] if runs else None)) if x)
        self._store.add_message(Message(n.id, at, first, by=caller, lead=len(brief)))
        for m in pending:
            here = [
                f for f in m.names if self._media.path(s.id, f).is_file()
            ]  # a file gone must not stop the pass: it is skipped, and said
            gone = [f for f in m.names if f not in here]
            kept = [self._media.keep(n.id, self._media.path(s.id, f)) for f in here]
            body = d.SEPARATOR.join([m.body, f"Fichier perdu, non transmis : {', '.join(gone)}"]) if gone else m.body
            self._store.add_message(Message(n.id, m.at, body, by=m.by, files="\n".join(kept), ended=m.ended))
        self._store.deliver([m.id for m in pending if m.id is not None], "", at)
        return n

    def _word(self, owner: str, role: str) -> LaunchTerms | None:
        """What the owner says of its sessions in `role` (`terms`); read with the lock released, before the act that may launch."""
        return self._terms(owner, role) if self._terms is not None else None

    def _terms_of(self, req: Tell) -> LaunchTerms | None:
        """The owner's word for the session a tell speaks to: by owner and role as the tell says them, by name as the session has them
        (a short read; none for a session this tell would start, which the tell names by owner and role or not at all)."""
        if req.owner and req.role:
            with self._lock:
                owner = self._owner(req.owner)
            return self._word(party_key(owner), req.role)
        with self._lock:
            s = self._store.session(req.name) if req.name else None
        return self._word(party_key(s.owner), s.role) if s is not None else None

    def _prepare(self, s: SessionEntry, caller: Caller, terms: LaunchTerms | None = None) -> _Launching | None:
        """Inside a transaction: a new run of `s` reading everything pending in one batch, written with the delivery; None when there
        is nothing pending or a run is going."""
        pending, runs = self._store.pending(s.id), self._store.runs(s.id)
        if ask := self._need(s.id).last_ask:  # the one guard of a session that leaves: no other message launches, by any path
            pending = [m for m in pending if m.id == ask]
        if not pending or any(r.live for r in runs):
            return None
        at = self._clock()
        expects = json.dumps(list(terms.expects)) if terms is not None and terms.expects else ""
        kit = terms.kit if terms is not None and terms.kit is not None else Kit.model_validate_json(s.kit) if s.kit else None
        kit = self._keyed_kit(kit) if kit is not None else None
        run = Run(
            id=self._new_id(),
            session=s.id,
            n=len(runs) + 1,
            status="starting",
            started_at=at,
            requested_by=caller,
            expects=expects,
            debussy=_launcher(debussy_build),
            servers="" if kit is None or kit.mcp is None else json.dumps(list(kit.mcp)),
        )
        cwd = self._keyed(s.cwd)
        if cwd != s.cwd:  # a row of before the keys: its key is written at its first launch, so that it stays no longer mixed
            self._store.save_session(replace(s, cwd=cwd))
        launched = any(
            d.reached(r.pid, self._taken(r.id)) for r in runs
        )  # a run that failed to launch never reached its harness: this is a birth
        own_id = self._traits(s.harness).own_id
        resume = d.resumes(own_id, s.native, launched)
        given = kit.prompt() if kit is not None else "" if not s.launch_args else None
        # the run's own, given to its work through the launch; the ledger keeps its hash. A run at a runner has none yet: its token is minted
        # by the take of its order, and proved by `Runners.taken_with` (ADR 0106 D5)
        token = "" if s.runner else secrets.token_urlsafe(32)
        run = replace(
            run,
            instructions=None if given is None else d.digest(given),
            resumed=resume,
            token_hash=hashlib.sha256(token.encode()).hexdigest() if token else None,
        )
        if kit is not None and given:
            self._store.keep_instructions(d.digest(given), kit.persona, kit.instructions)
        self._store.save_run(run)
        self._store.deliver([m.id for m in pending if m.id is not None], run.id, at)
        self._store.hold(self._need(s.id), "", "", "")
        self._refresh(s.id)
        if launched and not resume:  # the harness gave no id to resume by: a new session of it, and the trail says so
            self._act("launch", caller, s.id, run.id, detail=f"pas d'id natif du harnais {s.harness} : session neuve de ce harnais", at=at)
        told = tuple((m.body, tuple(self._file_key(s.id, n) for n in m.names)) for m in pending)
        return _Launching(
            run,
            Launch(
                session=s.id,
                run=run.id,
                told=told,
                cwd=cwd,
                model=s.model,
                effort=s.effort,
                harness=s.harness,
                kit=kit,
                runner=s.runner,
                token=token,
                args=() if kit is not None else s.launch_args,
            ),
            resume=resume,
            resume_as=s.native or s.id if own_id else s.id,
        )

    def _taken(self, run: str) -> bool:
        """Whether the order of a run at a runner was taken (a run on this machine has none)."""
        return self._runners is not None and any(o.taken_at for o in self._runners.orders_of(run))

    def _launch(self, x: _Launching) -> bool:
        """After the commit, with the lock released: start the run's process. A launch that fails ends the run and leaves its messages
        pending; its pid, or its failure, is written in a second transaction."""
        try:
            ref = self._runner.send(x.resume_as, x.launch) if x.resume else self._runner.launch(x.launch)
        except LaunchError as e:
            with self._lock, self._store.transaction():
                self._store.save_run(replace(x.run, status="failed", ended_at=self._clock(), result=e.why))
                self._store.undeliver(x.run.id)
                self._refresh(x.run.session)
                self._act("launch", x.run.requested_by, x.run.session, x.run.id, outcome="failed", detail=e.why)
            return False
        self._seen_live.add(x.run.id)
        with self._lock, self._store.transaction():
            r = self._store.run(x.run.id)
            if r is not None and r.live:
                self._store.save_run(replace(r, pid=ref.pid))
        if r is None or not r.live:  # stopped between the commit and the launch
            self._runner.kill(ref)
        return True

    def _settle(self, r: Run) -> int:
        """Where a live run stands, from its process (read with the lock released); returns 1 when it ended. A run still being
        launched is left to its launcher: its process is not registered yet, and would read as gone."""
        with self._lock:
            held = self._need(r.session)
            ref = self._ref(r, held)
        if not held.runner and d.launching(r, self._clock()):
            return 0
        ev = self._runner.observe(ref)
        if ev.waiting:
            return 0
        if ev.withdrawn:  # the runner will not run it: as a launch that failed, the run fails and its messages wait again
            with self._lock, self._store.transaction():
                now_r = self._store.run(r.id)
                if now_r is None or not now_r.live:
                    return 0
                self._store.save_run(replace(now_r, status="failed", ended_at=self._clock(), result=ev.withdrawn))
                self._store.undeliver(r.id)
                self._refresh(r.session)
                self._act("launch", now_r.requested_by, r.session, r.id, outcome="failed", detail=ev.withdrawn)
            return 1
        status = d.settled(ev.alive, ev.exit_code, ev.summary.error)
        with self._lock, self._store.transaction():
            now_r = self._store.run(r.id)
            if now_r is None or not now_r.live:
                return 0
            s = self._need(r.session)
            if ev.native and not s.native:
                s = replace(s, native=ev.native)
                self._store.save_session(s)
            alone = ev.summary.per_run  # the run's own cost, to count as it is (Vibe), not the cumulative of the session (Claude Code)
            counted = (
                None
                if ev.summary.cost is None
                else d.RunCost(round(ev.summary.cost, d.COST_DIGITS), s.cost_base_usd)
                if alone
                else d.run_cost(ev.summary.cost, s.cost_base_usd)
            )
            cost = now_r.cost_usd if counted is None else counted.cost
            seen = d.rate_limits_json(ev.summary.rate_limits) or now_r.rate_limits
            if seen != now_r.rate_limits:
                now_r = replace(now_r, rate_limits=seen, rate_limits_at=self._clock())
                self._store.save_run(now_r)
            lacking = d.missing(json.loads(now_r.expects) if now_r.expects else (), ev.trace.init)
            if lacking:  # the owner expected tools the run does not have: it is stopped, whatever its process says
                status = "failed"
            if status == "running":
                if now_r.status != "running" or cost != now_r.cost_usd:
                    self._store.save_run(replace(now_r, status="running", cost_usd=cost))
                    self._refresh(r.session)
                return 0
            ended = replace(
                now_r,
                status=status,
                ended_at=self._clock(),
                cost_usd=cost,
                turns=ev.summary.turns,
                result=d.missing_why(lacking) if lacking else ev.summary.result,
                exit_code=ev.exit_code,
                transcript=ev.transcript,
                missing=json.dumps(list(lacking)) if lacking else "",
            )
            self._store.save_run(ended)
            verdict = d.sleep_cut(ended, ev.slept_s, [x for x in self._store.runs(r.session) if x.n < ended.n])
            if verdict:
                ended = replace(ended, sleep_cut=True)
                self._store.save_run(ended)
            self._keep_servers(ended, ev.trace)
            self._store.keep_run_skills([(r.id, tr.called_skills(ev.trace))])
            base = s.cost_base_usd if counted is None else counted.base  # it moves with the end of the run, never before
            if alone:
                self._store.save_run_models(r.id, list(ev.summary.models))
            else:
                self._store.save_run_models(
                    r.id,
                    d.model_deltas(
                        ev.summary.models, self._store.model_bases(r.session), counted.cost if counted else 0.0, s.cost_base_usd
                    ),
                )
                self._store.save_model_bases(r.session, ev.summary.models)
            u = ev.trace.usage
            c = d.filled(s.context, u.used, u.window, ev.trace.init.model)
            self._store.save_session(replace(s, context_used=c.used, context_window=c.window, context_model=c.model, cost_base_usd=base))
            self._refresh(r.session)
            lower = counted is not None and counted.dropped
            detail = f"cumul en baisse : {ev.summary.cost} lu, {s.cost_base_usd} avant" if lower else ""
            if lacking:  # the messages stay delivered: waiting again, they would launch a run that fails at every pass
                detail = d.missing_why(lacking)
            cut = d.cut(ended)
            if verdict is False:
                detail = f"coupé par la veille {d.SLEEP_CUTS + 1} fois de suite : échec"
            self._act("settle", engine("sweep"), r.session, r.id, outcome=status, detail=d.CUT_SETTLED[cut] if cut else detail)
            if not cut:  # a run the quota cut tells its owner nothing: the session is held and the pass resumes it (ADR 0094, D4)
                self._tell_owner(ended)
        if lacking and ev.alive:  # written first, as `stop` does: a pass in another process now reads the run as ended
            self._runner.kill(self._ref(ended, s))
        return 1

    def _tell_owner(self, ended: Run) -> None:
        """Inside the transaction that settles a run: the owner of a sub-session is told that one of its runs ended, so that a session
        that delegated is woken to go on (the pass delivers it). Its sender is the sub-session: the end of its run is its last word, and
        the message belongs to the link between them. A run stopped on purpose tells no one: who stopped it knows."""
        s = self._store.session(ended.session)
        if s is None or s.owner.kind != "session":
            return
        at = self._clock()
        self._store.add_message(Message(s.owner.ref, at, d.ended_note(s.name, ended), by=Caller("session", s.id), ended=ended.n))
        self._act("tell", engine("sweep"), s.owner.ref, detail=f"fin du run {ended.n} de {s.name}", at=at)

    def _need(self, key: str) -> SessionEntry:
        s = self._store.session(key)
        if s is None:
            raise not_found("NOT_FOUND", f"pas de session {key!r}")
        return s

    def _owner(self, text: str, caller: Caller = DIRECTOR) -> Owner:
        """The owner a request names (a session by its name, uuid or prefix), or the caller's default when it names none."""
        if not text:
            return d.default_owner(caller)
        try:
            o = d.parse_owner(text)
        except ValueError as e:
            raise invalid("OWNER", str(e)) from None
        if o.kind != "session":
            return o
        owner = self._store.session(o.ref)
        if owner is None:
            raise not_found("OWNER", f"pas de session {o.ref!r} pour owner")
        return Owner("session", owner.id)

    def _owners(self, texts: Collection[str]) -> tuple[Owner, ...]:
        """`_owner` of each of these keys, the sessions they name by their id found in one read."""
        ids = {t: t.removeprefix("session:") for t in texts if t.startswith("session:")}
        known = self._store.names(ids.values()) if ids else {}
        return tuple(Owner("session", ids[t]) if ids.get(t) in known else self._owner(t) for t in texts if t)

    def _free_name(self) -> str:
        """A name for a session started without one: `session-` and the first characters of a fresh id, longer while it is taken."""
        ident = self._new_id()
        return next(n for k in range(4, len(ident) + 1) if not self._store.name_taken(n := f"session-{ident[:k]}"))

    def _ceilings(self, runner: str = HUB) -> Ceilings:
        cap, source = self._current_cap(runner)
        usd, period, spent = self._budget(runner)
        set_by, set_at = self._store.ceilings_signed(runner)
        return Ceilings(runner=runner, cap=cap, cap_source=source, budget_usd=usd, period=period, spent=spent, set_by=set_by, set_at=set_at)

    def _current_cap(self, runner: str = HUB) -> tuple[int, CapSource]:
        """The cap the CAPACITY barrier reads at each decision for a runner, and where it comes from: the ledger's, else (the Hub's alone)
        the environment's, else 4."""
        if (set_ := self._store.ceiling_cap(runner)) is not None:
            return set_, "ledger"
        if runner != HUB:
            return d.CAP_DEFAULT, "default"
        return self._cap, "env" if self._cap_from_env else "default"

    def _director_of(self, runner: str) -> str:
        """The login of the Director a runner is for, `''` the Hub's (shared work); a runner the register does not know is NOT_FOUND. Inside the lock."""
        if runner == HUB:
            return HUB
        if self._runners is None:
            raise not_found("RUNNER", f"atelier {runner!r} inconnu")
        self._runners.usable(runner)
        return next(r.director for r in self._runners.list() if r.id == runner)

    def _runner_of(self, req: Tell) -> str:
        """The runner a tell will land on, as far as it can be said before the lock: the one it starts a session at, else its session's."""
        if req.start is not None and req.start.runner:
            return req.start.runner
        with self._lock:
            found = self._store.session(req.name) if req.name and not (req.owner or req.role) else None
            if found is None and req.owner and req.role:
                try:
                    found = self._store.held(self._owner(req.owner), req.role)
                except DomainError:
                    found = None
        return found.runner if found is not None else HUB

    def _budget(self, runner: str = HUB) -> tuple[float | None, Period, float]:
        """The budget, its sliding period, and what the runs started within it cost (summed only when a budget is set): a run counts
        from its start, whole, once it has said its cost, and for nothing before. Inside the lock."""
        if (set_ := self._store.ceiling_budget(runner)) is None:
            return None, "day", 0.0
        usd, period = set_
        return usd, period, self._store.spent(_before(self._clock(), PERIODS[period][0]), runner)

    def _budget_recomputed(self, budget: float | None, period: Period) -> bool:
        """Whether what the budget counts still holds costs recomputed by the migration (`SCHEMA_V11`): a budget is set, and its period
        has not run out since the first read after it. Inside the lock; the first read stamps the time."""
        now = self._clock()
        at = self._store.recomputed_at(now)
        return budget is not None and at is not None and at > _before(now, PERIODS[period][0])

    def _facts(self, paused: bool, pace: str, budget: tuple[float | None, Period, float] | None = None, runner: str = "") -> barriers.Facts:
        """What the barriers read, in the lock: `runner` is the one whose runs the cap counts ('' the hub's); `pace` is what the callback said, before the lock; `budget` is the pass's, summed once for all its messages; none, a decision of its own."""
        usd, period, spent = budget or self._budget(runner)
        return barriers.Facts(
            paused=paused,
            running=self._store.count_live_runs(runner),
            cap=self._current_cap(runner)[0],
            budget=usd,
            period=period,
            spent=spent,
            pace=pace,
            absent=self._runners.absent(runner, self._clock()) if runner and self._runners is not None else "",
        )

    def _keyed(self, cwd: str, known: bool = False, runner: str = "") -> PlaceKey:
        """A folder as its key: a relative path is made absolute here, in this process. Told as a key (`racine:relatif`), it is kept as
        it is; with `known`, as a tell asks, the root of that key must be one of this machine's (invalid `PLACE` otherwise: a path that
        holds a colon is written `./a:b`), a row already kept is read leniently, its launch says what it cannot reach."""
        if cwd and is_key(cwd):
            if known and cwd.split(":", 1)[0] not in (LOCAL, *self._roots):
                raise invalid(
                    "PLACE",
                    f"lieu {cwd!r} : pas de racine {cwd.split(':', 1)[0]!r} (un chemin relatif qui contient « : » s'écrit « ./{cwd} »)",
                )
            key = keyed(cwd, self._roots)
        else:
            key = keyed(os.path.abspath(cwd) if cwd else cwd, self._roots)
        if runner and key.split(":", 1)[0] in (LOCAL, "instance"):  # the Hub's own folders: the runner's machine does not have them
            raise invalid(
                "PLACE",
                f"lieu {cwd!r} : une session d'atelier ne travaille pas dans un dossier du siège ({key.split(':', 1)[0]}:), "
                "elle a son dossier sur la machine de l'atelier",
            )
        return key

    def _ref(self, r: Run, s: SessionEntry) -> Ref:
        """A run of the ledger as its runner knows it: with the transcript its end found, as the key it was kept under and not to be
        looked for again, and the harness of its session and the id that harness gave it."""
        return Ref(r.id, r.pid, r.session, PlaceKey(r.transcript) if r.transcript else None, s.harness, s.native, s.runner)

    def _keyed_kit(self, kit: Kit) -> Kit:
        """The kit with the folder of each skill and of each plugin as a key (one already a key is left as it is)."""
        if not (kit.folders or kit.plugins):
            return kit
        return kit.model_copy(
            update={
                "folders": {n: self._keyed(f) for n, f in kit.folders.items()},
                "plugins": {n: self._keyed(f) for n, f in kit.plugins.items()},
            }
        )

    def _file_key(self, session: str, name: str) -> PlaceKey:
        """A file a message carries, as the key of its place: the harness reads it at the path its machine resolves."""
        return keyed(os.path.abspath(self._media.path(session, name)), self._roots)

    def _view(self, x: d.Listed) -> SessionView:
        """The session as a view: its folder as the path it is on this machine, the ledger keeping its key; the key as it is when this
        process has not its root (a list is never refused for one row)."""
        try:
            where = located(x.entry.cwd, self._roots)
        except DomainError:
            where = x.entry.cwd
        return SessionView.of(x).model_copy(update={"cwd": where})

    def _refresh(self, session: str) -> None:
        """The session's roll-up, from its runs (inside a transaction)."""
        s = self._need(session)
        status, ended, cost = d.rollup(self._store.runs(session))
        self._store.save_session(replace(s, status=status, ended_at=ended, cost_usd=cost))


class _Seen(NamedTuple):
    """An answer of `servers_seen`, and the windows it holds for: those that open from `since` on and before `until`, when the first of
    its runs to have ended leaves (never, "9", when none of them said anything)."""

    since: str
    until: str
    said: builtins.list[tuple[str, ServerSeen]]


def _before(stamp: str, days: int) -> str:
    """The ledger's stamp `days` days before `stamp`."""
    return shifted(stamp, -days * 86400)
