"""_tick_postmortem — the post-mortems of the retired task-masters and the Board Master's roll-ups, at the end of step 3'''
supervise (SUP-17; private to `heartbeat`, called by _tick_supervise after the Board Master).

The trigger is computed from the files each pass (guildery.service.postmortems.Postmortems.pending), never from an event: a
retired instance with no report gets its facts written at once; a report at `facts` is judged or sealed; once SUP_PM_EVERY_TM
sealed task-master reports no roll-up covers wait, ONE roll-up bm-<n> is written (its five oldest), the next at the next pass.

  SUP_PM_TM  off (default, and any unknown word): nothing for the task-masters. det: the facts, sealed `facts-only` at once.
             llm: the facts, then one short wake of the retiring instance (reason `retire`, its brief `## Retirement`: the report
             and the verb `supervise postmortem`) that judges its own report; under SUP_WAKE=on only, at most SUP_PM_TRIES wakes
             (a wake held by a cap or a limit is no try); no judgment within SUP_PM_WAIT_H of its facts, or SUP_PM_TRIES wakes
             ended without one: sealed `facts-only`. The wake's end is counted by the liveness of _tick_supervise like any other
             (two failures: one supervisor-failed).
  SUP_PM_BM  the same for the roll-ups: det sealed at once; llm waits for the Board Master's judgment (its `postmortem` wake,
             _tick_boardmaster, SUP_BM=on), the same tries and wait.

Retry state runtime/supervision/postmortems/<id>.json {attempts, run, at}. NO_IMPROVE and PAUSE skip the whole step (the
backlog is processed once they are lifted); a dry run says `act: write postmortem <id>`, `act: seal postmortem <id>`, `act: wake
<id> (retire)` and writes nothing.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from guildery.domain import moment
from guildery.repository.state_store import PARIS
from guildery.service._tick_pass import Pass, Ports
from guildery.service.postmortems import DIR, NEXT, PostmortemRefused, Postmortems

TRIES = "runtime/supervision/postmortems/{}.json"
MODES = ("off", "det", "llm")


def mode(p: Pass, key: str) -> str:
    """SUP_PM_TM / SUP_PM_BM: off (default, and any unknown word), det or llm."""
    m = (p.settings.get(key) or "off").strip()
    return m if m in MODES else "off"


def service(p: Pass, x: Ports) -> Postmortems:
    return Postmortems(p.home, p.store, p.settings, journals=lambda: x.cards.journals() if x.cards is not None else {},
                       runs=lambda: x.sessions.list(settle=False) if x.sessions is not None else [], clock=p.clock)


def waiting(p: Pass, x: Ports) -> bool:
    """Something for this step to do (the idle supervise step must not return before it)."""
    tm, bm = mode(p, "SUP_PM_TM"), mode(p, "SUP_PM_BM")
    if tm == "off" and bm == "off":
        return False
    if not any((p.home / "runtime/supervision/tm").glob("*.json")) and not any((p.home / DIR).glob("*.json")):
        return False
    w = service(p, x).pending()
    return bool((tm != "off" and (w.facts or any(i.startswith("tm-") for i in w.waiting)))
                or (bm != "off" and (w.rollups or any(i.startswith("bm-") for i in w.waiting))))


def postmortems(p: Pass, x: Ports, now: datetime) -> str:
    """This pass's post-mortems (the module's doc); the step line's tail ("" when nothing happened)."""
    tm, bm = mode(p, "SUP_PM_TM"), mode(p, "SUP_PM_BM")
    if tm == "off" and bm == "off":
        return ""
    pm = service(p, x)
    tally = {"written": 0, "sealed": 0, "woken": 0}
    w = pm.pending()
    if tm != "off":
        for id in w.facts:
            _record(p, pm, id, tally)
    if bm != "off" and w.rollups:
        _record(p, pm, NEXT, tally)
    for doc in pm.list():
        if doc.get("status") != "facts":
            continue
        kind = "bm" if doc.get("kind") == "bm" else "tm"
        m = bm if kind == "bm" else tm
        try:
            if m == "det":
                _seal(p, pm, doc["id"], f"SUP_PM_{kind.upper()}=det", tally)
            elif m == "llm":
                _judge_or_seal(p, x, pm, doc, now, tally)
        except Exception as e:   # one report never stops the others
            p.log(f"supervise: postmortem {doc.get('id')} failed ({type(e).__name__}: {e})")
    said = [f"{n} {k}" for k, n in tally.items() if n]
    return f"postmortems {', '.join(said)}" if said else ""


