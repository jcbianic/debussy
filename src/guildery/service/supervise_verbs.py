"""supervise_verbs: what a supervisor's session may do to a card, `bin/guildery supervise <verb>` (SUP-9, design § 4, § 8.2).

    verbs = SupervisorVerbs.for_tree(code_root)          # the caller is GUILDERY_SESSION_ID's session
    verbs.call(Call("look", card="a1"))                  # Done(code, out, reason)

`call` is the one entry point: every guard holds inside it, whoever calls, in this order:
  1. the arguments (each verb's `needs`, its text limit, a valid card id): Done 2, nothing written;
  2. the caller: a task-master's (tm-<board>-<n>) or the Board Master's session (switches.supervisor_caller), never a
     dispatcher, another session or none;
  3. the verb is one of its kind's (guildery.domain.supervise_caps.RULES);
  4. operating/NO_IMPROVE holds every verb;
  5. a card verb's card is live: in Supervision.scan(), class not closed;
  6. a task-master holds it in custody (Custody.holder); the Board Master holds every card of the board;
  7. the card's class, 8. the caps (supervise_caps.refusal over the ledger, the Paris day);
  9. the effect, then one line of the ledger `ok …` (Supervision.act: by the instance, the verb, the card, its run or, for a verb
     on no card, the caller's session, the episode).
Steps 2 to 8 refuse with Done 3 and one ledger line `refused: <why>`, and write nothing else (a log is allowed under NO_IMPROVE).
The caps are read and the line written under runtime/supervision/verbs.lock, so two calls never both pass a cap.

The episode a cap « per episode » counts in comes from `episode(card_class)` (default supervise_caps.default_episode: card,
class and key; SUP-2 will pass its own ids).

Verbs: look (class, run, tool in flight, engine and land state, the run's last 40 steps); note (a journal line `note` from
taskmaster, CardJournal.record, signed by the journal); memo (replaces memory/log/supervision/<instance>.md); escalate (a
message in the Board Master's inbox, Supervision.post); nudge (Sessions.tell to the card's last run, sender taskmaster: a
resume, it costs a run) and rebase (a nudge whose text is REBASE); retry (runtime/cards/<id>.retry {at, by, run}: the tick
zeroes the tries and resumes the run it names); stop (under the card's lock, the named run still the last and running:
Sessions.stop and a .retry naming it, the tick resumes it once); grant (CARD_RUN_BUDGET_USD more in
runtime/cards/<id>.grant.json, its why the text). The Board Master's: reassign (Custody.reassign), report
(runtime/supervision/board.json report and report_at), tell-director (a line of its outbox, Supervision.reply). propose and aside
answer 2, not yet (SUP-13, SUP-10).
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping

from guildery.domain import supervise_caps
from guildery.domain.card_log import NOTE_TOPICS
from guildery.domain.custody import CustodyRefused
from guildery.domain.moment import PARIS
from guildery.domain.supervision import CardClass
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service._tick_cards import GRANT, RETRY
from guildery.service.card_journal import ID, CardJournal, CardRefused
from guildery.service.custody import Custody
from guildery.service.sessions import SessionError, Sessions
from guildery.service.supervision import ACTIONS, ENGINE, MEMO, Scan, Supervision
from guildery.service.switches import Switches, supervisor_caller

LOCK = "runtime/supervision/verbs.lock"
BOARD = "runtime/supervision/board.json"
CARD_LOCK = "runtime/cards/{}.lock"   # the card's lock, card_journal's
STEPS = 40
REBASE = "card-implementer: rebase improve-{card} on main in the worktree, resolve, commit, then go on"
VERBS = tuple(supervise_caps.RULES)   # the verbs of `call`; NOT_YET answer 2
_INSTANCE = re.compile(r"tm-[a-z0-9]+-[0-9]+")
NOT_YET = {"propose": "propose: not yet (SUP-13)", "aside": "aside: not yet (SUP-10)"}


@dataclass(frozen=True)
class Call:
    """One verb and its arguments (the ones it does not take stay empty)."""
    verb: str
    card: str = ""
    text: str = ""
    run: str = ""
    topic: str = ""
    to: str = ""


@dataclass(frozen=True)
class Done:
    """code: 0 done (`out` the text for the caller), 2 invalid, 3 refused (`reason` why), 1 failed."""
    code: int
    out: str = ""
    reason: str = ""


class _Refused(Exception):
    def __init__(self, reason: str, code: int = 3):
        super().__init__(reason)
        self.reason, self.code = reason, code


class SupervisorVerbs:
    """`home`: the state (GUILDERY_HOME); `supervision` its scan and ledger, `cards` its journals, `sessions` its runs, `custody` the
    task-masters' registry; `clock()` the aware now; `environ` the caller's (GUILDERY_SESSION_ID); `episode(card_class)` the
    episode of a card's class."""

    def __init__(self, home: Path | str, store: StateStore, settings: Settings, supervision: Supervision, cards: CardJournal,
                 sessions: Sessions, custody: Custody, *, clock: Callable[[], datetime] | None = None,
                 environ: Mapping[str, str] | None = None, episode: Callable[[CardClass], str] = supervise_caps.default_episode):
        self._home, self._store, self._settings = Path(home), store, settings
        self._sup, self._cards, self._sessions, self._custody = supervision, cards, sessions, custody
        self._clock = clock or (lambda: datetime.now(PARIS))
        self._environ = dict(environ or {})
        self._episode = episode

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None) -> "SupervisorVerbs":
        """The service on the real adapters: guildery.conf of the tree `code_root`, its GUILDERY_HOME the state, the caller's
        `environ` (default: this process's) for every service, its Sessions supervised (a resume it starts settles itself)."""
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(code_root, env)
        state = Path(settings.get("GUILDERY_HOME") or code_root)
        store = StateStore(state)
        cards = CardJournal.for_tree(code_root, env)
        sessions = Sessions.for_tree(code_root, env, supervised=True)
        return cls(state, store, settings, Supervision(state, store, settings, cards, sessions, environ=env), cards, sessions,
                   Custody(state, store), environ=env)

    def call(self, c: Call) -> Done:
        """The verb `c`, its guards first (the module's doc): Done 0, 2 invalid, 3 refused (one ledger line), 1 failed."""
        if c.verb in NOT_YET:
            return Done(2, reason=NOT_YET[c.verb])
        rule = supervise_caps.RULES.get(c.verb)
        if rule is None:
            return Done(2, reason=f"unknown verb: {c.verb}")
        if fault := _faults(c, rule):
            return Done(2, reason=fault)
        who = supervisor_caller(self._home, self._environ, self._settings)
        kind = supervise_caps.kind_of(who)
        wake = self._environ.get("GUILDERY_SESSION_ID") or ""
        by = who or "not-a-supervisor"
        ctx = {"card": c.card, "run": c.run or ("" if rule.card else wake)}
        if not kind:
            return self._refuse(by, c, ctx, f"{by}: only a task-master's or the Board Master's session calls a supervisor verb")
        if kind not in rule.who:
            return self._refuse(by, c, ctx, supervise_caps.refusal(c.verb, kind=kind, now=self._clock(), tz=PARIS))
        switches = Switches(self._home, self._settings)
        if switches.on("NO_IMPROVE"):
            return self._refuse(by, c, ctx, switches.refusal("NO_IMPROVE"))
        scan = None
        if rule.card:
            scan = next((s for s in self._sup.scan() if s.card_class.card == c.card and s.card_class.cls != "closed"), None)
            if scan is None:
                return self._refuse(by, c, ctx, f"{c.card}: no live orchestrated card")
            ctx.update(run=c.run or scan.signals.run_id, episode=self._episode(scan.card_class))
            holder = self._custody.holder(c.card) if kind == supervise_caps.TM else who
            if holder != who:
                return self._refuse(by, c, ctx, f"{c.card}: not in {who}'s custody ({holder or 'no one'} holds it)")
        with self._store.lock(self._home / LOCK):
            why = supervise_caps.refusal(c.verb, kind=kind, card_class=scan.card_class.cls if scan else "", lines=self._ledger(),
                                         by=who, card=c.card, episode=ctx.get("episode", ""), wake=wake, now=self._clock(), tz=PARIS)
            if why:
                return self._refuse(by, c, ctx, why)
            try:
                out, said = getattr(self, "_" + c.verb.replace("-", "_"))(c, who, scan)
            except _Refused as e:
                if e.code != 3:
                    return Done(e.code, reason=e.reason)
                return self._refuse(by, c, ctx, e.reason)
            except OSError as e:
                self._sup.act(by, c.verb, **ctx, result=f"failed: {e}")
                return Done(1, reason=f"{c.verb}: {e}")
            self._sup.act(by, c.verb, **ctx, result="ok" + (f" {said}" if said else ""))
        return Done(0, out)

    # ------------------------------------------------------------------ the verbs: (text for the caller, what the ledger says)

    def _look(self, c: Call, who: str, scan: Scan) -> tuple[str, str]:
        k, g = scan.card_class, scan.signals

        def age(t: datetime | None) -> str:
            return f"{max(0, int((scan.at - t).total_seconds())) // 60} min" if t else "-"

        engine = self._store.read(self._home / ENGINE.format(c.card))
        engine = engine if isinstance(engine, dict) else {}
        rows = [f"{k.card} · {k.cls}{' (judgment)' if k.judgment else ''} · key {k.key or '-'} · since {age(k.since)}",
                f"run {g.run_id} {g.run_status}" if g.run_id else "no run",
                f"activity {age(g.activity_at)} · tool in flight {g.in_flight.name + ' ' + age(g.in_flight.since) if g.in_flight else '-'}"
                f" · live sub-agents {g.subagents_live}",
                f"engine: respawns {engine.get('respawns', 0)} · budget_said {bool(engine.get('budget_said'))}"
                f" · held_since {engine.get('held_since') or '-'}",
                f"land: {'refused ' + str(g.land_refusal[0]) + ', tries ' + str(g.land_refusal[1]) + ', ' + age(g.land_since) if g.land_refusal else '-'}",
                f"awaiting the Director: {g.wait_item + ' · ' + age(g.wait_since) if g.wait_since else '-'}"]
        if g.run_id:
            try:
                steps = self._sessions.output(g.run_id, steps=STEPS, settle=False).steps
            except SessionError:
                steps = ()
            rows.append(f"last {STEPS} steps:")
            rows += [f"- {s.at or ''} {s.kind}: {' '.join(str(s.text).split())[:300]}" for s in steps] or ["(none)"]
        return "\n".join(rows) + "\n", ""

    def _note(self, c: Call, who: str, scan: Scan) -> tuple[str, str]:
        try:
            line = self._cards.record(c.card, "note", "taskmaster", text=c.text.strip(), topic=c.topic,
                                      episode=self._episode(scan.card_class))
        except CardRefused as e:
            raise _Refused(f"note: {e}", e.code if e.code in (2, 3) else 1) from e
        return f"note {c.card} ({c.topic}) {line['at']}\n", c.topic

    def _memo(self, c: Call, who: str, scan: None) -> tuple[str, str]:
        self._store.write(self._home / MEMO.format(who), c.text.strip() + "\n")
        return f"memo {MEMO.format(who)}\n", ""

    def _escalate(self, c: Call, who: str, scan: None) -> tuple[str, str]:
        path = self._sup.post("boardmaster", c.text.strip(), sender=who)
        return f"escalated to the Board Master ({path.name})\n", path.name

    def _nudge(self, c: Call, who: str, scan: Scan, text: str = "") -> tuple[str, str]:
        """A message to the card's last run from taskmaster (Sessions.tell): a resume when none goes, else it waits. Told or
        queued after a held resume (the message is written first), it is done; an invalid tell (2) is refused."""
        run = scan.signals.run_id
        if not run:
            raise _Refused(f"{c.verb}: {c.card} has no run to tell")
        try:
            told = self._sessions.tell(run, text or c.text.strip(), sender="taskmaster")
        except SessionError as e:
            if e.code == 2:
                raise _Refused(f"{c.verb}: {e.reason}") from e
            return f"{c.verb} {c.card}: queued for {run} ({e.reason})\n", "queued"
        return f"{c.verb} {c.card}: {told.outcome}{' as ' + told.run if told.run else ''}\n", told.outcome

    def _rebase(self, c: Call, who: str, scan: Scan) -> tuple[str, str]:
        return self._nudge(c, who, scan, REBASE.format(card=c.card))

    def _retry(self, c: Call, who: str, scan: Scan) -> tuple[str, str]:
        """runtime/cards/<id>.retry {at, by, run}: the tick zeroes the card's tries and resumes its last run."""
        self._store.write(self._home / RETRY.format(c.card), self._retry_doc(who, scan.signals.run_id))
        return f"retry {c.card}: the tick resumes {scan.signals.run_id} at its next pass\n", ""

    def _stop(self, c: Call, who: str, scan: Scan) -> tuple[str, str]:
        """Under the card's lock (card_journal's): the runs read again (settled), the newest of card-<id> must be `c.run` and
        running; then Sessions.stop and a .retry naming it, so the tick resumes it once. A run the tick started after the scan
        is the newest: the one named is then refused, never the new one stopped."""
        with self._store.lock(self._home / CARD_LOCK.format(c.card)):
            last = next((s for s in self._sessions.list() if s.role == f"card-{c.card}"), None)
            if last is None or last.id != c.run:
                raise _Refused(f"stop: {c.run} is no longer the last run of card-{c.card} ({last.id if last else 'none'} is)")
            if not last.running:
                raise _Refused(f"stop: {c.run} is not running ({last.status})")
            self._sessions.stop(c.run)
            self._store.write(self._home / RETRY.format(c.card), self._retry_doc(who, c.run))
        return f"stop {c.card}: {c.run} stopped, the tick resumes it once at its next pass\n", ""

    def _grant(self, c: Call, who: str, scan: Scan) -> tuple[str, str]:
        """One run's budget more for the card, CARD_RUN_BUDGET_USD, appended to runtime/cards/<id>.grant.json under the card's
        lock (a bare grant object of the Director's kept as the first): the tick's cap is CARD_BUDGET_USD plus the grants."""
        usd = self._settings.number("CARD_RUN_BUDGET_USD", 20)
        path = self._home / GRANT.format(c.card)
        with self._store.lock(self._home / CARD_LOCK.format(c.card)):
            doc = self._store.read(path)
            grants = doc.get("grants") if isinstance(doc, dict) and "grants" in doc else [doc] if isinstance(doc, dict) else []
            grants = [g for g in grants if isinstance(g, dict)] if isinstance(grants, list) else []
            at = self._clock().astimezone(PARIS).isoformat(timespec="seconds")
            self._store.write(path, {"grants": [*grants, {"usd": usd, "by": who, "at": at, "why": c.text.strip()}]})
        return f"grant {c.card}: {usd:g} $ more, the tick lifts its budget at its next pass\n", f"{usd:g} $"

    def _reassign(self, c: Call, who: str, scan: Scan) -> tuple[str, str]:
        try:
            dst = self._custody.reassign(c.card, c.to, by=who)
        except CustodyRefused as e:
            raise _Refused(f"reassign: {e}") from e
        return f"reassign {c.card}: held by {dst}\n", f"to {dst}"

    def _report(self, c: Call, who: str, scan: None) -> tuple[str, str]:
        """runtime/supervision/board.json's report and report_at (the console shows it), its other keys kept."""
        path = self._home / BOARD
        doc = self._store.read(path)
        doc = doc if isinstance(doc, dict) else {}
        self._store.write(path, {**doc, "report": c.text.strip(), "report_at": self._clock().astimezone(PARIS).isoformat(timespec="seconds")})
        return f"report {BOARD}\n", ""

    def _tell_director(self, c: Call, who: str, scan: None) -> tuple[str, str]:
        self._sup.reply(who, c.text.strip())
        return "told the Director (runtime/supervision/outbox/boardmaster.jsonl)\n", ""

    # ------------------------------------------------------------------ internal

    def _retry_doc(self, who: str, run: str) -> dict:
        return {"at": self._clock().astimezone(PARIS).isoformat(timespec="seconds"), "by": who, "run": run}

    def _refuse(self, by: str, c: Call, ctx: dict, why: str) -> Done:
        self._sup.act(by, c.verb, **ctx, result=f"refused: {why}")
        return Done(3, reason=why)

    def _ledger(self) -> list[dict]:
        try:
            text = (self._home / ACTIONS).read_text(errors="replace")
        except OSError:
            return []
        out = []
        for line in text.splitlines():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if isinstance(d, dict):
                out.append(d)
        return out


def _faults(c: Call, rule: supervise_caps.Rule) -> str:
    """What is wrong with the arguments of `c`, "" when nothing is."""
    given = {k for k in ("card", "text", "run", "topic", "to") if getattr(c, k).strip()}
    if missing := [k for k in rule.needs if k not in given]:
        return f"{c.verb}: missing {', '.join(missing)}"
    if extra := sorted(given - set(rule.needs)):
        return f"{c.verb}: takes no {', '.join(extra)}"
    if c.topic and c.topic not in NOTE_TOPICS:
        return f"{c.verb}: topic one of {'|'.join(NOTE_TOPICS)}"
    if c.to and c.to != "new" and not _INSTANCE.fullmatch(c.to):
        return f"{c.verb}: --to new or tm-<board>-<n>"
    if c.card and not ID.fullmatch(c.card):
        return f"{c.verb}: invalid card id {c.card!r}"
    if rule.chars and len(c.text.strip()) > rule.chars:
        return f"{c.verb}: {len(c.text.strip())} characters, {rule.chars} at most"
    return ""
