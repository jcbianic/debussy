"""supervision: what each live orchestrated card is doing, gathered from the home and classified (SUP-1, design § 3, § 5),
and the supervisors' runtime (SUP-7, design § 8.3-8.5).

    sup = Supervision.for_tree(code_root)
    sup.scan()      # [Scan(card_class, signals, at)], one per armed orchestrated card not closed, by card id
    sup.wake(instance, reason, brief)   # Wake(status, run, cause, reason): one capped turn of a supervisor (a task-master resumes its session)
    sup.wake(instance, deliver=True)    # a message just posted to a task-master: its turn now, not at the tick's next pass
    sup.post(role, text, sender=…)      # a message in runtime/supervision/inbox/<role>/, for its next wake
    sup.settle(role)                    # the inbox files its last wake showed, moved to done/ once that wake ended done or stopped
    sup.reply(role, text)               # a supervisor's reply, one line of runtime/supervision/outbox/<role>.jsonl
    sup.act(by, verb, result=…)         # one line of the action ledger, runtime/supervision/actions.jsonl (a wake's says its reason)
    sup.incidents(days)                 # [Incident] of the event log's last `days` days, normalized, one per episode (SUP-2)

`wake` is the one entry point to a supervisor's session, whoever calls it (the tick's step, `bin/guildery supervise wake`, a
future dispatcher session): the guards and the caps hold inside it, so no caller can skip them. A wake is one turn, capped at
SUP_WAKE_USD, on Read and Bash, of `tm-<board>-<n>` or of a Board Master (`boardmaster` for the self board,
`boardmaster-<board>` for a board of supervise_caps.BM_BOARDS: inklyne).

A task-master is ONE session for its whole life: each wake resumes the Claude session of its last run (`Sessions.open(resume=)`,
a new record `resumed_from` the last, the same transcript), so the transcript is its memory and the prompt of a resumed turn is
only the news (the wake's header, the inbox, the cards in custody, the end line). It starts a fresh session, whose prompt is the
whole contract below, when it has none yet, when its last run did not end `done` or `stopped` (a failed, lost or over-budget
run, or one the tick stopped as hung: its transcript is not trusted), when the context of its last run is SUP_TM_CTX_MAX_PCT %
full or more (the memo carries it over), or when the resume itself does not start. A Board Master stays one fresh session
per wake. A fresh prompt is the role prompt (core/prompts/taskmaster.md or boardmaster.md; a short fallback prompt if the
file is missing), then for a task-master of a board other than self core/prompts/taskmaster-context.md and for the Board Master of such a board
core/prompts/boardmaster-context.md (a one-line fallback each), and the brief of the wake contract (§ 8.4): the reason, the memo (memory/log/supervision/<instance>.md), the
inbox, the cards in custody (the caller's `brief`) and the verbs. runtime/supervision/wakes/<instance>.json names its last run.

The gate of a wake, in order (design § 8.5): NO_IMPROVE and PAUSE (held, nothing said); the family's spend of the Paris day
(tm-<board>-<n> and dispatch-<board> are family tm-<board>, capped together at SUP_TM_DAY_USD; boardmaster alone at
SUP_BM_DAY_USD; boardmaster-inklyne alone at SUP_BM_INKLYNE_DAY_USD, supervise_caps.day_cap): the ended records' cost_usd, the running ones' budget_usd and the ledger's cost_usd; when that plus the wake's
SUP_WAKE_USD goes over the cap, held, and one incident.board {cause: supervisor-capped, family, board, spent, cap} a Paris day; then SUP_CONCURRENT supervisor runs
at once; then a run of the same instance going; then the limits of Sessions.open (supervisors are paused first). The
gate and the open hold runtime/supervision/wake.lock: two wakes at once never both pass it.

Read-only: scan() writes nothing (the session records are read as they stand, `list(settle=False)`). Per card it reads

  - its journal (memory/log/cards/<id>.jsonl): the state, the `blocked` line's instant, the Director's oldest open item;
  - the newest run of `card-<id>` (runtime/sessions/): id, status, start;
  - that run's activity, `stat` only: the latest mtime of its stream (runtime/logs/<run>.jsonl), its transcript and its
    sub-agents' `<transcript stem>/subagents/agent-*.jsonl`, never before the run's start (a resume reuses an old
    transcript); an `agent-*.meta.json` with `finished: false` is a live sub-agent. No journal line is activity: a
    supervisor's note, an engine line or a Director's answer moves nothing here (an answer only feeds the wait);
  - the tool in flight: the last 64 KB of the transcript and of each live sub-agent's file, the newest unanswered leaf call
    (an Agent/Task call whose sub-agent is live is none);
  - runtime/cards/<id>.engine.json (respawns, budget_said, held_since, held_why), and whether the run went over its own cap
    (budget_exceeded in its record), runtime/land/improve-<id> ("<code> <head> <tries>"
    and its mtime), bin/land's land.ok of improve-<id> at or after the journal's build (memory/log/events/, the days since
    the build only);
  - the Director's presence: runtime/presence.json and the presence.span events since the wait opened
    (guildery.domain.presence.director_active).

The thresholds are guildery.conf's SUP_*_MIN (guildery.domain.supervision.Thresholds).
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Collection, Mapping

from guildery.domain import incidents, limits, moment, presence, supervise_caps, supervision
from guildery.domain.incidents import Incident
from guildery.domain.supervision import CardClass, Signals, Thresholds
from guildery.repository import agent_runner
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service.card_journal import CardJournal, CardRefused
from guildery.service.sessions import Session, SessionError, Sessions
from guildery.service.switches import Switches, supervisor_caller

TAIL_BYTES = 64 * 1024
RESIDENT_GRACE_S = 15   # a resident younger than this may not have made its FIFO yet: a failed feed is not "dead" before
ENGINE = "runtime/cards/{}.engine.json"
LAND = "runtime/land/improve-{}"
PRESENCE = "runtime/presence.json"
EVENTS = "memory/log/events"
SUP = "runtime/supervision"
WAKES = SUP + "/wakes/{}.json"
RESIDENT = SUP + "/resident/{}.fifo"   # the FIFO a resident task-master reads its turns from
INBOX = SUP + "/inbox/{}"
OUTBOX = SUP + "/outbox/{}.jsonl"
ACTIONS = SUP + "/actions.jsonl"
WAKE_LOCK = SUP + "/wake.lock"   # held by `wake` from its gate to its record
MEMO = "memory/log/supervision/{}.md"
ASIDES = "memory/log/supervision/asides.jsonl"   # the supervisors' side questions and their answers (SUP-10)
PROPOSALS = "memory/log/supervision/proposals.jsonl"   # the Board Master's proposals {at, card, cause, episodes, title} (SUP-13)
ROLE_PROMPTS = {"tm": "core/prompts/taskmaster.md", "boardmaster": "core/prompts/boardmaster.md"}
CONTEXT_PROMPT = {"tm": "core/prompts/taskmaster-context.md", "boardmaster": "core/prompts/boardmaster-context.md"}
# appended after the role prompt of a supervisor of a product board (a task-master's, or boardmaster-<board>)
_STUB_CONTEXT = {"tm": ("Your board is a product board: delivery is a draft PR (« PR brouillon ») opened by the engine, never a push or "
                        "a merge by anyone; rebase and reland are refused."),
                 "boardmaster": ("Your board is a product board: you judge its cards only; delivery is a draft PR (« PR brouillon ») "
                                 "opened by the engine, never a push or a merge by anyone.")}
WAKE_TOOLS = "Read,Bash"
TM_DIR = SUP + "/tm"
CTX_MAX_PCT = 85    # SUP_TM_CTX_MAX_PCT: the context fill from which a task-master's session is rotated (0: never)
NEWS = ("(no card changed since your last wake: the message in your inbox is the news; "
        "`bin/guildery supervise look <card>` shows any card of yours)")   # the brief of a wake that only delivers a message
BOARD_HEADER = "## The board"   # the Board Master's brief opens with it (SUP-13), where a task-master's says « ## Cards in custody »
_INSTANCE = re.compile(r"tm-[a-z0-9]+-[0-9]+|boardmaster(-[a-z0-9]+)?")   # and a kind_of: boardmaster-<board> of BM_BOARDS only
_SENDER = re.compile(r"[A-Za-z0-9._-]{1,60}")
_STUB_PROMPT = """[FALLBACK ROLE PROMPT: this supervisor's role prompt (core/prompts/taskmaster.md or boardmaster.md) is missing.]
You are {instance}, a supervisor of the Guildery's orchestrated cards, woken for one short session. Read the brief below and
what it names, judge, and say what you see. You never answer for the Director, never give a Go, never write an `answer` line,
never touch a verdict, a stage, a landing, `main` or a switch.
"""
_VERBS = {
    "tm": """bin/guildery supervise look <card>                               free
bin/guildery supervise aside <card> -- "question"                 3 per card per day, SUP_ASIDE_USD each: a side question on a digest of the card, the answer to you alone (never to the run)
bin/guildery supervise note <card> --topic flag|diagnosis|act|escalated -- "text"   6 per card per day
bin/guildery supervise nudge <card> -- "text"                    1 per episode (costs a run), not while the Director is awaited, 1500 characters
bin/guildery supervise rebase <card>                              1 per episode, classes blocked|restarts-spent|land-stuck|stopped, no run of the card going: a session of its own rebases improve-<card> on main in its worktree
bin/guildery supervise stop <card> --run <id>                     1 per episode, 2 per card per day, class run-silent
bin/guildery supervise retry <card>                               1 per episode, class restarts-spent
bin/guildery supervise reland <card>                              1 per episode, 2 per card per day, class land-stuck: the tick lands it again
bin/guildery supervise grant <card> -- "why"                      1 per card lifetime, class budget
bin/guildery supervise incident <card> -- "text"                  2 per card per day, 500 characters: an incident of yours in the event log (cause tm-reported), for a blockage the tick's rules do not name
bin/guildery supervise escalate -- "text"                         3 per day, 1500 characters (to the Board Master)
bin/guildery supervise reply -- "text"                            6 per day, 1500 characters: your answer to the Director, only after a message from him newer than your last reply
bin/guildery supervise tell-director -- "text"                    3 per day, 1500 characters: what he must know and none of your verbs settles, in your thread of the console; never an answer, a Go or a verdict
bin/guildery supervise memo -- "text"                             1 per wake, 2000 characters at most (not once retired)
bin/guildery supervise postmortem -- '{"worked": [{"text": "…", "evidence": ["f1"]}], "worked_less": […], "lessons": […], "suggestions": [{"text": "…", "cause": "<incident cause|other>", "evidence": […], "expected_effect": "…"}]}'
                                                                  1 per wake, once retired: your own post-mortem's judgment
(exit 0 done, 3 refused with why on stderr: a cap, the card's class, custody; every call is a line of the ledger)""",
    "boardmaster": """bin/guildery supervise look <card>                               free
bin/guildery supervise aside <card> -- "question"                 6 per day, SUP_ASIDE_USD each: a side question on a digest of the card, the answer to you alone (never to the run)
bin/guildery supervise note <card> --topic flag|diagnosis|act|escalated -- "text"   6 per card per day
bin/guildery supervise retry <card>                               1 per episode, class restarts-spent
bin/guildery supervise reassign <card> --to new|<tm>              3 per day
bin/guildery supervise report -- "text"                           1 per wake, 1500 characters at most
bin/guildery supervise tell-director -- "text"                    3 per day, 1500 characters
bin/guildery supervise message --to <tm> -- "text"                4 per day: to a task-master's inbox (it wakes it; it answers by escalate)
bin/guildery supervise memo -- "text"                             1 per wake, 2000 characters at most
bin/guildery supervise propose -- '{"idea": "…", "cause": "<incident cause>", "evidence": ["<episode id>", "<episode id>"], "expected_effect": "…"}'
                                                                  2 per day: >= 2 incident episodes of that cause in the last 7 days, no open card of yours on it
bin/guildery supervise postmortem -- '{"worked": […], "worked_less": […], "lessons": […], "suggestions": […], "proposals_review": [{"card": "…", "text": "…"}]}'
                                                                  1 per wake: your judgment of the roll-up waiting (a post-mortem wake)
SUP_BM_ACTS holds your acts: off look, aside, memo, report, postmortem; talk adds note, tell-director, message; on adds retry, reassign, propose
(exit 0 done, 3 refused with why on stderr: a cap, the card's class, SUP_BM_ACTS; every call is a line of the ledger)""",
}
_END = {"tm": "End with `supervise memo`. Never answer for the Director; tell him only through `supervise tell-director` and the `--topic flag` note.",
        "boardmaster": "End with `supervise memo`. Speak to the Director only through `supervise tell-director`."}
PM_HEADERS = {"tm": "## Retirement", "boardmaster": "## Post-mortem"}   # a post-mortem wake's brief opens with it (SUP-17)
_END_PM = {"tm": "End with `supervise postmortem` (one call); your memo is closed: you are retired.",
           "boardmaster": "End with `supervise postmortem` (one call), then `supervise memo` if you have something to keep."}


@dataclass(frozen=True)
class Scan:
    """One card: its class, the signals it came from, and the instant of the scan (`at`, what their ages are counted from)."""
    card_class: CardClass
    signals: Signals
    at: datetime
    board: str = "self"   # the card's board: its journal's context, self when empty


@dataclass(frozen=True)
class Wake:
    """What `wake` did. status: opened (`run` is its record) | held (`cause`: a flag, a limit, capped, concurrent, busy;
    nothing started, the caller tries again later; `opened` with cause `resident`: the session stays open on a FIFO) |
    fed (a live resident took this wake as its next turn, `run` its record) | refused (`cause` caller: a supervisor may not wake one) |
    failed (the run did not start)."""
    status: str
    run: str = ""
    cause: str = ""
    reason: str = ""


class Supervision:
    """`home`: the state (GUILDERY_HOME); `cards` its journals, `sessions` its runs; `clock()` the aware now; `environ`: the
    caller's environment (GUILDERY_SESSION_ID names the session that calls, if any)."""

    def __init__(self, home: Path | str, store: StateStore, settings: Settings, cards: CardJournal, sessions: Sessions, *,
                 clock: Callable[[], datetime] | None = None, environ: Mapping[str, str] | None = None,
                 feed: Callable[..., bool] = agent_runner.feed):
        self._feed = feed   # (fifo, text) -> bool: a resident's next turn; a seam for the tests
        self._home, self._store, self._settings = Path(home), store, settings
        self._cards, self._sessions = cards, sessions
        self._clock = clock or (lambda: datetime.now(PARIS))
        self._environ = dict(environ or {})
        self._logs = Path(settings.get("LOGS") or Path(settings.get("RUNTIME") or self._home / "runtime") / "logs")

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None, *, supervised: bool = False,
                 clock: Callable[[], datetime] | None = None) -> "Supervision":
        """The service on the real adapters: guildery.conf of the tree `code_root`, its GUILDERY_HOME the state. A reader's
        Sessions by default (`supervised=False`, what `scan` needs); `supervised=True` for `wake`: the runs it starts settle
        themselves (they call back bin/guildery). `clock`: the aware now (the console's gateway passes its own)."""
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(code_root, env)
        state = Path(settings.get("GUILDERY_HOME") or code_root)
        return cls(state, StateStore(state), settings, CardJournal.for_tree(code_root, env),
                   Sessions.for_tree(code_root, env, supervised=supervised), clock=clock, environ=env)

    def scan(self, cards: Collection[str] | None = None) -> list[Scan]:
        """Every armed orchestrated card whose verdict is not close, classified, by card id; `cards` given, those of them only
        (the console's waits: a card's class depends on its own signals alone, so the same class as in the whole scan)."""
        now = self._clock()
        th = Thresholds.of(self._settings.number)
        live = {cid: j for cid, j in self._cards.journals().items() if j.mode == "orchestrated" and j.verdict != "close"
                and (cards is None or cid in cards)}
        if not live:
            return []
        runs: dict[str, Session] = {}
        for s in self._sessions.list(settle=False):   # newest first: the first of a role is its last run
            if s.role.startswith("card-"):
                runs.setdefault(s.role[len("card-"):], s)
        out = []
        for cid in sorted(live):
            sig = self._signals(cid, live[cid], runs.get(cid), now)
            out.append(Scan(supervision.classify(sig, th, now), sig, now, live[cid].context or "self"))
        return out

    # ------------------------------------------------------------------ wake

    def wake(self, instance: str, reason: str = "", brief: str = "", *, by: str = "tick", deliver: bool = False) -> Wake:
        """One turn of `instance` (tm-<board>-<n>: its session resumed, or fresh when the module's doc says so; boardmaster: a fresh
        session), on its role prompt (fresh) or the news alone (resumed) and the wake's brief, `brief`
        being the caller's « Cards in custody » body; an opened one is a `wake` line of the ledger by `by` (tick, a
        dispatcher, director). ValueError: not a supervisor's instance.

        `deliver`: the messages just posted to a task-master's inbox, shown to it now rather than at the tick's next pass (a
        minute at most): `reason` and `brief` are given here (`inbox (n)`, no card changed). Held, nothing started, with the cause:
        SUP_WAKE is not `on`, the instance is no live task-master, its inbox is empty; then every gate of a wake holds. A wake
        already running leaves the message for the next one (it is not among the files that wake showed, so the tick wakes the
        instance again once it ended)."""
        if not _INSTANCE.fullmatch(instance or "") or not supervise_caps.kind_of(instance):
            raise ValueError(f"not a supervisor to wake: {instance!r} (tm-<board>-<n> or boardmaster[-<board>])")
        if deliver:
            held = self._undeliverable(instance)
            if held is not None:
                return held
            reason, brief = f"inbox ({len(self._inbox(instance))})", NEWS
        who = supervisor_caller(self._home, self._environ, self._settings)
        if who and not who.startswith("dispatch-"):
            return Wake("refused", cause="caller", reason=f"{who}: a supervisor never wakes a supervisor (the tick, the Director or a dispatcher does)")
        now = self._clock()
        switches = Switches(self._home, self._settings)
        for flag in ("NO_IMPROVE", "PAUSE"):
            if switches.on(flag):
                return Wake("held", cause=flag, reason=switches.refusal(flag))
        with self._store.lock(self._home / WAKE_LOCK):   # the gate and the open at once: two callers never both pass it
            return self._gate_and_open(instance, reason, brief, by, now)

    def _gate_and_open(self, instance: str, reason: str, brief: str, by: str, now: datetime) -> Wake:
        runs = self._sessions.list()
        family = supervise_caps.family_of(instance)
        cap = supervise_caps.day_cap(family, self._settings.number)
        budget = self._settings.number("SUP_WAKE_USD", 1)
        spent = self._spent(family, runs, now)
        if spent + budget > cap:   # the wake's own budget counts, as an aside's does
            self._say_capped(family, spent, cap, now)
            return Wake("held", cause="capped", reason=f"{family}: {_usd(spent)}/{_usd(cap)} $ spent today, a wake costs up to "
                                                       f"{_usd(budget)} $ (supervisor-capped)")
        inbox = self._inbox(instance)
        wants = (_kind(instance) == "tm" and not brief.startswith(PM_HEADERS["tm"])
                 and (self._settings.get("SUP_RESIDENT") or "off").strip() == "on")
        if wants and (live := self._resident(instance, runs)):
            fed = self._feed_turn(live, instance, reason, brief, by, now, inbox, f"Budget today: {_usd(spent)}/{_usd(cap)} $")
            if fed is not None:
                return fed
            runs = self._sessions.list()   # the stale resident is stopped: open a fresh one
        running = [r for r in runs if r.running and limits.is_supervisor(r.role)]
        residents = [r for r in running if r.raw.get("resident")]
        one_shots = [r for r in running if not r.raw.get("resident")]   # a resident does not count in SUP_CONCURRENT
        if len(one_shots) >= self._settings.number("SUP_CONCURRENT", 2):
            return Wake("held", cause="concurrent", reason=f"{len(one_shots)} supervisor wake(s) running (SUP_CONCURRENT)")
        if any(r.role == instance for r in running):
            return Wake("held", cause="busy", reason=f"a wake of {instance} is running")
        resident = wants and len(residents) < self._settings.number("SUP_RESIDENT_MAX", 1)
        budget_line = f"Budget today: {_usd(spent)}/{_usd(cap)} $"
        prev = None if resident else self._resumable(instance, runs)   # a resident is a fresh process of its own; the others resume
        run = None
        if prev is not None:
            try:
                run = self._sessions.open(instance, self._prompt(instance, reason, brief, now, inbox, budget_line, resumed=True),
                                          budget_usd=budget, tools=WAKE_TOOLS, resume=prev.id)
            except SessionError as e:
                if e.code not in (1, 2):   # refused or busy: as a fresh start would be
                    return self._refused(e)
                # the resume did not start (its transcript is gone, its launch failed): the session is rotated, below
        if run is None:
            try:
                run = self._sessions.open(instance, self._prompt(instance, reason, brief, now, inbox, budget_line),
                                          budget_usd=cap if resident else budget, tools=WAKE_TOOLS,
                                          resident=str(self._home / RESIDENT.format(instance)) if resident else "")
            except SessionError as e:
                return self._refused(e)
        self._store.write(self._home / WAKES.format(instance),
                          {"run": run.id, "at": _iso(now), "reason": reason, "inbox": [p.name for p in inbox],
                           **({"turn": 1, "resident": True} if resident else {})})
        self.act(by, "wake", run=run.id, reason=reason, result=f"opened {instance}")
        return Wake("opened", run=run.id, cause="resident" if resident else "")

    def _resident(self, instance: str, runs: list[Session]) -> Session | None:
        """The running resident record of `instance`, if any."""
        return next((r for r in runs if r.running and r.role == instance and r.raw.get("resident")), None)

    def _feed_turn(self, live: Session, instance: str, reason: str, brief: str, by: str, now: datetime, inbox: list[Path],
                   budget: str) -> Wake | None:
        """The wake as the next turn of the live resident `live`: Wake("fed"), its shown inbox files in done/. The FIFO taking
        nothing: held `busy` while the resident is younger than RESIDENT_GRACE_S (its runner may not have made the FIFO yet);
        older, it is dead or wedged: stopped, and None (the caller opens a fresh one, nothing consumed)."""
        doc = self._store.read(self._home / WAKES.format(instance))
        doc = doc if isinstance(doc, dict) and doc.get("run") == live.id else {}
        opened = set(doc.get("inbox") or [])   # shown by the opening prompt already
        text = "\n".join(self._turn(instance, reason, brief, now, [p for p in inbox if p.name not in opened], budget)) + "\n"
        if not self._feed(str(self._home / RESIDENT.format(instance)), text):
            started = moment.parse(live.started_at) if live.started_at else None
            if started is None or (now - started).total_seconds() < RESIDENT_GRACE_S:
                return Wake("held", cause="busy", reason=f"the resident {instance} is starting: its FIFO takes nothing yet")
            self._sessions.stop(live.id)
            return None
        folder = self._home / INBOX.format(instance)
        for p in inbox:
            (folder / "done").mkdir(parents=True, exist_ok=True)
            p.replace(folder / "done" / p.name)
        turn = doc.get("turn") if isinstance(doc.get("turn"), int) else 1
        self._store.write(self._home / WAKES.format(instance),
                          {"run": live.id, "at": _iso(now), "reason": reason, "inbox": [], "turn": turn + 1, "resident": True})
        self.act(by, "wake", run=live.id, reason=reason, result=f"fed {instance}")
        return Wake("fed", run=live.id)

    @staticmethod
    def _refused(e: SessionError) -> Wake:
        if e.code == 3:
            return Wake("held", cause=e.cause or "refused", reason=e.reason)
        if e.code == 2:
            raise ValueError(e.reason) from e
        return Wake("failed", cause="launch", reason=e.reason)

    def _resumable(self, instance: str, runs: list[Session]) -> Session | None:
        """The run whose Claude session this wake continues: a task-master's last run when it ended `done` or `stopped` (not as
        hung: the wake file says `timed_out`), has a session and a transcript and left room in its context (SUP_TM_CTX_MAX_PCT). None: a fresh
        session (the module's doc). `runs` newest first."""
        if _kind(instance) != "tm":
            return None
        last = next((r for r in runs if r.role == instance), None)
        if last is None or last.status not in ("done", "stopped") or not last.session or not last.transcript:
            return None
        wf = self._store.read(self._home / WAKES.format(instance))
        if isinstance(wf, dict) and wf.get("timed_out") == last.id:
            return None
        limit = self._settings.number("SUP_TM_CTX_MAX_PCT", CTX_MAX_PCT)
        fill = context_pct(last.raw)
        if limit > 0 and fill is not None and fill >= limit:
            return None
        return last

    def _undeliverable(self, instance: str) -> Wake | None:
        """Why `wake(deliver=True)` starts nothing, None when it may: SUP_WAKE is not `on` (the tick is the only waker then), the
        instance is no live task-master, or its inbox is empty. ValueError: not a task-master's id."""
        if not _INSTANCE.fullmatch(instance or "") or _kind(instance) != "tm":
            raise ValueError(f"not a task-master: {instance!r} (tm-<board>-<n>)")
        if (self._settings.get("SUP_WAKE") or "off").strip() != "on":
            return Wake("held", cause="SUP_WAKE", reason="SUP_WAKE is not on: the tick wakes it")
        doc = self._store.read(self._home / TM_DIR / f"{instance}.json")
        if not isinstance(doc, dict) or doc.get("retired_at"):
            return Wake("held", cause="instance", reason=f"{instance} is no live task-master")
        if not self._inbox(instance):
            return Wake("held", cause="empty", reason=f"{instance}: nothing in its inbox")
        return None

    # ------------------------------------------------------------------ the action ledger

    def act(self, by: str, verb: str, *, card: str = "", run: str = "", episode: str = "", cost_usd: float | None = None,
            result: str, reason: str = "") -> dict:
        """One line {at, by, verb, card?, run?, episode?, reason?, cost_usd?, result} of actions.jsonl (the optional keys only when
        given; `reason`: why a wake was opened, 300 characters at most), under actions.lock: what the caps and the remedies read."""
        if not by or not verb or not result:
            raise ValueError("an act needs by, verb and result")
        if cost_usd is not None and not cost_usd >= 0:
            raise ValueError(f"invalid cost: {cost_usd}")
        line: dict = {"at": _iso(self._clock()), "by": by, "verb": verb}
        line.update({k: v for k, v in (("card", card), ("run", run), ("episode", episode), ("reason", reason[:300])) if v})
        if cost_usd is not None:
            line["cost_usd"] = cost_usd
        line["result"] = result
        with self._store.lock(self._home / SUP / "actions.lock"):
            self._store.append(self._home / ACTIONS, json.dumps(line, ensure_ascii=False) + "\n")
        return line

    # ------------------------------------------------------------------ inbox and outbox

    def post(self, role: str, text: str, *, sender: str) -> Path:
        """A message for `role`'s next wake: inbox/<role>/<stamp>.md, front matter `from` and `at`. The stamp orders them,
        two in the same instant included. A task-master with a live resident (SUP_RESIDENT on) takes it at once, as its next
        turn, when no flag holds and its family is under the day cap: the file goes to done/ (else it stays for the next wake).
        Lock order: wake.lock, then inbox.lock."""
        _role(role)
        if not _SENDER.fullmatch(sender or ""):
            raise ValueError(f"invalid sender: {sender!r}")
        if not text.strip():
            raise ValueError("empty message")
        if _kind(role) == "tm" and (self._settings.get("SUP_RESIDENT") or "off").strip() == "on":
            with self._store.lock(self._home / WAKE_LOCK):
                return self._post(role, text, sender, True)
        return self._post(role, text, sender, False)

    def _post(self, role: str, text: str, sender: str, feed: bool) -> Path:
        folder = self._home / INBOX.format(role)
        now = self._clock()
        with self._store.lock(self._home / SUP / "inbox.lock"):
            stamp = int(now.astimezone(timezone.utc).strftime("%Y%m%d%H%M%S")) * 10**9 + now.microsecond * 1000
            while (folder / f"{stamp}.md").exists():
                stamp += 1
            path = folder / f"{stamp}.md"
            self._store.write(path, f"---\nfrom: {sender}\nat: {_iso(now)}\n---\n{text.rstrip()}\n")
            if feed and (fed := self._feed_message(role, path, sender, now)):
                return fed
        return path

    def _feed_message(self, role: str, path: Path, sender: str, now: datetime) -> Path | None:
        """The message `path` as the next turn of `role`'s live resident: the file in done/ (its new place), None when it could
        not be fed (a flag, the day cap, no live resident, a FIFO that takes nothing): it stays in the inbox. Under wake.lock."""
        switches = Switches(self._home, self._settings)
        if any(switches.on(flag) for flag in ("NO_IMPROVE", "PAUSE")):
            return None
        runs = self._sessions.list(settle=False)   # a post is a writer of the inbox only: no record is settled here
        live = self._resident(role, runs)
        if live is None:
            return None
        family = supervise_caps.family_of(role)
        cap = self._settings.number("SUP_TM_DAY_USD", 0)
        if self._spent(family, runs, now) + self._settings.number("SUP_WAKE_USD", 1) > cap:
            return None
        if not self._feed(str(self._home / RESIDENT.format(role)), _inbox_text([path]) + "\n" + _END["tm"]):
            return None
        (path.parent / "done").mkdir(parents=True, exist_ok=True)
        moved = path.replace(path.parent / "done" / path.name)
        doc = self._store.read(self._home / WAKES.format(role))
        if isinstance(doc, dict) and doc.get("run") == live.id:
            turn = doc.get("turn") if isinstance(doc.get("turn"), int) else 1
            self._store.write(self._home / WAKES.format(role), {**doc, "turn": turn + 1})
        self.act(sender, "feed", run=live.id, result=f"fed {role}")
        return moved

    def settle(self, role: str) -> list[str]:
        """The inbox files `role`'s last wake showed, moved to inbox/<role>/done/ once that run ended `done` or `stopped` (what
        the tick takes as seen; a failed or lost one leaves them for the next wake); their names, [] when nothing moved. A
        stopped Board Master's escalations are not among them: the tick forwarded them to the governor first (_tick_escalate)."""
        _role(role)
        doc = self._store.read(self._home / WAKES.format(role))
        if not isinstance(doc, dict) or not doc.get("inbox") or doc.get("settled"):
            return []
        run = next((s for s in self._sessions.list() if s.id == doc.get("run")), None)
        if run is None or run.status not in ("done", "stopped"):
            return []
        folder = self._home / INBOX.format(role)
        moved = []
        for name in doc["inbox"]:
            src = folder / str(name)
            if src.name == name and src.is_file():
                (folder / "done").mkdir(parents=True, exist_ok=True)
                src.replace(folder / "done" / name)
                moved.append(name)
        self._store.write(self._home / WAKES.format(role), {**doc, "settled": True})
        return moved

    def reply(self, role: str, text: str, *, answering: bool = False) -> dict:
        """A supervisor's reply to the Director's messages: one line {at, role, text} of outbox/<role>.jsonl. `answering`: a
        task-master's `supervise reply`, allowed only after a message `from: director` (in its inbox or inbox/done/, by its front
        matter, never by a body) newer than the last line of its outbox; ValueError saying so otherwise."""
        _role(role)
        if not text.strip():
            raise ValueError("empty reply")
        if answering:
            asked = _director_asked(self._home / INBOX.format(role))
            last = max((t for d in _jsonl(self._home / OUTBOX.format(role)) if (t := moment.parse(str(d.get("at") or ""))) is not None),
                       default=None)
            if asked is None:
                raise ValueError("reply: the Director has sent you no message")
            if last is not None and asked <= last:
                raise ValueError("reply: you already answered the Director's last message")
        line = {"at": _iso(self._clock()), "role": role, "text": text.strip()}
        self._store.append(self._home / OUTBOX.format(role), json.dumps(line, ensure_ascii=False) + "\n")
        return line

    # ------------------------------------------------------------------ caps

    def _spent(self, family: str, runs: list[Session], now: datetime) -> float:
        """The family's spend of `now`'s Paris day: ended runs' cost, running ones' budget, the ledger's costs."""
        return supervise_caps.spent(family, ((r.role, r.started_at, run_usd(self._sessions, r)) for r in runs),
                                    _jsonl(self._home / ACTIONS), now=now, tz=PARIS)

    def _say_capped(self, family: str, spent: float, cap: float, now: datetime) -> None:
        """One incident.board supervisor-capped per family and Paris day (the day's events are read first)."""
        for e in self._events(now):
            if e.get("kind") == "incident.board" and e.get("cause") == "supervisor-capped" and e.get("family") == family:
                return
        self._store.log("incident.board", when=now, cause="supervisor-capped", family=family, board=family.partition("-")[2] or "self", spent=spent, cap=cap)

    def _inbox(self, role: str) -> list[Path]:
        folder = self._home / INBOX.format(role)
        return sorted(folder.glob("*.md")) if folder.is_dir() else []

    def _prompt(self, instance: str, reason: str, brief: str, now: datetime, inbox: list[Path], budget: str, *,
                resumed: bool = False) -> str:
        """The opening of a session: its role prompt, its memo and its verbs, then the wake's turn. `resumed`: the session goes on
        (its role prompt, memo and verbs are in its transcript): the wake's turn alone, behind a line that says so."""
        kind = _kind(instance)
        if resumed:
            turn = self._turn(instance, reason, brief, now, inbox, budget)
            return "\n".join([*turn[:2], "Your session goes on: the role prompt, your verbs and your caps above stand; this is what is new.",
                              *turn[2:]]) + "\n"
        role = _read(self._home / ROLE_PROMPTS[kind]) or _STUB_PROMPT.format(instance=instance)
        memo = quoted(_read(self._home / MEMO.format(instance))) or "(none yet)"   # quoted: never an inbox line (review 2 Q1)
        if supervise_caps.board_of(instance) != "self":
            role += "\n" + (_read(self._home / CONTEXT_PROMPT[kind]) or _STUB_CONTEXT[kind])
        parts = [role.rstrip("\n"), "", "## Memo (your previous sessions)", memo, "## Your verbs and caps", _VERBS[kind],
                 *self._turn(instance, reason, brief, now, inbox, budget)]
        return "\n".join(parts) + "\n"

    def _turn(self, instance: str, reason: str, brief: str, now: datetime, inbox: list[Path], budget: str) -> list[str]:
        """One wake's turn, what a resident is fed: the Wake header, the budget, the inbox, the brief and the closing line."""
        kind = _kind(instance)
        return [f"## Wake {instance} · {_iso(now)} · reason: {reason}", budget, "## Inbox", _inbox_text(inbox), *_body(kind, brief),
                _END_PM[kind] if brief.startswith(PM_HEADERS[kind]) else _END[kind]]

    def incidents(self, days: int = 7) -> list[Incident]:
        """The incident.* entries of the event log's last `days` Paris days (today's included), normalized, oldest first,
        one per episode (guildery.domain.incidents)."""
        since = self._clock() - timedelta(days=max(1, days) - 1)
        return incidents.dedup(i for e in self._events(since) if (i := incidents.normalize(e)) is not None)

    # ------------------------------------------------------------------ signals

    def _signals(self, cid: str, j, run: Session | None, now: datetime) -> Signals:
        try:
            entries = self._cards.thread(cid)
        except CardRefused:
            entries = []
        engine = self._store.read(self._home / ENGINE.format(cid))
        engine = engine if isinstance(engine, dict) else {}
        blocked = [e for e in entries if e.get("kind") == "blocked"]
        wait_since, wait_item = supervision.wait_of(entries) if j.awaiting else (None, "")
        started = moment.parse(run.started_at) if run and run.started_at else None
        activity, live_ids = self._activity(run, started)
        flight = self._in_flight(run, live_ids) if run and run.running else None
        refusal, land_since = self._land(cid)
        respawns = engine.get("respawns")
        return Signals(
            card=cid, journal=j, run_id=run.id if run else "", run_status=run.status if run else "", run_started_at=started,
            activity_at=activity, in_flight=flight, subagents_live=len(live_ids),
            respawns=respawns if isinstance(respawns, int) and not isinstance(respawns, bool) else 0,
            budget_said=engine.get("budget_said") is True, budget_run=bool(run is not None and run.budget_exceeded),
            landed=self._landed(cid, j.built_at),
            land_refusal=refusal, land_since=land_since, wait_since=wait_since, wait_item=wait_item,
            director_active=self._director_active(now, wait_since) if wait_since else False,
            held_since=moment.parse(engine["held_since"]) if engine.get("held_since") else None,
            held_why=engine["held_why"] if isinstance(engine.get("held_why"), str) else "",
            blocked_at=moment.parse(blocked[-1]["at"]) if blocked else None)

    def _subagent_dir(self, run: Session) -> Path | None:
        return Path(run.transcript).with_suffix("") / "subagents" if run.transcript else None

    def _activity(self, run: Session | None, started: datetime | None) -> tuple[datetime | None, list[str]]:
        """The latest mtime of the run's files, never before its start, and the tool_use ids of its live sub-agents."""
        if run is None:
            return None, []
        stamps = [_mtime(self._logs / f"{run.id}.jsonl")]
        live: list[str] = []
        if run.transcript:
            stamps.append(_mtime(Path(run.transcript)))
            d = self._subagent_dir(run)
            for f in _glob(d, "agent-*.jsonl"):
                stamps.append(_mtime(f))
            for f in _glob(d, "agent-*.meta.json"):
                meta = self._store.read(f)
                if isinstance(meta, dict) and meta.get("finished") is False:
                    live.append(str(meta.get("toolUseId") or f.name))
        stamps = [t for t in [*stamps, started] if t is not None]
        return (max(stamps) if stamps else None), live

    def _in_flight(self, run: Session, live_ids: list[str]):
        """The newest unanswered leaf call of the transcript and of the live sub-agents' files (their last 64 KB)."""
        if not run.transcript:
            return None
        files = [Path(run.transcript)]
        d = self._subagent_dir(run)
        for meta_file in _glob(d, "agent-*.meta.json"):
            meta = self._store.read(meta_file)
            if isinstance(meta, dict) and meta.get("finished") is False:
                files.append(meta_file.with_name(meta_file.name.removesuffix(".meta.json") + ".jsonl"))
        found = [c for f in files if (c := supervision.in_flight(_tail(f), live=live_ids)) is not None]
        return max(found, key=lambda c: c.since, default=None)

    def _land(self, cid: str) -> tuple[tuple[int, int] | None, datetime | None]:
        p = self._home / LAND.format(cid)
        try:
            text = p.read_text()
        except OSError:
            return None, None
        code, _head, tries = (text.split() + ["", "", ""])[:3]
        if not code.isdigit():
            return None, None
        return (int(code), int(tries) if tries.isdigit() else 0), _mtime(p)

    def _events(self, since: datetime):
        """The event log's objects of the Paris days from `since`'s on."""
        day = since.astimezone(PARIS).date().isoformat()
        for f in sorted((self._home / EVENTS).glob("*.jsonl")):
            if f.stem < day:
                continue
            try:
                text = f.read_text(errors="replace")
            except OSError:
                continue
            for line in text.splitlines():
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict):
                    yield e

    def _landed(self, cid: str, built_at: datetime | None) -> bool:
        if built_at is None:
            return False
        slug = f"improve-{cid}"
        for e in self._events(built_at):
            if e.get("kind") == "land.ok" and e.get("slug") == slug:
                t = moment.parse(e.get("ts")) if e.get("ts") else None
                if t is not None and t >= built_at:
                    return True
        return False

    def _director_active(self, now: datetime, since: datetime) -> bool:
        doc = self._store.read(self._home / PRESENCE)
        spans = presence.spans_of(self._events(since))
        return presence.director_active(now, doc if isinstance(doc, dict) else None, since, spans)


