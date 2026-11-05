"""postmortem: a task-master instance's post-mortem once its slots all ended, and the Board Master's roll-up of them (SUP-17), pure.

A post-mortem says what worked and what worked less. The tick writes its facts at once (always there, the fallback); the
retiring task-master may then add its judgment (`supervise postmortem`); a report with no judgment in time is sealed
`facts-only`. No I/O, no clock: the caller passes what was read and `now`.

  facts(inst, journals, incidents, actions, asides, wakes, now) -> the task-master report at status `facts`:
        slots     one per slot of `inst` (custody.Instance): {card, go_at (the journal's last Go), assigned_at, ended_at, outcome,
                  lead_h (Go -> end in hours, landed only), episodes (the ids of the card's incidents opened in the slot's
                  window), director_wait_min (their director-wait minutes)}
        metrics   {cards, landed, closed, reassigned, lead_h_p50, lead_h_max, episodes, by_cause, repeat_causes [[cause, card, n]],
                  remedied_pct, outcomes, acts {verb: n} (its ledger lines `ok`), refused {n, top [verb, n]}, asides {n, usd},
                  wakes {n, failed, usd}, director_wait_min {n, p50, max}, grants, retries (the tick's resumes in its episodes)}
        findings  [{id fN, kind worked|worked_less, rule, text, evidence[]}] by RULES, in that order
        index     {causes, outcomes (the slots'), period [created_at, retired_at]}
  render(doc) -> the report as markdown (a task-master report or a roll-up)

`incidents`: raw incident events or incidents.Incident (deduplicated on their episode); `actions`: the lines of
runtime/supervision/actions.jsonl; `asides`: memory/log/supervision/asides.jsonl; `wakes`: the instance's wakes {run, status,
cost_usd}. Only the lines of `inst` (`by` its id) count.
"""
from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping
from datetime import datetime

from . import incidents as incidents_mod
from . import moment
from .custody import FAIL_STATUSES, Instance

V = 1
RULES = ("moved-after-remedy", "repeat-cause", "remedy-did-not-move", "closed-or-reassigned", "refused", "wake-failed")
REFUSED_MIN = 3          # refused verbs from which the instance's refusals are a finding
STATUSES = ("facts", "judged", "facts-only")


def _iso(d: datetime | None) -> str | None:
    return d.astimezone(moment.PARIS).isoformat(timespec="seconds") if d is not None else None


def _at(v) -> datetime | None:
    return moment.parse(v) if isinstance(v, str) and v else None


def _num(v) -> float:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


def rank(values: list[float], q: float):
    """The nearest-rank percentile `q` of `values` (sorted here), None when empty (as incidents.aggregate)."""
    values = sorted(values)
    return values[max(0, math.ceil(q * len(values)) - 1)] if values else None


def _incidents(found: Iterable) -> list[incidents_mod.Incident]:
    out = [e if isinstance(e, incidents_mod.Incident) else incidents_mod.normalize(e) for e in found]
    return incidents_mod.dedup(i for i in out if i is not None and i.kind == "incident.card")


def _mine(lines: Iterable, who: str, start: datetime, end: datetime) -> list[Mapping]:
    out = []
    for a in lines:
        if not isinstance(a, Mapping) or a.get("by") != who:
            continue
        t = _at(a.get("at"))
        if t is None or start <= t <= end:
            out.append(a)
    return out