def _record(p: Pass, pm: Postmortems, id: str, tally: dict) -> None:
    if p.dry:
        return p.act("write", "postmortem", id)
    try:
        if pm.record_facts(id) is not None:
            tally["written"] += 1
    except PostmortemRefused as e:
        p.log(f"supervise: postmortem {id} refused ({e})")


def _seal(p: Pass, pm: Postmortems, id: str, why: str, tally: dict) -> None:
    if p.dry:
        return p.act("seal", "postmortem", id)
    pm.seal(id, why)
    tally["sealed"] += 1


def tries(p: Pass, id: str) -> dict:
    """The retry state of report `id` {attempts, run, at} ({} when none)."""
    doc = p.store.read(p.home / TRIES.format(id))
    return doc if isinstance(doc, dict) else {}


def judge_or_seal(p: Pass, x: Ports, doc: dict, now: datetime) -> str:
    """Whether report `doc` at `facts` is to be sealed now ("why"), or waits ("", and `x` may wake its writer): sealed after
    SUP_PM_WAIT_H, or once SUP_PM_TRIES wakes ended with no judgment."""
    facts_at = moment.parse(doc.get("facts_at")) if isinstance(doc.get("facts_at"), str) else None
    wait_h = p.settings.number("SUP_PM_WAIT_H", 72)
    if facts_at is not None and now - facts_at >= timedelta(hours=wait_h):
        return f"no judgment within {wait_h:g} h"
    st = tries(p, doc["id"])
    if _running(x, st.get("run")):
        return ""
    n = int(st.get("attempts") or 0)
    if n >= p.settings.number("SUP_PM_TRIES", 2):
        return f"{n} wakes without a judgment"
    return ""


def count_wake(p: Pass, id: str, run: str, now: datetime) -> None:
    """One more try of report `id`'s judgment, its wake `run` ("" when it did not start)."""
    st = tries(p, id)
    p.write(p.home / TRIES.format(id), {"attempts": int(st.get("attempts") or 0) + 1, "run": run,
                                        "at": now.astimezone(PARIS).isoformat(timespec="seconds")})


def _running(x: Ports, run) -> bool:
    if not isinstance(run, str) or not run or x.sessions is None:
        return False
    rec = next((r for r in x.sessions.list(settle=False) if r.id == run), None)
    return rec is not None and rec.running


def _judge_or_seal(p: Pass, x: Ports, pm: Postmortems, doc: dict, now: datetime, tally: dict) -> None:
    why = judge_or_seal(p, x, doc, now)
    if why:
        return _seal(p, pm, doc["id"], why, tally)
    if doc.get("kind") == "bm" or _running(x, tries(p, doc["id"]).get("run")):
        return   # the Board Master's wake is _tick_boardmaster's; a running wake is waited for
    if (p.settings.get("SUP_WAKE") or "off").strip() != "on" or x.supervision is None:
        return   # no wake can happen: the report waits at `facts` until SUP_PM_WAIT_H
    if p.dry:
        return p.act("wake", doc["id"], "(retire)")
    w = x.supervision.wake(str(doc.get("instance")), "retire", brief(pm, doc))
    if w.status == "opened":
        tally["woken"] += 1
        count_wake(p, doc["id"], w.run, now)
    elif w.status == "failed":
        count_wake(p, doc["id"], "", now)
        p.log(f"supervise: retire wake of {doc.get('instance')} failed ({w.reason})")


RETIRE = """## Retirement
Your instance {id} retired: its cards all ended. Its post-mortem's facts are below (memory/log/supervision/postmortems/{id}.md).
Judge it in ONE call, then stop:
bin/guildery supervise postmortem -- '<json>'
<json> = {{"worked": [{{"text": "...", "evidence": ["f1"]}}], "worked_less": [...], "lessons": [...],
 "suggestions": [{{"text": "...", "cause": "<an incident cause or other>", "evidence": ["f2"], "expected_effect": "..."}}]}}
At most 5 items per list, 300 characters a text. Each item cites ids of this report as evidence (findings f1…, cards, episode
ids, run ids): an id the report does not hold is dropped, an item left with none is dropped. Say what the facts do not: why.
"""


def brief(pm: Postmortems, doc: dict) -> str:
    """The retire wake's brief: `## Retirement`, how to judge, then the report's markdown."""
    got = pm.get(doc["id"]) or {}
    return RETIRE.format(id=doc["id"]) + "\n" + (got.get("md") or "")