def proposals(home: Path | str) -> list[dict]:
    """The Board Master's proposals, memory/log/supervision/proposals.jsonl's lines that name a card, oldest first."""
    return [d for d in _jsonl(Path(home) / PROPOSALS) if isinstance(d.get("card"), str)]


def landed_cards(home: Path | str, cards: set[str], since: str = "") -> set[str]:
    """The cards among `cards` whose improve-<card> has a land.ok in the event log (memory/log/events/, the days from `since`,
    a Paris day YYYY-MM-DD, on)."""
    slugs = {f"improve-{c}": c for c in cards}
    out: set[str] = set()
    if not slugs:
        return out
    for f in _glob(Path(home) / EVENTS, "*.jsonl"):
        if f.stem < since:
            continue
        for e in _jsonl(f):
            if e.get("kind") == "land.ok" and e.get("slug") in slugs:
                out.add(slugs[e["slug"]])
    return out


def _role(role: str) -> None:
    if not _INSTANCE.fullmatch(role or "") or not supervise_caps.kind_of(role):
        raise ValueError(f"not a supervisor: {role!r} (tm-<board>-<n> or boardmaster[-<board>])")


def _body(kind: str, brief: str) -> list[str]:
    """The brief under its header: « ## Cards in custody » for a task-master; « ## The board » for the Board Master, unless its
    brief opens with that header already (it carries the acts' flag and the day's proposals on that line). A post-mortem wake's
    brief (SUP-17: « ## Retirement », « ## Post-mortem ») keeps its own opening."""
    text = brief.rstrip("\n")
    if text.startswith(PM_HEADERS[kind]):
        return [text]
    if kind == "boardmaster":
        return [text] if text.startswith(BOARD_HEADER) else [BOARD_HEADER, text or "(none)"]
    return ["## Cards in custody", text or "(none)"]