def facts(inst: Instance, journals: Mapping, incidents: Iterable, actions: Iterable, asides: Iterable, wakes: Iterable,
          now: datetime) -> dict:
    """The task-master report of `inst` at status `facts` (the module's doc)."""
    end_of_life = inst.retired_at or now
    found = _incidents(incidents)
    slots, eps = [], []
    for s in inst.slots:
        j = journals.get(s.card)
        go = getattr(j, "go_at", None)
        end = s.ended_at or end_of_life
        mine = [i for i in found if i.card == s.card and s.assigned_at <= (i.since or i.at or end) <= end]
        eps += [(s.card, i) for i in mine]
        lead = round((s.ended_at - go).total_seconds() / 3600, 1) if s.outcome == "landed" and go and s.ended_at else None
        wait = sum(_num(i.duration_s) for i in mine if i.cause == "director-wait")
        slots.append({"card": s.card, "go_at": _iso(go), "assigned_at": _iso(s.assigned_at), "ended_at": _iso(s.ended_at),
                      "outcome": s.outcome, "lead_h": lead, "episodes": [i.episode for i in mine], "director_wait_min": round(wait / 60)})
    acts = _mine(actions, inst.id, inst.created_at, end_of_life)
    ok = Counter(str(a.get("verb")) for a in acts if str(a.get("result") or "").startswith("ok"))
    refused = [a for a in acts if str(a.get("result") or "").startswith("refused")]
    top = Counter(str(a.get("verb")) for a in refused).most_common()
    top = sorted(top, key=lambda x: (-x[1], x[0]))
    side = _mine(asides, inst.id, inst.created_at, end_of_life)
    woke = [w for w in wakes if isinstance(w, Mapping)]
    failed = [w for w in woke if w.get("status") in FAIL_STATUSES]
    leads = [s["lead_h"] for s in slots if s["lead_h"] is not None]
    waits = [round(_num(i.duration_s) / 60) for _, i in eps if i.cause == "director-wait"]
    per = Counter((i.cause, card) for card, i in eps)
    repeat = sorted(([c, card, n] for (c, card), n in per.items() if n >= 2), key=lambda x: (-x[2], x[0], x[1]))
    outs = Counter(s.outcome for s in inst.slots if s.outcome)
    metrics = {
        "cards": len(slots), "landed": outs["landed"], "closed": outs["close"], "reassigned": outs["reassigned"],
        "lead_h_p50": rank(leads, 0.5), "lead_h_max": max(leads, default=None), "episodes": len(eps),
        "by_cause": dict(sorted(Counter(i.cause for _, i in eps).items())), "repeat_causes": repeat,
        "remedied_pct": round(100 * sum(1 for _, i in eps if i.remedies) / len(eps)) if eps else None,
        "outcomes": dict(sorted(Counter(i.outcome or "none" for _, i in eps).items())), "acts": dict(sorted(ok.items())),
        "refused": {"n": len(refused), "top": list(top[0]) if top else None},
        "asides": {"n": len(side), "usd": round(sum(_num(a.get("cost_usd")) for a in side), 2)},
        "wakes": {"n": len(woke), "failed": len(failed), "usd": round(sum(_num(w.get("cost_usd")) for w in woke), 2)},
        "director_wait_min": {"n": len(waits), "p50": rank(waits, 0.5), "max": max(waits, default=None)},
        "grants": ok["grant"], "retries": sum(1 for _, i in eps for r in i.remedies if r.get("by") == "tick"),
    }
    return {"v": V, "kind": "tm", "id": inst.id, "instance": inst.id, "board": inst.board, "capacity": inst.capacity,
            "created_at": _iso(inst.created_at), "retired_at": _iso(inst.retired_at), "status": "facts", "facts_at": _iso(now),
            "judged_at": None, "sealed_at": None, "slots": slots, "metrics": metrics,
            "findings": _findings(inst, eps, repeat, refused, top, woke, failed), "judgment": None,
            "index": {"causes": sorted({i.cause for _, i in eps}), "outcomes": sorted(outs),
                      "period": [_iso(inst.created_at), _iso(inst.retired_at)]}}


def _findings(inst: Instance, eps, repeat, refused, top, woke, failed) -> list[dict]:
    out: list[tuple[str, str, str, list[str]]] = []
    for card, i in eps:
        by_me = [str(r.get("act")) for r in i.remedies if r.get("by") == inst.id]
        if by_me and i.outcome == "moved":
            out.append(("worked", "moved-after-remedy", f"{card} {i.cause} moved after {', '.join(by_me)}", [i.episode]))
    for cause, card, n in repeat:
        out.append(("worked_less", "repeat-cause", f"{cause} {n} times on {card}",
                    [i.episode for c, i in eps if c == card and i.cause == cause]))
    for card, i in eps:
        by_me = [str(r.get("act")) for r in i.remedies if r.get("by") == inst.id]
        if by_me and i.outcome not in ("moved", "closed"):
            out.append(("worked_less", "remedy-did-not-move",
                        f"{card} {i.cause}: {', '.join(by_me)} did not move it ({i.outcome or 'no outcome'})", [i.episode]))
    for s in inst.slots:
        if s.outcome == "close":
            out.append(("worked_less", "closed-or-reassigned", f"{s.card} closed without landing", [s.card]))
        elif s.outcome == "reassigned":
            out.append(("worked_less", "closed-or-reassigned", f"{s.card} reassigned to another instance", [s.card]))
    if len(refused) >= REFUSED_MIN:
        out.append(("worked_less", "refused", f"{len(refused)} verbs refused ({top[0][0]} {top[0][1]})",
                    sorted({str(a["card"]) for a in refused if a.get("card")})))
    if failed:
        out.append(("worked_less", "wake-failed", f"{len(failed)} of {len(woke)} wakes failed",
                    [str(w.get("run")) for w in failed if w.get("run")]))
    order = {"worked": 0, "worked_less": 1}
    out.sort(key=lambda f: order[f[0]])
    return [{"id": f"f{n}", "kind": k, "rule": r, "text": t, "evidence": ev} for n, (k, r, t, ev) in enumerate(out, 1)]


# ------------------------------------------------------------------ markdown

def _day(v) -> str:
    d = _at(v)
    return d.astimezone(moment.PARIS).strftime("%Y-%m-%d") if d else "?"


def _short(v) -> str:
    d = _at(v)
    return d.astimezone(moment.PARIS).strftime("%m-%d %H:%M") if d else "?"


def _pairs(d: Mapping) -> str:
    return ", ".join(f"{k} {v}" for k, v in d.items()) or "none"


def _g(v) -> str:
    return "–" if v is None else f"{v:g}" if isinstance(v, float) and not v.is_integer() else f"{v:.1f}" if isinstance(v, float) else str(v)


