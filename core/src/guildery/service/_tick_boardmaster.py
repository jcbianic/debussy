"""_tick_boardmaster — the Board Master's wake in step 3''' supervise (SUP-13, design § 11, § 12; private to `_tick_supervise`).

After the task-masters, each pass, for each Board Master of BM_BOARDS (boardmaster holds the self board, boardmaster-inklyne the Inklyne
board: the cards, task-masters and incidents of another board are left out; <bm> below is its role, each has its own files):
  liveness    the Board Master's last wake (runtime/supervision/wakes/<bm>.json, whoever started it, whatever SUP_BM),
              once ended, counted once: done or stopped commits its pending digest, settles its inbox
              (Supervision.settle; stopped hands the escalations it listed to the governor first, _tick_escalate.hand_over) and clears runtime/supervision/<bm>-down.json; failed, lost or over-budget counts one
              failure (the same change is tried again at the next pass); the 2nd in a row is one incident.board
              supervisor-failed (instance <bm>, board its own) and <bm>-down.json {since, failures, run, status}, then
              SUP_FAIL_BACKOFF_MIN of hold. Nothing is posted to its own inbox. Its cost is added to the day (display only).
  wake        SUP_BM: off (default) nobody; dry a `supervise: would wake <bm> (<reason>)` line in tick.log and the brief in
              runtime/supervision/briefs/<bm>.md, taken as judged (said once per digest, an inbox included); on one
              Supervision.wake when guildery.domain.boardmaster_wake.decide says so (the board changed and the last wake is
              SUP_BM_EVERY_MIN old, or its inbox holds a message). A wake held by Supervision.wake's gate (NO_IMPROVE, PAUSE,
              the day's cap, SUP_CONCURRENT, busy) saves nothing and is tried again next pass.
  postmortem  (boardmaster only: the roll-up is not a board's) SUP-17, ahead of the digest's decision: under SUP_BM=on and SUP_PM_BM=llm, the oldest roll-up waiting at `facts`
              (guildery.service._tick_postmortem) gets one wake (reason postmortem, its brief `## Post-mortem`: the roll-up and
              the verb `supervise postmortem`) while it has tries left; its end is counted by the liveness above.

  runtime/supervision/<bm>.json   {digest, at, run, status, counted, pending: {digest}, failures, last_failure_at,
                                         day: {date, wakes, cost_usd}, incidents_error}: the tick is its only writer
  runtime/supervision/<bm>-down.json   {since, failures, run, status}: the console's « Board Master en panne »
The step line's tail names each Board Master but a non-self one that is idle. A dry run (--dry-run) prints `act: wake <bm> (<reason>)`
and writes nothing.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from guildery.domain import boardmaster_wake, custody, episodes, moment, supervise_caps
from guildery.domain.custody import Registry
from guildery.repository.state_store import PARIS
from guildery.service import _tick_escalate, supervision
from guildery.service import _tick_postmortem
from guildery.service._tick_pass import Pass, Ports

BM = "boardmaster"
STATE = "runtime/supervision/{}.json"
WAKE = "runtime/supervision/wakes/{}.json"
DOWN = "runtime/supervision/{}-down.json"
INBOX = "runtime/supervision/inbox/{}"
BRIEF = "runtime/supervision/briefs/{}.md"
CARDS = "runtime/supervision/cards"
MEMO = "memory/log/supervision/{}.md"


def _mode(p: Pass) -> str:
    """SUP_BM: off (default, and any unknown word), dry or on."""
    m = (p.settings.get("SUP_BM") or "off").strip()
    return m if m in ("off", "dry", "on") else "off"


def boardmaster(p: Pass, x: Ports, scans: dict, now: datetime, seen) -> str:
    """The Board Masters of this pass, each its liveness, then (SUP_BM dry or on) its wake. The step line's tail, "" when off."""
    tails = [(bm, _one(p, x, bm, supervise_caps.board_of(bm), scans, now, seen)) for bm in map(supervise_caps.bm_of, supervise_caps.BM_BOARDS)]
    return ", ".join(t for bm, t in tails if t and (bm == BM or not t.endswith(" idle")))