def _inbox_text(files: list[Path]) -> str:
    """Each message, oldest first: « - from <sender> · <at> » then its body, every line quoted (« > »): only that header line
    names a sender, a body that writes one stays inside its quote."""
    out = []
    for f in files:
        head, body = {}, _read(f)
        if body.startswith("---\n") and "\n---\n" in body[4:]:
            front, body = body[4:].split("\n---\n", 1)
            head = dict(l.split(": ", 1) for l in front.splitlines() if ": " in l)
        out.append(f"- from {head.get('from', '?')} · {head.get('at', '?')}\n{quoted(body)}")
    return "\n".join(out) or "(empty)"


def quoted(text: str) -> str:
    """`text` with every line behind « > » (« > » alone for an empty one): a body put into a prompt."""
    return "\n".join(f"> {l}" if l.strip() else ">" for l in text.rstrip().splitlines())


def _usd(x: float) -> str:
    return f"{round(x, 2):g}"


def _jsonl(p: Path):
    try:
        text = p.read_text(errors="replace")
    except OSError:
        return
    for line in text.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict):
            yield d


def _director_asked(folder: Path) -> datetime | None:
    """The `at` of the newest message from the Director (front matter `from: director`) among the inbox files and its done/."""
    newest = None
    for f in [*sorted(folder.glob("*.md")), *sorted((folder / "done").glob("*.md"))]:
        body = _read(f)
        if not (body.startswith("---\n") and "\n---\n" in body[4:]):
            continue
        head = dict(l.split(": ", 1) for l in body[4:].split("\n---\n", 1)[0].splitlines() if ": " in l)
        at = moment.parse(head.get("at", "")) if head.get("from") == "director" else None
        if at is not None and (newest is None or at > newest):
            newest = at
    return newest