def _ev(item: Mapping) -> str:
    ev = [str(e) for e in item.get("evidence") or []]
    return f" [{', '.join(ev)}]" if ev else ""


def _metrics(m: Mapping) -> list[str]:
    ref = m.get("refused") or {}
    top = ref.get("top")
    aside, wake, wait = m.get("asides") or {}, m.get("wakes") or {}, m.get("director_wait_min") or {}
    return [
        f"- cards {m.get('cards', 0)} · landed {m.get('landed', 0)} · closed {m.get('closed', 0)} · reassigned {m.get('reassigned', 0)}"
        f" · lead p50 {_g(m.get('lead_h_p50'))} h · max {_g(m.get('lead_h_max'))} h",
        f"- episodes {m.get('episodes', 0)} ({_pairs(m.get('by_cause') or {})})"
        f" · remedied {_g(m.get('remedied_pct'))} % · outcomes {_pairs(m.get('outcomes') or {})}",
        f"- acts {_pairs(m.get('acts') or {})} · refused {ref.get('n', 0)}" + (f" (top {top[0]} {top[1]})" if top else "")
        + f" · asides {aside.get('n', 0)} ({aside.get('usd', 0):g} $) · wakes {wake.get('n', 0)} ({wake.get('failed', 0)} failed, "
        f"{wake.get('usd', 0):g} $)",
        f"- overdue Director waits {wait.get('n', 0)} (p50 {_g(wait.get('p50'))} min, max {_g(wait.get('max'))} min)"
        f" · grants {m.get('grants', 0)} · retries {m.get('retries', 0)}",
    ]


def _judgment_lines(doc: Mapping, who: str) -> tuple[list[str], list[str], list[str]]:
    j = doc.get("judgment") if isinstance(doc.get("judgment"), Mapping) else None
    if j is None:
        wait = "_No judgment: facts only._" if doc.get("status") == "facts-only" else f"_Waiting for the {who}'s judgment._"
        return [], [], [wait]
    tail = [f"- Lesson: {x.get('text', '')}{_ev(x)}" for x in j.get("lessons") or []]
    tail += [f"- Suggestion ({x.get('cause', 'other')}): {x.get('text', '')}"
             + (f" → {x['expected_effect']}" if x.get("expected_effect") else "") + _ev(x) for x in j.get("suggestions") or []]
    tail += [f"- Proposal {x.get('card', '')}: {x.get('text', '')}" for x in j.get("proposals_review") or []]
    return ([f"- {x.get('text', '')}{_ev(x)}" for x in j.get("worked") or []],
            [f"- {x.get('text', '')}{_ev(x)}" for x in j.get("worked_less") or []], tail or ["_None._"])


def render(doc: Mapping) -> str:
    """The report `doc` (a task-master report or a roll-up) as markdown."""
    period = (doc.get("index") or {}).get("period") or [None, None]
    lines = [f"# Post-mortem {doc.get('id')} · {_day(period[0])} → {_day(period[1])} · {doc.get('status')}", ""]
    who = "Board Master" if doc.get("kind") == "bm" else "task-master"
    if doc.get("kind") == "bm":
        lines.append(f"Covers: {', '.join(doc.get('covers') or [])}")
        props = doc.get("proposals") or []
        lines.append("Proposals: " + (" · ".join(f"{p.get('card')} {p.get('cause')} {p.get('state')}" for p in props) or "none"))
        lines.append("")
        if doc.get("recurring"):
            lines.append("## Recurring")
            lines += [f"- {r.get('theme')} in {r.get('n')} instances ({', '.join(r.get('instances') or [])})" for r in doc["recurring"]]
            lines.append("")
    else:
        lines += ["| card | outcome | Go → end | lead | episodes |", "| --- | --- | --- | --- | --- |"]
        for s in doc.get("slots") or []:
            lead = f"{s['lead_h']:.1f} h" if s.get("lead_h") is not None else "–"
            lines.append(f"| {s.get('card')} | {s.get('outcome')} | {_short(s.get('go_at'))} → {_short(s.get('ended_at'))} | {lead} "
                         f"| {len(s.get('episodes') or [])} |")
        lines.append("")
    lines += ["## Metrics"] + _metrics(doc.get("metrics") or {}) + [""]
    worked, less, tail = _judgment_lines(doc, who)
    finds = doc.get("findings") or []
    lines += ["## What worked"] + [f"- {f['id']} {f['text']}{_ev(f)}" for f in finds if f.get("kind") == "worked"] + worked + [""]
    lines += ["## What worked less"] + [f"- {f['id']} {f['text']}{_ev(f)}" for f in finds if f.get("kind") == "worked_less"] \
        + less + [""]
    sugg = [f"- Suggestion ({s.get('cause', 'other')}): {s.get('text', '')} (from {', '.join(s.get('from') or [])})"
            + (f" · covered by {s['covered_by']}" if s.get("covered_by") else "") for s in doc.get("suggestions") or []]
    lines += ["## Lessons / Suggestions"] + sugg + tail
    return "\n".join(lines) + "\n"