def _one(p: Pass, x: Ports, bm: str, board: str, scans: dict, now: datetime, seen) -> str:
    """The Board Master `bm` of `board`: the module's doc."""
    mode = _mode(p)
    if x.supervision is None:
        return ""
    doc = p.store.read(p.home / STATE.format(bm))
    doc = dict(doc) if isinstance(doc, dict) else {}
    running = _liveness(p, x, bm, board, doc, now)
    if mode == "off":
        return ""
    if bm == BM and mode == "on" and not running and (said := _postmortem(p, x, doc, now)):
        return said
    scans = {cid: s for cid, s in scans.items() if s.board == board}   # a Board Master holds its own board only
    live = {cid: s for cid, s in scans.items() if s.card_class.cls != "closed"}
    rows = sorted((cid, s.card_class.cls) for cid, s in live.items())
    inbox = _names(p, bm)
    incidents = _incidents(p, x, doc, bm, board)
    last = next((i.episode for i in reversed(incidents) if i.episode), "")
    recent = any(i.at is not None and i.at >= now - timedelta(hours=24) for i in incidents)
    registry = _registry(x, board)
    held_s = p.settings.number("SUP_HELD_MIN", 60) * 60
    held = [cid for cid, s in scans.items() if s.card_class.cls == "held" and s.card_class.since is not None
            and (now - s.card_class.since).total_seconds() >= held_s]
    digest = boardmaster_wake.board_digest(rows, last, registry, inbox, held)
    d = boardmaster_wake.decide(boardmaster_wake.state_of(doc), digest, inbox, active=bool(rows) or recent, running=running,
                                failures=int(doc.get("failures") or 0), last_failure_at=_at(doc.get("last_failure_at")), now=now,
                                every_s=p.settings.number("SUP_BM_EVERY_MIN", 60) * 60,
                                backoff_s=p.settings.number("SUP_FAIL_BACKOFF_MIN", 60) * 60, what=boardmaster_wake.headline(rows))
    if d.held:
        return f"{bm} held ({d.held})"
    if not d.wake:
        return f"{bm} running" if running else f"{bm} idle"
    if mode == "dry" and d.digest == doc.get("digest"):   # already said (the inbox names are in the digest): no loop on an inbox
        return f"{bm} idle"
    if p.dry:
        p.act("wake", bm, f"({d.reason})")
        return f"{bm} would wake" if mode == "dry" else f"{bm} woken"
    text = _brief(p, x, bm, board, scans, [boardmaster_wake.Row(cid, s.card_class.cls, s.card_class.since, episodes.step_id(s.signals, now),
                                              s.card_class.judgment, s.signals.held_why) for cid, s in sorted(live.items())],
                  incidents, now, seen)
    if mode == "dry":   # said and kept for the Director to read, taken as judged: the next change waits the interval
        p.log(f"supervise: would wake {bm} ({d.reason})")
        p.write(p.home / BRIEF.format(bm), f"## Wake {bm} · {_iso(now)} · reason: {d.reason}\n{text}")
        p.write(p.home / STATE.format(bm), {**doc, "digest": d.digest, "at": _iso(now)})
        return f"{bm} would wake"
    w = x.supervision.wake(bm, d.reason, text)
    if w.status == "opened":
        day = _day(doc, now)
        day["wakes"] += 1
        p.write(p.home / STATE.format(bm), {**doc, "pending": {"digest": d.digest}, "run": w.run, "at": _iso(now), "status": "running",
                                            "counted": False, "day": day})
        return f"{bm} woken"
    if w.status == "held":
        return f"{bm} held ({w.cause})"
    if w.status == "failed":
        _failed_launch(p, doc, w.reason, now, bm, board)
        return f"{bm} failed"
    p.log(f"supervise: wake of {bm} {w.status} ({w.reason})")
    return f"{bm} {w.status}"


