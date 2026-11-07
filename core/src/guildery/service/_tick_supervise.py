"""_tick_supervise — the supervision of the orchestrated cards (step 3''' supervise, right after `cards`; private to `heartbeat`).

SUP-2 (design § 6, § 12). Each pass, every live orchestrated card is classified (Supervision.scan: its run's files, never a
journal line) and its episodes move (guildery.domain.episodes.step): one opens when the class enters an incident cause, and
when it closes the tick writes ONE incident.card v2 in the event log (memory/log/events/<day>.jsonl), its remedies the card's
lines of the action ledger runtime/supervision/actions.jsonl within the episode. Never one incident per tick.

  runtime/supervision/cards/<id>.json   {class, key, since, episodes: {<cause>: episode}, claimed}: the tick is its only
                                        writer, and writes it only when it changes; a card that closed, landed or left the scan
                                        has its episodes closed (outcome `closed`) and its file removed. `claimed`: the until of
                                        its last closed episode: the next one's remedies start after it (episodes.incident),
                                        so a ledger line is the remedy of one incident at most
  dedup                                 an episode already in the log (Supervision.incidents of the last 2 days) is not
                                        written again: a tick killed between the write and the state replays into nothing

SUP-11 (design § 7, § 8.4, § 12), in this order after the episodes:
  custody     Custody.settle: the cards from their arming assigned to a task-master instance, the ended ones released; an
              unreadable instance file set aside (its possible cards wait), said once in tick.log with its incident.board
  residents   a running resident is stopped (never timed_out) when SUP_RESIDENT or SUP_WAKE is not on, its instance is retired, its family
              is at the day cap, it began on another Paris day or is older than SUP_RESIDENT_MAX_H (default 8); also under
              NO_IMPROVE and PAUSE, before the step is skipped
  hung        a supervisor run (tm-*, boardmaster, dispatch-*) running for more than SUP_WAKE_MAX_MIN (default 15) is
              stopped, said once in tick.log, and its wake counted as failed (timed-out) by the liveness below (hung)
  liveness    each instance's last wake (runtime/supervision/wakes/<id>.json, whoever started it), once ended, counted once in
              its file runtime/supervision/tm/<id>.json (`wake`: digest, seen, flagged, run, status, counted, day; `pending`
              while it runs): done or stopped commits what it was shown; the 2nd failure in a row is one incident.board
              supervisor-failed and a message in the Board Master's inbox, then SUP_FAIL_BACKOFF_MIN of hold
  wakes       SUP_WAKE: off (default) nobody; dry a `supervise: would wake <id> (<reason>)` line in tick.log and the brief in
              runtime/supervision/briefs/<id>.md, taken as seen (said once per digest, an inbox included); on one
              Supervision.wake per instance whose cards changed into a class that needs judgment, or whose inbox holds a message
              (guildery.domain.taskmaster_wake.decide). A held wake (cap, limits, busy) says nothing and is tried again next pass.
SUP_RESIDENT: a task-master's wake may be a resident session (Supervision.wake): the tick does not count a running resident as a wake
in progress, so a change is fed to it (", k fed" on the step line) instead of waiting; what a resident was shown is taken as seen at
once (no `pending`), and its end is counted once like any wake's.
SUP-13: then the Board Master (guildery.service._tick_boardmaster, SUP_BM off|dry|on): its liveness and its wake, about hourly
when the board changed, at once for its inbox; the step line ends `, boardmaster <what>` unless SUP_BM is off.
SUP-17: last, the post-mortems (guildery.service._tick_postmortem, SUP_PM_TM / SUP_PM_BM off|det|llm): a retired instance's
report, the roll-ups; the step line ends `, postmortems <what>` when one was written, sealed or woken.

Skipped under --followup, while operating/NO_IMPROVE exists and while operating/PAUSE does. With no orchestrated card, the
episodes and custody are skipped, the supervisors' liveness and wakes still run once a wake was ever started (a file in
runtime/supervision/wakes/), the Board Master's inbox holds a message or a post-mortem waits: a wake ending after the last card
left is counted.
A dry run prints `act: log incident.card <id>` per incident and `act: wake <id> (<reason>)` per wake it would open, and writes nothing.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from guildery.domain import custody, episodes, limits, moment, supervise_caps, taskmaster_wake
from guildery.domain.supervision import Thresholds
from guildery.repository.state_store import PARIS
from guildery.service._tick_boardmaster import boardmaster
from guildery.service._tick_pass import Pass, Ports
from guildery.service._tick_postmortem import postmortems, waiting
from guildery.service.supervision import run_usd

STEP = "3''' supervise"
CARDS = "runtime/supervision/cards"
WAKES_DIR = "runtime/supervision/wakes"
WAKES = WAKES_DIR + "/{}.json"     # the last run of each supervisor, written by Supervision.wake (whoever calls it)
INBOX = "runtime/supervision/inbox/{}"
BRIEFS = "runtime/supervision/briefs/{}.md"     # SUP_WAKE=dry: the last brief a wake would have had, per instance
DEDUP_DAYS = 2


def supervise(p: Pass, x: Ports) -> None:
    if p.followup:
        return p.step(f"{STEP}: skipped (--followup)")
    for flag in ("NO_IMPROVE", "PAUSE"):
        if p.switches.on(flag):
            _stop_residents(p, x, flag=f"operating/{flag}")   # a flag holds every wake: a resident does not go on either
            return p.step(f"{STEP}: skipped (operating/{flag})")
    sup = x.supervision
    scans = {s.card_class.card: s for s in sup.scan()} if sup is not None else {}
    kept = {f.stem for f in _glob(p.home / CARDS)}
    idle = not scans and not kept
    if (idle and not _glob(p.home / WAKES_DIR) and not _waiting(p, x)
            and not any(_names(p.home / INBOX.format(supervise_caps.bm_of(b))) for b in supervise_caps.BM_BOARDS)):
        return p.step(f"{STEP}: no orchestrated card")
    now = p.clock()
    th = Thresholds.of(p.settings.number)
    seen = _Seen(p, sup)
    written = 0
    for cid in sorted(set(scans) | kept):
        try:
            written += _card(p, cid, scans.get(cid), th, now, seen)
        except Exception as e:   # one card never stops the others
            p.log(f"supervise: {cid} failed ({type(e).__name__}: {e})")
    if not idle and x.custody is not None and x.cards is not None:
        try:
            plan = x.custody.settle(x.cards.journals(), [s.card_class for s in scans.values()], dry=p.dry)
            if plan.faults:   # said once per distinct set (custody-refused.json), its incident.board custody-orphan logged
                p.log(f"supervise: custody: {'; '.join(plan.faults)} (set aside, not repaired; waiting: "
                      f"{', '.join(plan.orphans) or 'none'})")
        except Exception as e:   # custody never stops the step
            p.log(f"supervise: custody failed ({type(e).__name__}: {e})")
    try:
        _stop_residents(p, x, seen=seen)
    except Exception as e:   # the residents' limits never stop the step
        p.log(f"supervise: resident stops failed ({type(e).__name__}: {e})")
    try:
        hung(p, x, now)
    except Exception as e:   # the time limit never stops the step
        p.log(f"supervise: hung wakes failed ({type(e).__name__}: {e})")
    tail = _taskmasters(p, x, scans, now, seen)
    try:
        bm = boardmaster(p, x, scans, now, seen)
    except Exception as e:   # the Board Master never stops the step
        p.log(f"supervise: boardmaster failed ({type(e).__name__}: {e})")
        bm = ""
    try:
        pm = postmortems(p, x, now)
    except Exception as e:   # the post-mortems never stop the step
        p.log(f"supervise: postmortems failed ({type(e).__name__}: {e})")
        pm = ""
    p.step(f"{STEP}: {len(scans)} orchestrated card(s), {written} incident(s), {tail}" + (f", {bm}" if bm else "")
           + (f", {pm}" if pm else ""))


def _waiting(p: Pass, x: Ports) -> bool:
    try:
        return waiting(p, x)
    except Exception as e:   # unreadable: the idle step stays idle, said
        p.log(f"supervise: postmortems unreadable ({type(e).__name__}: {e})")
        return False


def _mode(p: Pass) -> str:
    """SUP_WAKE: off (default, and any unknown word), dry or on."""
    m = (p.settings.get("SUP_WAKE") or "off").strip()
    return m if m in ("off", "dry", "on") else "off"


class _Runs:
    """The session records, read once (as they stand: the tick's reconcile settled them) and only if a wake file names one."""

    def __init__(self, x: Ports):
        self._x, self._by_id = x, None

    def get(self, run: str):
        if self._by_id is None:
            self._by_id = {s.id: s for s in self._x.sessions.list(settle=False)}
        return self._by_id.get(run)


def _taskmasters(p: Pass, x: Ports, scans: dict, now: datetime, seen: "_Seen") -> str:
    """The task-masters of this pass: first the liveness of every instance's last wake (whatever SUP_WAKE: a wake a person or a
    cron started is counted too), then, unless SUP_WAKE is off, taskmaster_wake.decide for each live instance and (on) one
    Supervision.wake or (dry) a `would wake` line and its brief in runtime/supervision/briefs/. The step line's tail."""
    mode = _mode(p)
    if x.custody is None or x.supervision is None:
        return f"wake {mode}"
    tally = {"woken": 0, "held": 0, "would": 0, "fed": 0}
    runs = _Runs(x)
    running: dict[str, bool] = {}
    for pass_ in ("liveness", "wake"):
        try:
            instances = x.custody.registry().instances   # read again after the liveness: it counts failures and commits
        except Exception as e:
            p.log(f"supervise: custody unreadable ({type(e).__name__}: {e})")
            return f"wake {mode}"
        for inst in instances:
            try:
                if pass_ == "liveness":
                    running[inst.id] = _liveness(p, x, inst, runs, now)
                elif inst.retired_at is None and mode != "off":
                    _wake(p, x, inst, running.get(inst.id, False), scans, now, seen, mode, tally)
            except Exception as e:   # one instance never stops the others
                p.log(f"supervise: {inst.id} failed ({type(e).__name__}: {e})")
    if mode != "on":
        return f"wake {mode}" + (f", {tally['would']} would wake" if mode == "dry" else "")
    return f"{tally['woken']} woken, {tally['held']} held" + (f", {tally['fed']} fed" if tally["fed"] else "")


def _liveness(p: Pass, x: Ports, inst, runs: _Runs, now: datetime) -> bool:
    """The last wake of `inst` (runtime/supervision/wakes/<id>.json, whoever started it): True while it runs. Once it ended and
    was not counted yet: Custody.wake_ended (a budget_exceeded run is over-budget), what it was shown committed if it ended
    done or stopped (failed, lost, over-budget: the same change is tried again), its inbox settled, its cost added to the day
    (display only: the cap reads the records). The 2nd failure in a row: one incident.board supervisor-failed and a message
    to the Board Master. A dry run counts nothing."""
    wf = p.store.read(p.home / WAKES.format(inst.id))
    run_id = wf.get("run") if isinstance(wf, dict) else None
    rec = runs.get(run_id) if isinstance(run_id, str) and run_id else None
    if rec is None:
        return False
    if rec.running:
        return not rec.raw.get("resident")   # a resident is no wake in progress: the next change is fed to it, its end counted later
    doc = inst.extra.get("wake")
    doc = dict(doc) if isinstance(doc, dict) else {}
    if p.dry or (doc.get("run") == run_id and doc.get("counted")):
        return False
    status = custody.ended_as(rec.status, over_budget=rec.budget_exceeded, timed_out=wf.get("timed_out") == run_id)
    pending = doc.pop("pending", None) if doc.get("run") == run_id else None
    doc.pop("pending", None)
    if status in ("done", "stopped") and isinstance(pending, dict):
        doc.update({k: pending[k] for k in ("digest", "seen", "flagged") if k in pending})
    day = _day(doc, now)
    day["cost_usd"] = round(day["cost_usd"] + (rec.cost_usd or 0.0), 4)
    # the count and its `counted` mark in one write; the 2nd failure said before the inbox is settled (settle may raise)
    failures = x.custody.wake_ended(inst.id, run_id, status, wake={**doc, "run": run_id, "status": status, "counted": True,
                                                                   "day": day})
    if status in custody.FAIL_STATUSES and failures == taskmaster_wake.FAILURES:
        _say_failed(p, x, inst, run_id, status, failures, now)
    x.supervision.settle(inst.id)
    return False


def _stop_residents(p: Pass, x: Ports, *, flag: str = "", seen: "_Seen | None" = None) -> None:
    """Every running resident (a task-master's session kept open on its FIFO) that must not go on is stopped (Sessions.stop) and
    said once in tick.log, never marked timed_out (its liveness counts it as a plain stop): with `flag` (NO_IMPROVE or PAUSE,
    without a pass of the step) all of them; else the ones whose SUP_RESIDENT or SUP_WAKE is not on, whose instance is retired,
    whose family is at its day cap (run_usd), that began on another Paris day, or older than SUP_RESIDENT_MAX_H (default 8).
    A dry run says `act: stop <run> (<role>, <why>)` and stops nothing."""
    if x.sessions is None:
        return
    runs = x.sessions.list(settle=False)
    residents = [r for r in runs if r.running and r.raw.get("resident") and limits.is_supervisor(r.role)]
    if not residents:
        return
    now = p.clock()
    retired: set[str] = set()
    if not flag and x.custody is not None:
        try:
            retired = {i.id for i in x.custody.registry().instances if i.retired_at is not None}
        except Exception:
            pass
    max_h = p.settings.number("SUP_RESIDENT_MAX_H", 8)
    today = now.astimezone(PARIS).date()
    for r in residents:
        why = flag
        if not why and ((p.settings.get("SUP_RESIDENT") or "off").strip() != "on"):
            why = "SUP_RESIDENT is off"
        elif not why and _mode(p) != "on":
            why = "SUP_WAKE is not on"
        elif not why and r.role in retired:
            why = "the instance is retired"
        elif not why:
            started = moment.parse(r.started_at) if r.started_at else None
            if started is not None and started.astimezone(PARIS).date() != today:
                why = "a new Paris day"
            elif started is not None and max_h > 0 and (now - started).total_seconds() > max_h * 3600:
                why = f"older than SUP_RESIDENT_MAX_H {max_h:g}"
            elif seen is not None and _at_cap(p, r.role, runs, x, seen, now):
                why = "the family is at its day cap"
        if not why:
            continue
        if p.dry:
            p.act("stop", r.id, f"({r.role}, {why})")
            continue
        x.sessions.stop(r.id)
        p.log(f"supervise: resident {r.id} of {r.role} stopped ({why})")


def _at_cap(p: Pass, role: str, runs: list, x: Ports, seen: "_Seen", now: datetime) -> bool:
    """Whether the day's spend of `role`'s family (the records at run_usd, the ledger's costs) has reached its cap."""
    family = supervise_caps.family_of(role)
    cap = supervise_caps.day_cap(family, p.settings.number)
    spent = supervise_caps.spent(family, ((r.role, r.started_at, run_usd(x.sessions, r)) for r in runs), seen.actions(), now=now, tz=PARIS)
    return spent >= cap


def hung(p: Pass, x: Ports, now: datetime) -> None:
    """Every supervisor run (limits.is_supervisor: tm-*, boardmaster, dispatch-*) running for more than SUP_WAKE_MAX_MIN,
    whoever started it, is stopped (Sessions.stop) and said once in tick.log; a wake's file (wakes/<role>.json naming that run)
    gets `timed_out` first, so its liveness counts it as a failed wake (custody.TIMED_OUT), never as a deliberate stop. A hung
    wake no longer holds its instance nor a SUP_CONCURRENT seat for ever. A resident is left out (_stop_residents). A dry run says `act: stop <run>` and stops nothing."""
    limit = p.settings.number("SUP_WAKE_MAX_MIN", 15)
    if limit <= 0 or x.sessions is None:
        return
    for r in x.sessions.list(settle=False):
        started = moment.parse(r.started_at) if r.running and limits.is_supervisor(r.role) and not r.raw.get("resident") else None
        age = (now - started).total_seconds() if started is not None else 0
        if age <= limit * 60:
            continue
        if p.dry:
            p.act("stop", r.id, f"({r.role}, {int(age // 60)} min)")
            continue
        wf = p.store.read(p.home / WAKES.format(r.role))
        if isinstance(wf, dict) and wf.get("run") == r.id:
            p.write(p.home / WAKES.format(r.role), {**wf, "timed_out": r.id})
        x.sessions.stop(r.id)
        p.log(f"supervise: wake {r.id} of {r.role} stopped after {int(age // 60)} min (SUP_WAKE_MAX_MIN {limit:g})")


def _say_failed(p: Pass, x: Ports, inst, run: str, status: str, failures: int, now: datetime) -> None:
    """The instance just failed twice in a row: one incident.board (of its board), and its board's Board Master told (it may reassign its cards)."""
    p.store.log("incident.board", when=now, cause="supervisor-failed", instance=inst.id, board=inst.board, failures=failures, run=run,
                status=status)
    if inst.board not in supervise_caps.BM_BOARDS:   # no Board Master to tell
        return
    cards = ", ".join(s.card for s in inst.slots if s.ended_at is None) or "none"
    x.supervision.post(supervise_caps.bm_of(inst.board), f"{inst.id}: {failures} wakes failed in a row (the last: run {run or '-'}, {status}). "
                                      f"Its cards: {cards}. It is held {p.settings.number('SUP_FAIL_BACKOFF_MIN', 60):g} min, "
                                      f"then tried once more; `supervise reassign <card> --to new` moves a card to a fresh one.",
                       sender="tick")


def _wake(p: Pass, x: Ports, inst, running: bool, scans: dict, now: datetime, seen: "_Seen", mode: str, tally: dict) -> None:
    cards = [s.card for s in inst.slots if s.ended_at is None]
    classes = [scans[c].card_class for c in cards if c in scans]
    inbox = _names(p.home / INBOX.format(inst.id))
    doc = inst.extra.get("wake")
    doc = dict(doc) if isinstance(doc, dict) else {}
    state = taskmaster_wake.state_of(doc, running=running)
    d = taskmaster_wake.decide(state, classes, inbox, failures=inst.failures, last_failure_at=inst.last_failure_at, now=now,
                               backoff_s=p.settings.number("SUP_FAIL_BACKOFF_MIN", 60) * 60)
    if d.held:
        tally["held"] += 1
        return
    commit = {"digest": d.digest, "seen": dict(d.seen), "flagged": list(d.flagged)}
    if d.save:
        if not p.dry:
            x.custody.mark(inst.id, {**doc, **commit})
        return
    if not d.wake:
        return
    if mode == "dry" and d.digest == state.digest:   # already said (the inbox names are in the digest): no loop on an inbox
        return
    if p.dry:
        tally["would"] += 1
        return p.act("wake", inst.id, f"({d.reason})")
    tails = {c.card: _thread(x, c.card) for c in classes if state.seen.get(c.card) != taskmaster_wake.mark_of(c)}
    text = taskmaster_wake.brief(classes, state.seen, {c.card: scans[c.card].signals for c in classes}, tails, seen.actions(), now)
    if mode == "dry":   # said and kept for the Director to read, what was shown taken as seen: the next pass says nothing
        tally["would"] += 1
        p.log(f"supervise: would wake {inst.id} ({d.reason})")
        p.write(p.home / BRIEFS.format(inst.id), f"## Wake {inst.id} · {_iso(now)} · reason: {d.reason}\n## Cards in custody\n{text}")
        x.custody.mark(inst.id, {**doc, **commit})
        return
    w = x.supervision.wake(inst.id, d.reason, text)
    if w.status == "fed":   # a live resident took the change as a turn: seen at once, the resident's run stays the doc's
        tally["fed"] += 1
        day = _day(doc, now)
        day["wakes"] += 1
        x.custody.mark(inst.id, {**doc, **commit, "day": day})
    elif w.status == "opened":
        tally["woken"] += 1
        day = _day(doc, now)
        day["wakes"] += 1
        resident = w.cause == "resident"   # nothing to wait for: what it was shown is seen at once, no pending
        x.custody.mark(inst.id, {**doc, **(commit if resident else {"pending": commit}), "run": w.run, "at": _iso(now),
                                 "status": "running", "counted": False, "day": day})
    elif w.status == "held":   # capped (its one incident a day is wake()'s), busy, a limit: tried again next pass, nothing said
        tally["held"] += 1
    elif w.status == "failed":
        failures = x.custody.wake_ended(inst.id, "", "failed")
        p.log(f"supervise: wake of {inst.id} failed ({w.reason})")
        if failures == taskmaster_wake.FAILURES:
            _say_failed(p, x, inst, "", "failed", failures, now)
    else:
        p.log(f"supervise: wake of {inst.id} {w.status} ({w.reason})")


def _day(doc: dict, now: datetime) -> dict:
    """The wake document's Paris day {date, wakes, cost_usd}, a new one when the day changed."""
    date = now.astimezone(PARIS).date().isoformat()
    day = doc.get("day")
    if isinstance(day, dict) and day.get("date") == date:
        return {"date": date, "wakes": int(day.get("wakes") or 0), "cost_usd": float(day.get("cost_usd") or 0.0)}
    return {"date": date, "wakes": 0, "cost_usd": 0.0}


def _thread(x: Ports, cid: str) -> list[dict]:
    try:
        return x.cards.thread(cid)
    except Exception:
        return []


def _names(d: Path) -> list[str]:
    try:
        return sorted(f.name for f in d.glob("*.md"))
    except OSError:
        return []


def _iso(t: datetime) -> str:
    return t.astimezone(PARIS).isoformat(timespec="seconds")


class _Seen:
    """What the closing episodes need, read once and only if one closes: the action ledger, the episodes already logged."""

    def __init__(self, p: Pass, sup):
        self._p, self._sup = p, sup
        self._actions: list[dict] | None = None
        self._logged: set[str] | None = None

    def actions(self) -> list[dict]:
        if self._actions is None:
            self._actions = []
            try:
                text = (self._p.home / episodes.ACTIONS).read_text(errors="replace")
            except OSError:
                text = ""
            for line in text.splitlines():
                try:
                    a = json.loads(line)
                except ValueError:
                    continue
                if isinstance(a, dict):
                    self._actions.append(a)
        return self._actions

    def logged(self) -> set[str]:
        if self._logged is None:
            self._logged = {i.episode for i in self._sup.incidents(DEDUP_DAYS) if i.episode} if self._sup is not None else set()
        return self._logged


def _card(p: Pass, cid: str, scan, th: Thresholds, now, seen: _Seen) -> int:
    """One card's episodes moved, its incidents written, its state kept: the number of incidents written."""
    path = p.home / CARDS / f"{cid}.json"
    prev = p.store.read(path)
    prev = prev if isinstance(prev, dict) else {}
    c, sig = (scan.card_class, scan.signals) if scan is not None else (None, None)
    open_, ended = episodes.step(episodes.load(prev.get("episodes")), c, sig, th, now)
    claimed = moment.parse(prev.get("claimed")) if isinstance(prev.get("claimed"), str) else None
    n = 0
    for e in sorted(ended, key=lambda e: e.episode.since):
        doc = episodes.incident(e, seen.actions(), after=claimed)
        claimed = e.until if claimed is None else max(claimed, e.until)
        if doc["episode"] in seen.logged():
            continue
        seen.logged().add(doc["episode"])
        if p.dry:
            p.act("log", "incident.card", cid)
        else:
            p.store.log("incident.card", when=now, **doc)
        n += 1
    if c is None or c.cls == "closed":
        if path.exists():
            p.remove(path)
        return n
    state = {"class": c.cls, "key": c.key, "since": c.since.isoformat() if c.since else None, "episodes": episodes.dump(open_),
             **({"claimed": claimed.isoformat()} if claimed is not None else {})}
    if state != prev:
        p.write(path, state)
    return n


def _glob(d: Path) -> list[Path]:
    try:
        return sorted(d.glob("*.json"))
    except OSError:
        return []
