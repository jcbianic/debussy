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
                  wakes {n, failed, usd}, director_wait_min {n, p50, max}, grants, retries (the tick's resumes in its episodes),
                  context (context_of: how full its session's context got, None when no wake measured it)}
        findings  [{id fN, kind worked|worked_less, rule, text, evidence[]}] by RULES, in that order
        index     {causes, outcomes (the slots'), period [created_at, retired_at]}
  judgment_clean(judgment, report) -> (clean | None, faults): a judgment kept where it holds: lists LISTS (proposals_review
        for a roll-up only), ITEMS items each, CHARS characters a text; an evidence id not in evidence_ids(report) dropped, an
        item left with none dropped, a suggestion's cause outside incidents.CAUSES read as `other`; None when no item is left
  evidence_ids(report) -> the ids a judgment may cite: a task-master report's findings, their evidence, its cards and episodes;
        a roll-up's covered reports, its suggestions' evidence, its recurring themes and its proposals' cards
  rollup(id, tm_docs, proposals, bm_runs, actions, now, open_causes=) -> the Board Master's roll-up at status `facts`: covers
        (the reports in sealed order), period, metrics summed, recurring (a worked_less theme, its rule and its cause when its
        evidence is an episode, in >= 2 instances), suggestions (the reports' judged suggestions merged on text and cause, from,
        covered_by the open Board Master card of that cause), proposals and bm (its wakes and acts) within the period
  uncovered(tm_docs, bm_docs, every) -> the groups of `every` sealed task-master reports no roll-up covers, oldest sealed first
        (a last group short of `every` waits)
  aggregate(tm_docs, bm_docs, since, until, open_causes=) -> the weekly retro's block, two layers: the roll-ups sealed in
        [since, until] with their own numbers, then the task-master reports sealed then that no roll-up covers (a covered report
        is never counted twice); {instances, cards, landed, episodes, rollups, uncovered, recurring (the roll-ups' recurring
        themes plus the uncovered reports' worked_less themes, in >= 2 instances), suggestions (covered_by the open Board Master
        card of their cause)}
  render(doc) -> the report as markdown (a task-master report or a roll-up)

`incidents`: raw incident events or incidents.Incident (deduplicated on their episode); `actions`: the lines of
runtime/supervision/actions.jsonl; `asides`: memory/log/supervision/asides.jsonl; `wakes`: the instance's wakes {run, status,
cost_usd, and, to measure its context, at, resumed (the turn continued its session), context_tokens, context_window}. Only the lines of `inst` (`by` its id) count.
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
RULES = ("moved-after-remedy", "repeat-cause", "remedy-did-not-move", "closed-or-reassigned", "refused", "wake-failed",
         "context-fill")
REFUSED_MIN = 3          # refused verbs from which the instance's refusals are a finding
CONTEXT_HIGH_PCT = 70    # the context fill (%) of its last wake from which the instance's context is a finding
STATUSES = ("facts", "judged", "facts-only")
LISTS = ("worked", "worked_less", "lessons", "suggestions")
ITEMS = 5                # items per list of a judgment
CHARS = 300              # characters per text of a judgment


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


def context_of(wakes: Iterable) -> dict | None:
    """How full the context of a task-master's session got, from its wakes' records (the module's doc): {wakes (measured),
    first_pct, last_pct (at its last wake: the fill when it went out), max_pct, last_tokens, window, growth_pct_per_wake (the mean
    change from one turn to the next of a session, a compaction counting as it fell), rotations (turns after the first that
    started a fresh session: the context was full, or the last turn had failed), last_run}; None when no wake carries both
    numbers. A wake with a `context_window` of 0 or an unreadable number is not measured."""
    pts = []
    for w in sorted((w for w in wakes if isinstance(w, Mapping)), key=lambda w: str(w.get("at") or "")):
        t, win = w.get("context_tokens"), w.get("context_window")
        ok = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (t, win)) and win > 0
        pts.append((round(100 * t / win, 1) if ok else None, bool(w.get("resumed")), t if ok else None, win if ok else None, w.get("run")))
    measured = [p for p in pts if p[0] is not None]
    if not measured:
        return None
    deltas = [b[0] - a[0] for a, b in zip(measured, measured[1:]) if b[1]]
    last = measured[-1]
    return {"wakes": len(measured), "first_pct": measured[0][0], "last_pct": last[0], "max_pct": max(p[0] for p in measured),
            "last_tokens": int(last[2]), "window": int(last[3]),
            "growth_pct_per_wake": round(sum(deltas) / len(deltas), 1) if deltas else None,
            "rotations": sum(1 for p in pts[1:] if not p[1]), "last_run": last[4]}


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
        "context": context_of(woke),
    }
    return {"v": V, "kind": "tm", "id": inst.id, "instance": inst.id, "board": inst.board, "capacity": inst.capacity,
            "created_at": _iso(inst.created_at), "retired_at": _iso(inst.retired_at), "status": "facts", "facts_at": _iso(now),
            "judged_at": None, "sealed_at": None, "slots": slots, "metrics": metrics,
            "findings": _findings(inst, eps, repeat, refused, top, woke, failed, metrics["context"]), "judgment": None,
            "index": {"causes": sorted({i.cause for _, i in eps}), "outcomes": sorted(outs),
                      "period": [_iso(inst.created_at), _iso(inst.retired_at)]}}


def _findings(inst: Instance, eps, repeat, refused, top, woke, failed, context=None) -> list[dict]:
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
    if context and (context["last_pct"] >= CONTEXT_HIGH_PCT or context["rotations"]):
        grow = context["growth_pct_per_wake"]
        out.append(("worked_less", "context-fill",
                    f"context {context['last_pct']:g} % full when it went out (max {context['max_pct']:g} %"
                    + (f", {grow:+g} % a wake" if grow is not None else "") + f", {context['rotations']} rotation(s))",
                    [str(context["last_run"])] if context.get("last_run") else []))
    order = {"worked": 0, "worked_less": 1}
    out.sort(key=lambda f: order[f[0]])
    return [{"id": f"f{n}", "kind": k, "rule": r, "text": t, "evidence": ev} for n, (k, r, t, ev) in enumerate(out, 1)]


# ------------------------------------------------------------------ judgment

def _episode_cause(ev: str) -> str | None:
    """The cause of an episode id `<card>:<cause>:<stamp>`, None when `ev` is not one."""
    parts = ev.split(":")
    return parts[1] if len(parts) == 3 and parts[1] in incidents_mod.CAUSES else None


def evidence_ids(report: Mapping) -> set[str]:
    """What a judgment of `report` may cite (the module's doc)."""
    ids: set[str] = set()
    if report.get("kind") == "bm":
        ids.update(str(x) for x in report.get("covers") or [])
        for s in report.get("suggestions") or []:
            ids.update(str(e) for e in s.get("evidence") or [])
        for r in report.get("recurring") or []:
            ids.add(str(r.get("theme")))
        ids.update(str(p.get("card")) for p in report.get("proposals") or [])
        return ids
    for f in report.get("findings") or []:
        ids.add(str(f.get("id")))
        ids.update(str(e) for e in f.get("evidence") or [])
    for s in report.get("slots") or []:
        ids.add(str(s.get("card")))
        ids.update(str(e) for e in s.get("episodes") or [])
    return ids


def _text_of(item, where: str, faults: list[str], key: str = "text") -> str | None:
    text = item.get(key) if isinstance(item, Mapping) else None
    if not isinstance(text, str) or not text.strip():
        faults.append(f"{where}: no {key}, dropped")
        return None
    text = text.strip()
    if len(text) > CHARS:
        faults.append(f"{where}: {key} cut to {CHARS} characters")
        text = text[:CHARS]
    return text


def judgment_clean(judgment, report: Mapping) -> tuple[dict | None, list[str]]:
    """The judgment as kept, and what was dropped (the module's doc); (None, faults) when nothing is left."""
    if not isinstance(judgment, Mapping):
        return None, ["the judgment is no JSON object"]
    ids, faults = evidence_ids(report), []
    lists = LISTS + (("proposals_review",) if report.get("kind") == "bm" else ())
    cards = {str(p.get("card")) for p in report.get("proposals") or []}
    clean: dict = {}
    for name in lists:
        raw = judgment.get(name) or []
        if not isinstance(raw, list):
            faults.append(f"{name}: not a list, dropped")
            raw = []
        if len(raw) > ITEMS:
            faults.append(f"{name}: {len(raw)} items, the first {ITEMS} kept")
        kept = []
        for k, item in enumerate(raw[:ITEMS]):
            where = f"{name}[{k}]"
            text = _text_of(item, where, faults)
            if text is None:
                continue
            if name == "proposals_review":
                card = str(item.get("card") or "")
                if card not in cards:
                    faults.append(f"{where}: {card or 'no card'} is none of the roll-up's proposals, dropped")
                    continue
                kept.append({"card": card, "text": text})
                continue
            ev = item.get("evidence") if isinstance(item.get("evidence"), list) else []
            good = []
            for e in ev:
                if str(e) in ids:
                    good.append(str(e))
                else:
                    faults.append(f"{where}: unknown evidence {e}")
            if not good:
                faults.append(f"{where}: no evidence left, dropped")
                continue
            out = {"text": text, "evidence": good}
            if name == "suggestions":
                cause = item.get("cause")
                if cause not in incidents_mod.CAUSES and cause != "other":
                    faults.append(f"{where}: cause {cause} is no cause, read as other")
                    cause = "other"
                effect = item.get("expected_effect")
                out = {"text": text, "cause": cause, "evidence": good,
                       "expected_effect": effect.strip()[:CHARS] if isinstance(effect, str) else ""}
            kept.append(out)
        clean[name] = kept
    return (clean if any(clean.values()) else None), faults


# ------------------------------------------------------------------ roll-up

def _sealed_key(doc: Mapping):
    return (_at(doc.get("sealed_at")) or datetime.max.replace(tzinfo=moment.PARIS), str(doc.get("id")))


def uncovered(tm_docs: Iterable[Mapping], bm_docs: Iterable[Mapping], every: int) -> list[list[str]]:
    """The full groups of `every` sealed task-master reports that no roll-up covers, oldest sealed first."""
    if every < 1:
        return []
    covered = {str(c) for b in bm_docs for c in (b.get("covers") or [])}
    free = sorted((d for d in tm_docs if d.get("kind") == "tm" and d.get("sealed_at") and d.get("id") not in covered), key=_sealed_key)
    ids = [str(d["id"]) for d in free]
    return [ids[k:k + every] for k in range(0, len(ids) - every + 1, every)]


def _sum(docs: list[Mapping], *path: str) -> float:
    total = 0.0
    for d in docs:
        v = d.get("metrics") or {}
        for key in path:
            v = v.get(key) if isinstance(v, Mapping) else None
        total += _num(v)
    return total


def _counts(docs: list[Mapping], key: str) -> dict:
    c: Counter = Counter()
    for d in docs:
        for k, v in ((d.get("metrics") or {}).get(key) or {}).items():
            c[k] += int(_num(v))
    return dict(sorted(c.items()))


def _within(lines: Iterable, start: datetime | None, end: datetime | None) -> list[Mapping]:
    out = []
    for x in lines:
        t = _at(x.get("at")) if isinstance(x, Mapping) else None
        if t is not None and (start is None or start <= t) and (end is None or t <= end):
            out.append(x)
    return out


def rollup(id: str, tm_docs: Iterable[Mapping], proposals: Iterable[Mapping], bm_runs: Iterable[Mapping], actions: Iterable[Mapping],
           now: datetime, open_causes: Mapping[str, str] | None = None) -> dict:
    """The Board Master's roll-up `id` of `tm_docs` at status `facts` (the module's doc). `proposals`: its proposals.jsonl lines
    with their `state` (open | landed | closed); `bm_runs`: its wakes {run, status, cost_usd, at}; `actions`: the ledger;
    `open_causes`: {cause: the open Board Master card on it}."""
    docs = sorted(tm_docs, key=_sealed_key)
    covers = [str(d.get("id")) for d in docs]
    starts = [t for d in docs if (t := _at(((d.get("index") or {}).get("period") or [None])[0]))]
    ends = [t for d in docs if (t := _at(((d.get("index") or {}).get("period") or [None, None])[1]))]
    start, end = min(starts, default=None), max(ends, default=None)
    eps = _sum(docs, "episodes")
    remedied = sum(_num((d.get("metrics") or {}).get("remedied_pct")) * _num((d.get("metrics") or {}).get("episodes")) for d in docs)
    tops: Counter = Counter()
    for d in docs:
        top = ((d.get("metrics") or {}).get("refused") or {}).get("top")
        if isinstance(top, list) and len(top) == 2:
            tops[str(top[0])] += int(_num(top[1]))
    top = sorted(tops.items(), key=lambda x: (-x[1], x[0]))
    leads = [s["lead_h"] for d in docs for s in d.get("slots") or [] if isinstance(s.get("lead_h"), (int, float))]
    waits = [s["director_wait_min"] for d in docs for s in d.get("slots") or [] if _num(s.get("director_wait_min")) > 0]
    metrics = {
        "instances": len(docs), **{k: int(_sum(docs, k)) for k in ("cards", "landed", "closed", "reassigned")},
        "lead_h_p50": rank(leads, 0.5), "lead_h_max": max(leads, default=None), "episodes": int(eps),
        "by_cause": _counts(docs, "by_cause"), "remedied_pct": round(remedied / eps) if eps else None,
        "outcomes": _counts(docs, "outcomes"), "acts": _counts(docs, "acts"),
        "refused": {"n": int(_sum(docs, "refused", "n")), "top": list(top[0]) if top else None},
        "asides": {"n": int(_sum(docs, "asides", "n")), "usd": round(_sum(docs, "asides", "usd"), 2)},
        "wakes": {"n": int(_sum(docs, "wakes", "n")), "failed": int(_sum(docs, "wakes", "failed")),
                  "usd": round(_sum(docs, "wakes", "usd"), 2)},
        "director_wait_min": {"n": int(_sum(docs, "director_wait_min", "n")), "p50": rank(waits, 0.5), "max": max(waits, default=None)},
        "grants": int(_sum(docs, "grants")), "retries": int(_sum(docs, "retries")),
    }
    themes: dict[str, dict] = {}
    for d in docs:
        for f in d.get("findings") or []:
            if f.get("kind") != "worked_less":
                continue
            ev = [str(e) for e in f.get("evidence") or []]
            cause = _episode_cause(ev[0]) if ev else None
            theme = f"{f.get('rule')} {cause}" if cause else str(f.get("rule"))
            t = themes.setdefault(theme, {"theme": theme, "rule": f.get("rule"), "cause": cause, "instances": []})
            if d.get("id") not in t["instances"]:
                t["instances"].append(str(d.get("id")))
    recurring = sorted(({**t, "n": len(t["instances"]), "instances": sorted(t["instances"])} for t in themes.values()
                        if len(t["instances"]) >= 2), key=lambda t: (-t["n"], t["theme"]))
    recurring = [{k: t[k] for k in ("theme", "rule", "cause", "n", "instances")} for t in recurring]
    merged: dict[tuple, dict] = {}
    for d in docs:
        j = d.get("judgment") if isinstance(d.get("judgment"), Mapping) else {}
        for s in j.get("suggestions") or []:
            key = (str(s.get("text")), str(s.get("cause") or "other"))
            m = merged.setdefault(key, {"text": key[0], "cause": key[1], "expected_effect": str(s.get("expected_effect") or ""),
                                        "evidence": [], "from": [], "covered_by": (open_causes or {}).get(key[1])})
            m["evidence"] += [f"{d.get('id')}/{e}" for e in s.get("evidence") or []]
            if d.get("id") not in m["from"]:
                m["from"].append(str(d.get("id")))
    props = [{"card": p.get("card"), "cause": p.get("cause"), "episodes": len(p.get("episodes") or []), "state": p.get("state") or "open"}
             for p in _within(proposals, start, end)]
    runs = _within(bm_runs, start, end)
    acts = [a for a in _within(actions, start, end) if a.get("by") == "boardmaster" and str(a.get("result") or "").startswith("ok")]
    bm = {"wakes": len(runs), "failed": sum(1 for r in runs if r.get("status") in FAIL_STATUSES),
          "usd": round(sum(_num(r.get("cost_usd")) for r in runs), 2), "tell_director": sum(1 for a in acts if a.get("verb") == "tell-director"),
          "reassigns": sum(1 for a in acts if a.get("verb") == "reassign")}
    causes = sorted({c for d in docs for c in (d.get("index") or {}).get("causes") or []})
    outcomes = sorted({c for d in docs for c in (d.get("index") or {}).get("outcomes") or []})
    return {"v": V, "kind": "bm", "id": id, "covers": covers, "period": [_iso(start), _iso(end)], "status": "facts", "facts_at": _iso(now), "judged_at": None,
            "sealed_at": None, "metrics": metrics, "recurring": recurring, "suggestions": list(merged.values()), "bm": bm,
            "proposals": props, "judgment": None, "index": {"causes": causes, "outcomes": outcomes, "period": [_iso(start), _iso(end)]}}


def _themes(doc: Mapping) -> set[str]:
    """The worked_less themes of a task-master report (as rollup names them)."""
    out = set()
    for f in doc.get("findings") or []:
        if f.get("kind") == "worked_less":
            ev = [str(e) for e in f.get("evidence") or []]
            cause = _episode_cause(ev[0]) if ev else None
            out.add(f"{f.get('rule')} {cause}" if cause else str(f.get("rule")))
    return out


def aggregate(tm_docs: Iterable[Mapping], bm_docs: Iterable[Mapping], since: datetime, until: datetime,
              open_causes: Mapping[str, str] | None = None) -> dict:
    """The weekly retro's two layers (the module's doc)."""
    def sealed_in(d: Mapping) -> bool:
        t = _at(d.get("sealed_at"))
        return t is not None and since <= t <= until

    bms = sorted((b for b in bm_docs if b.get("kind") == "bm" and sealed_in(b)), key=_sealed_key)
    covered = {str(c) for b in bm_docs for c in (b.get("covers") or [])}
    free = sorted((d for d in tm_docs if d.get("kind") == "tm" and sealed_in(d) and d.get("id") not in covered), key=_sealed_key)
    themes: dict[str, list[str]] = {}
    for b in bms:
        for r in b.get("recurring") or []:
            themes.setdefault(str(r.get("theme")), []).extend(str(i) for i in r.get("instances") or [])
    for d in free:
        for t in _themes(d):
            themes.setdefault(t, []).append(str(d.get("id")))
    recurring = sorted(({"theme": t, "n": len(set(ids)), "instances": sorted(set(ids))} for t, ids in themes.items() if len(set(ids)) >= 2),
                       key=lambda r: (-r["n"], r["theme"]))
    sugg = [{"text": s.get("text"), "cause": s.get("cause"), "from": list(s.get("from") or [b.get("id")]),
             "covered_by": (open_causes or {}).get(str(s.get("cause")))} for b in bms for s in b.get("suggestions") or []]
    for d in free:
        j = d.get("judgment") if isinstance(d.get("judgment"), Mapping) else {}
        sugg += [{"text": s.get("text"), "cause": s.get("cause") or "other", "from": [str(d.get("id"))],
                  "covered_by": (open_causes or {}).get(str(s.get("cause")))} for s in j.get("suggestions") or []]

    def m(d: Mapping, k: str) -> int:
        return int(_num((d.get("metrics") or {}).get(k)))

    rows = [{"id": b.get("id"), "covers": list(b.get("covers") or []), "status": b.get("status"),
             **{k: m(b, k) for k in ("cards", "landed", "closed", "reassigned", "episodes")},
             "remedied_pct": (b.get("metrics") or {}).get("remedied_pct"), "by_cause": (b.get("metrics") or {}).get("by_cause") or {},
             "judged": isinstance(b.get("judgment"), Mapping)} for b in bms]
    loose = [{"id": d.get("id"), "status": d.get("status"), **{k: m(d, k) for k in ("cards", "landed", "closed", "reassigned", "episodes")},
              "remedied_pct": (d.get("metrics") or {}).get("remedied_pct"), "by_cause": (d.get("metrics") or {}).get("by_cause") or {},
              "judged": isinstance(d.get("judgment"), Mapping)} for d in free]
    return {"instances": sum(len(r["covers"]) for r in rows) + len(loose),
            **{k: sum(r[k] for r in rows + loose) for k in ("cards", "landed", "episodes")},
            "rollups": rows, "uncovered": loose, "recurring": recurring, "suggestions": sugg}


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
    ctx = m.get("context") if isinstance(m.get("context"), Mapping) else None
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
    ] + ([f"- context {_p(ctx.get('last_pct'))} % full at the end ({ctx.get('last_tokens', 0) // 1000}k of {ctx.get('window', 0) // 1000}k)"
          f" · max {_p(ctx.get('max_pct'))} % · {_p(ctx.get('growth_pct_per_wake'), signed=True)} % a wake"
          f" · {ctx.get('rotations', 0)} rotation(s) · {ctx.get('wakes', 0)} wakes measured"] if ctx else [])


def _p(v, signed: bool = False) -> str:
    """A percentage without a trailing .0 (30.0 -> 30), « – » when unknown; `signed`: +20, -5."""
    return "–" if v is None else f"{v:+g}" if signed else f"{v:g}"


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