POSTMORTEM = """## Post-mortem
The roll-up {id} of the task-masters' post-mortems {covers} waits for your judgment; its facts are below
(memory/log/supervision/postmortems/{id}.md). Judge it in ONE call:
bin/guildery supervise postmortem -- '<json>'
<json> = {{"worked": [{{"text": "...", "evidence": ["tm-self-1"]}}], "worked_less": [...], "lessons": [...],
 "suggestions": [{{"text": "...", "cause": "<an incident cause or other>", "evidence": ["..."], "expected_effect": "..."}}],
 "proposals_review": [{{"card": "<one of its proposals>", "text": "did it work?"}}]}}
At most 5 items per list, 300 characters a text. Evidence: ids of this roll-up (the reports it covers, its recurring themes, its
suggestions' evidence, its proposals' cards); any other id is dropped. A suggestion is a lead: `propose` still needs its incident
episodes.
"""


def _postmortem(p: Pass, x: Ports, doc: dict, now: datetime) -> str:
    """SUP_PM_BM=llm: one wake on the oldest roll-up waiting at `facts` that has tries left (the module's doc); the step line's
    tail when one was opened or held, "" when there is none (the digest's decision goes on)."""
    if _tick_postmortem.mode(p, "SUP_PM_BM") != "llm" or not (p.home / _tick_postmortem.DIR).is_dir():
        return ""
    if int(doc.get("failures") or 0) >= boardmaster_wake.FAILURES:
        last = _at(doc.get("last_failure_at"))
        if last is not None and (now - last).total_seconds() < p.settings.number("SUP_FAIL_BACKOFF_MIN", 60) * 60:
            return ""
    pm = _tick_postmortem.service(p, x)
    waiting = sorted((d for d in pm.list(kind="bm") if d.get("status") == "facts"), key=lambda d: str(d.get("facts_at") or ""))
    report = next((d for d in waiting if not _tick_postmortem.judge_or_seal(p, x, d, now)), None)
    if report is None:
        return ""
    if p.dry:
        p.act("wake", BM, "(postmortem)")
        return f"boardmaster woken (postmortem {report['id']})"
    got = pm.get(report["id"]) or {}
    brief = POSTMORTEM.format(id=report["id"], covers=", ".join(report.get("covers") or [])) + "\n" + (got.get("md") or "")
    w = x.supervision.wake(BM, "postmortem", brief)
    if w.status == "opened":
        _tick_postmortem.count_wake(p, report["id"], w.run, now)
        day = _day(doc, now)
        day["wakes"] += 1
        p.write(p.home / STATE.format(BM), {**doc, "run": w.run, "at": _iso(now), "status": "running", "counted": False, "day": day})
        return f"boardmaster woken (postmortem {report['id']})"
    if w.status == "failed":
        _tick_postmortem.count_wake(p, report["id"], "", now)
        _failed_launch(p, doc, w.reason, now, BM, "self")
        return "boardmaster failed"
    return f"boardmaster held ({w.cause})"


def _liveness(p: Pass, x: Ports, bm: str, board: str, doc: dict, now: datetime) -> bool:
    """The Board Master `bm`'s last wake (wakes/<bm>.json's run, whoever started it): True while it runs. Once it ended and was
    not counted yet: counted (the module's doc), `doc` updated in place and written. A dry run counts nothing."""
    wf = p.store.read(p.home / WAKE.format(bm))
    run_id = wf.get("run") if isinstance(wf, dict) else None
    if not isinstance(run_id, str) or not run_id:
        return False
    rec = next((s for s in x.sessions.list(settle=False) if s.id == run_id), None)
    if rec is None:
        return False
    if rec.running:
        return True
    if p.dry or (doc.get("run") == run_id and doc.get("counted")):
        return False
    status = custody.ended_as(rec.status, over_budget=rec.budget_exceeded, timed_out=wf.get("timed_out") == run_id)
    pending = doc.pop("pending", None) if doc.get("run") == run_id else None
    doc.pop("pending", None)
    if status in ("done", "stopped"):
        if isinstance(pending, dict) and isinstance(pending.get("digest"), str):
            doc["digest"] = pending["digest"]
        doc["failures"] = 0
        if (p.home / DOWN.format(bm)).exists():
            p.remove(p.home / DOWN.format(bm))
    elif status in custody.FAIL_STATUSES:
        doc["failures"], doc["last_failure_at"] = int(doc.get("failures") or 0) + 1, _iso(now)
    day = _day(doc, now)
    day["cost_usd"] = round(day["cost_usd"] + (rec.cost_usd or 0.0), 4)
    doc.update({"run": run_id, "status": status, "counted": True, "day": day})
    p.write(p.home / STATE.format(bm), doc)
    if status in custody.FAIL_STATUSES and doc["failures"] == boardmaster_wake.FAILURES:
        _say_failed(p, doc, run_id, status, now, bm, board)   # said before the inbox is settled: settle may raise
    if status == "stopped" and isinstance(wf.get("inbox"), list) and not wf.get("settled"):
        _tick_escalate.hand_over(p, wf["inbox"], bm)   # stopped: its escalations go to the governor, settle moves the rest
    x.supervision.settle(bm)
    return False