def run_usd(sessions: Sessions, r: Session) -> float:
    """What a run counts for in a family's day: an ended one its cost, a running one its budget, except a running resident (its
    budget is the whole day cap), which counts at what its stream has cost so far."""
    if r.running and r.raw.get("resident"):
        try:
            return sessions.output(r.id, steps=0, settle=False).cost_usd or 0.0
        except SessionError:
            pass
    return (r.budget_usd if r.running else r.cost_usd) or 0.0


def context_pct(record: Mapping) -> int | None:
    """How full the context of a session record is, in %: context_tokens over context_window, None when either is unknown."""
    tokens, window = record.get("context_tokens"), record.get("context_window")
    if isinstance(tokens, bool) or isinstance(window, bool) or not isinstance(tokens, (int, float)) \
            or not isinstance(window, (int, float)) or window <= 0:
        return None
    return int(tokens * 100 // window)


def board_report(bm: str) -> str:
    """The file of a Board Master's report: runtime/supervision/board.json for boardmaster, board-<board>.json for the others."""
    return f"{SUP}/board.json" if bm == "boardmaster" else f"{SUP}/board-{supervise_caps.board_of(bm)}.json"


def _kind(instance: str) -> str:
    return "boardmaster" if supervise_caps.kind_of(instance) == "boardmaster" else "tm"


def _iso(t: datetime) -> str:
    return t.astimezone(PARIS).isoformat(timespec="seconds")


def _read(p: Path) -> str:
    try:
        return p.read_text(errors="replace")
    except OSError:
        return ""


def _mtime(p: Path) -> datetime | None:
    try:
        return datetime.fromtimestamp(p.stat().st_mtime, timezone.utc)
    except OSError:
        return None


def _glob(d: Path | None, pattern: str) -> list[Path]:
    if d is None:
        return []
    try:
        return sorted(d.glob(pattern))
    except OSError:
        return []


def _tail(p: Path, n: int = TAIL_BYTES) -> list[str]:
    """The last `n` bytes of `p` as lines (the first one, likely cut, is dropped when the file is longer); [] if unreadable."""
    try:
        with open(p, "rb") as fh:
            size = fh.seek(0, os.SEEK_END)
            fh.seek(max(0, size - n))
            data = fh.read()
    except OSError:
        return []
    lines = data.decode("utf-8", errors="replace").splitlines()
    return lines[1:] if size > n else lines