def _failed_launch(p: Pass, doc: dict, reason: str, now: datetime, bm: str, board: str) -> None:
    """The wake did not start: one failure, counted like a failed run."""
    p.log(f"supervise: wake of {bm} failed ({reason})")
    doc["failures"], doc["last_failure_at"] = int(doc.get("failures") or 0) + 1, _iso(now)
    p.write(p.home / STATE.format(bm), doc)
    if doc["failures"] == boardmaster_wake.FAILURES:
        _say_failed(p, doc, "", "failed", now, bm, board)


def _say_failed(p: Pass, doc: dict, run: str, status: str, now: datetime, bm: str, board: str) -> None:
    """The Board Master just failed twice in a row: one incident.board and the console's flag (nobody to post to: it is the
    one who would read it)."""
    p.store.log("incident.board", when=now, cause="supervisor-failed", instance=bm, board=board, failures=doc["failures"], run=run,
                status=status)
    p.write(p.home / DOWN.format(bm), {"since": _iso(now), "failures": doc["failures"], "run": run, "status": status})


def _day(doc: dict, now: datetime) -> dict:
    """The state's Paris day {date, wakes, cost_usd}, a new one when the day changed."""
    date = now.astimezone(PARIS).date().isoformat()
    day = doc.get("day")
    if isinstance(day, dict) and day.get("date") == date:
        return {"date": date, "wakes": int(day.get("wakes") or 0), "cost_usd": float(day.get("cost_usd") or 0.0)}
    return {"date": date, "wakes": 0, "cost_usd": 0.0}


def _brief(p: Pass, x: Ports, bm: str, board: str, cards, rows: list, incidents: list, now: datetime, seen) -> str:
    """boardmaster_wake.brief on what the tick gathers: the closed episodes of 7 days, the open ones (runtime/supervision/cards/),
    the registry and the task-masters' memos of its board, its last report (supervision.board_report), the families' spend of the day, its proposals, the
    sealed task-master post-mortems no roll-up covers yet (SUP-17)."""
    open_ = []
    for f in _glob(p.home / CARDS, "*.json"):
        if f.stem not in cards:   # `cards`: the ids of this board's scans
            continue
        doc = p.store.read(f)
        open_ += list(episodes.load(doc.get("episodes")).values()) if isinstance(doc, dict) else []
    reg = Registry()
    if x.custody is not None:
        try:
            reg = x.custody.registry()
            reg = Registry(tuple(i for i in reg.instances if i.board == board))
        except Exception:
            pass
    memos = {i.id: _read(p.home / MEMO.format(i.id)) for i in reg.instances if i.retired_at is None and i.board == board}
    doc = p.store.read(p.home / supervision.board_report(bm))
    doc = doc if isinstance(doc, dict) else {}
    report = (str(doc.get("report") or ""), _at(doc.get("report_at"))) if doc.get("report") else None
    runs = [(r.role, r.started_at, (r.budget_usd if r.running else r.cost_usd) or 0.0) for r in x.sessions.list(settle=False)]
    costs = {fam: (supervise_caps.spent(fam, runs, seen.actions(), now=now, tz=PARIS),
                   p.settings.number(cap, 0) if cap else supervise_caps.day_cap(fam, p.settings.number))
             for fam, cap in ((f"tm-{board}", "SUP_TM_DAY_USD"), (bm, None))}
    every = int(p.settings.number("SUP_PM_EVERY_TM", 5) or 5)
    return boardmaster_wake.brief(rows, incidents, open_, reg, memos, report, costs, _proposals(p, x), now,
                                  acts_flag=_acts_flag(p), actions=seen.actions(), postmortems=_uncovered(p, x) if bm == BM else [], every=every)


def _uncovered(p: Pass, x: Ports) -> list[dict]:
    """The sealed task-master post-mortems that no roll-up covers, oldest sealed first ([] when there is none or unreadable)."""
    if not (p.home / _tick_postmortem.DIR).is_dir():
        return []
    try:
        docs = _tick_postmortem.service(p, x).list()
    except Exception:
        return []
    covered = {str(c) for d in docs if d.get("kind") == "bm" for c in d.get("covers") or []}
    return sorted((d for d in docs if d.get("kind") == "tm" and d.get("sealed_at") and d.get("id") not in covered),
                  key=lambda d: str(d.get("sealed_at")))


def _acts_flag(p: Pass) -> str:
    """SUP_BM_ACTS: off (default, and any unknown word), talk or on."""
    m = (p.settings.get("SUP_BM_ACTS") or "off").strip()
    return m if m in ("off", "talk", "on") else "off"


def _proposals(p: Pass, x: Ports) -> list[dict]:
    """memory/log/supervision/proposals.jsonl, each line with its card's state: landed (bin/land's land.ok of improve-<card>),
    closed (no journal, or its verdict close) or open."""
    lines = supervision.proposals(p.home)
    if not lines:
        return []
    try:
        journals = x.cards.journals() if x.cards is not None else {}
    except Exception:
        journals = {}
    landed = supervision.landed_cards(p.home, {d["card"] for d in lines}, min(str(d.get("at") or "")[:10] for d in lines))
    for d in lines:
        j = journals.get(d["card"])
        d["state"] = "landed" if d["card"] in landed else "closed" if j is None or j.verdict == "close" else "open"
    return lines


def _incidents(p: Pass, x: Ports, doc: dict, bm: str, board: str) -> list:
    """The incidents of 7 days; [] when unreadable, said once per distinct error (`incidents_error` in the state, cleared once
    readable again): the digest's last episode is then "", which can wake the Board Master on a board that did not change.
    Only the incidents of `board` (Incident.board, "self" when none says): each Board Master reads its own."""
    try:
        out = [i for i in x.supervision.incidents(7) if i.board == board]
    except Exception as e:
        why = f"{type(e).__name__}: {e}"[:200]
        if doc.get("incidents_error") != why:
            p.log(f"supervise: {bm} incidents unreadable, read as none ({why})")
            doc["incidents_error"] = why
            p.write(p.home / STATE.format(bm), doc)
        return []
    if doc.pop("incidents_error", None) is not None:
        p.write(p.home / STATE.format(bm), doc)
    return out


def _registry(x: Ports, board: str) -> list[tuple[str, int, int, bool]]:
    if x.custody is None:
        return []
    try:
        instances = x.custody.registry().instances
    except Exception:
        return []
    return [(i.id, sum(1 for s in i.slots if s.ended_at is None), i.failures, i.retired_at is not None)
            for i in instances if i.board == board]


def _names(p: Pass, bm: str) -> list[str]:
    try:
        return sorted(f.name for f in (p.home / INBOX.format(bm)).glob("*.md"))
    except OSError:
        return []


def _at(v) -> datetime | None:
    return moment.parse(v) if isinstance(v, str) and v else None


def _iso(t: datetime) -> str:
    return t.astimezone(PARIS).isoformat(timespec="seconds")


def _read(path: Path) -> str:
    try:
        return path.read_text(errors="replace")
    except OSError:
        return ""


def _glob(d: Path, pattern: str) -> list[Path]:
    try:
        return sorted(d.glob(pattern))
    except OSError:
        return []
