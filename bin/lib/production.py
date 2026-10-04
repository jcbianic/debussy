"""production — the factory's throughput and quota, the input of the production analyst.

Deterministic, no LLM: reads memory/log/events/ (bin/observe) and bin/usage
--json, and computes what the production analyst (bin/compact production,
operating/prompts/production-analyst.md) interprets: PRs opened and merged per
day, cost per merged PR, sessions and cost per family, how busy production was
(half-hours with no build/release/review/split/demo/shaper session running, per
Paris day and per Paris hour, leaving out the half-hours in pause or in an hour
with a tick.hold), its concurrency, the build sessions over 3 h, the needs-fixes
rounds per PR, the quota curve (week_pct per day, 24 h rate, projected loss at
the reset), the holds and the tick's errors.

  python3 bin/lib/production.py stats [YYYY-MM-DD] [days]   (default today, 7)
"""
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
HOME = Path(__file__).resolve().parents[2]
EVENTS = HOME / "memory/log/events"
PRODUCTION = ("build", "release", "review", "split", "demo", "shaper")   # session families that produce
SLOT = timedelta(minutes=30)
LONG_BUILD = timedelta(hours=3)


def ts(s) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=PARIS)
    except ValueError:
        return None


def family(role) -> str:
    return re.match(r"[a-z]*", role or "").group(0) or "?"


def pct(n, d):
    return round(100 * n / d, 1) if d else None


def quantile(xs: list, q: float):
    if not xs:
        return None
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def load(first, last) -> list[dict]:
    evs = []
    d = first
    while d <= last:
        f = EVENTS / f"{d.isoformat()}.jsonl"
        if f.exists():
            for line in f.read_text(errors="replace").splitlines():
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and (t := ts(e.get("ts"))):
                    evs.append(e | {"_t": t})
        d += timedelta(days=1)
    evs.sort(key=lambda e: e["_t"])
    return evs


def intervals(evs: list[dict], stop: datetime) -> list[dict]:
    """Every session seen, start → end (a running one: until `stop`)."""
    runs = {}
    for e in evs:
        sid = e.get("id")
        if e["kind"] == "session.start" and sid:
            runs[sid] = {"id": sid, "role": e.get("role"), "a": e["_t"], "b": None}
        elif e["kind"] == "session.end" and sid:
            r = runs.get(sid)
            if not r or r["b"]:   # its start is before the events read
                r = runs[sid] = {"id": sid, "role": e.get("role"),
                                 "a": e["_t"] - timedelta(seconds=e.get("duration_s") or 0), "b": None}
            r |= {"b": e["_t"], "cost": e.get("cost_usd") or 0, "status": e.get("status")}
    for r in runs.values():
        r["open"] = r["b"] is None
        r["b"] = r["b"] or max(r["a"], stop)
    return list(runs.values())


def usage_now() -> dict | None:
    try:
        out = subprocess.run([str(HOME / "bin/usage"), "--json"], capture_output=True, text=True, timeout=30)
        u = json.loads(out.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    if not isinstance(u, dict) or "week_used" not in u:
        return None
    return {k: u.get(k) for k in ("week_used", "allowance", "elapsed_h", "hours_left", "resets_at",
                                  "rate_pct_h", "rate_span_h", "lost_at_reset", "five_hour_used")} \
        | {"as_of": datetime.now(PARIS).isoformat(timespec="minutes")}


def stats(day: str | None = None, days: int = 7) -> dict:
    now = datetime.now(PARIS)
    end_day = datetime.fromisoformat(day).date() if day else now.date()
    first_day = end_day - timedelta(days=days - 1)
    start = datetime(first_day.year, first_day.month, first_day.day, tzinfo=PARIS)
    stop = min(now, datetime(end_day.year, end_day.month, end_day.day, tzinfo=PARIS) + timedelta(days=1))
    # A day on each side: sessions started before the window, ended after it.
    every = load(first_day - timedelta(days=1), end_day + timedelta(days=1))
    evs = [e for e in every if start <= e["_t"] < stop]
    pday = lambda t: t.astimezone(PARIS).date().isoformat()

    # PRs per day.
    prs = defaultdict(Counter)
    for e in evs:
        if e["kind"] in ("pr.opened", "pr.merged", "pr.pushed", "pr.reviewed", "pr.closed"):
            prs[pday(e["_t"])][e["kind"][3:]] += 1
    merged = sum(c["merged"] for c in prs.values())

    # Sessions and cost per family (the ones that ended in the window).
    ends = [e for e in evs if e["kind"] == "session.end"]
    cost, count, dur = defaultdict(float), Counter(), defaultdict(list)
    for e in ends:
        f = family(e.get("role"))
        cost[f] += e.get("cost_usd") or 0
        count[f] += 1
        if e.get("duration_s"):
            dur[f].append(e["duration_s"])
    total = sum(cost.values())
    prod_cost = sum(cost[f] for f in PRODUCTION)

    # Pauses (operating/PAUSE) as intervals, holds as the Paris hours they fell in.
    pauses, on = [], None
    for e in every:
        if e["kind"] == "pause.on" and on is None:
            on = e["_t"]
        elif e["kind"] == "pause.off" and on is not None:
            pauses.append((on, e["_t"]))
            on = None
    if on is not None:
        pauses.append((on, stop))
    hold_hours = {e["_t"].astimezone(PARIS).replace(minute=0, second=0, microsecond=0)
                  for e in every if e["kind"] == "tick.hold"}

    # Occupation: every complete half-hour of the window.
    runs = intervals(every, stop)
    prod = [r for r in runs if family(r["role"]) in PRODUCTION]
    by_day = defaultdict(lambda: {"slots": 0, "idle": 0, "excluded": 0})
    by_hour = defaultdict(lambda: {"slots": 0, "idle": 0})
    conc, all_slots, all_idle = [], 0, 0
    t = start.astimezone(timezone.utc)
    while t + SLOT <= stop:
        u = t + SLOT
        n = sum(1 for r in prod if r["a"] < u and r["b"] > t)
        loc = t.astimezone(PARIS)
        d = by_day[loc.date().isoformat()]
        all_slots += 1
        all_idle += n == 0
        if loc.replace(minute=0, second=0, microsecond=0) in hold_hours or any(a < u and b > t for a, b in pauses):
            d["excluded"] += 1
        else:
            d["slots"] += 1
            d["idle"] += n == 0
            by_hour[loc.hour]["slots"] += 1
            by_hour[loc.hour]["idle"] += n == 0
            conc.append(n)
        t = u
    slots, idle = sum(d["slots"] for d in by_day.values()), sum(d["idle"] for d in by_day.values())

    # Builds over 3 h (ended in the window, or still running), longest first.
    long_builds = sorted(({"id": r["id"], "role": r["role"], "started": r["a"].astimezone(PARIS).isoformat(timespec="minutes"),
                           "hours": round((r["b"] - r["a"]).total_seconds() / 3600, 1),
                           "cost_usd": round(r.get("cost", 0), 2), "status": "running" if r["open"] else r.get("status")}
                          for r in runs if family(r["role"]) == "build" and r["b"] - r["a"] > LONG_BUILD
                          and r["b"] >= start and r["a"] < stop), key=lambda x: -x["hours"])

    # Review rounds: needs-fixes verdicts per PR.
    reviews = Counter(e.get("pr") for e in evs if e["kind"] == "pr.reviewed")
    fixes = Counter(e.get("pr") for e in evs if e["kind"] == "pr.reviewed" and e.get("verdict") == "needs fixes")
    rounds = [fixes[p] for p in reviews]

    # Quota: the hourly samples, per day, the resets seen, the window's last 24 h.
    q = [e for e in evs if e["kind"] == "quota.sample" and isinstance(e.get("week_pct"), (int, float))]
    qday = defaultdict(list)
    for e in q:
        qday[pday(e["_t"])].append(e["week_pct"])
    resets = [{"at": e["_t"].astimezone(PARIS).isoformat(timespec="minutes"), "week_pct_before": p["week_pct"]}
              for p, e in zip(q, q[1:]) if e["week_pct"] < p["week_pct"] - 5]
    tail = None
    if q:
        last, rst = q[-1], ts(q[-1].get("week_resets"))
        # Same week only: the reset each sample announced (its fraction of a second moves).
        same = lambda e: rst is None or ((r := ts(e.get("week_resets"))) is not None and abs((r - rst).total_seconds()) <= 3600)
        win = [e for e in q if e["_t"] >= last["_t"] - timedelta(hours=24) and same(e)]
        win = win[next((i for i in range(len(win) - 1, 0, -1) if win[i]["week_pct"] < win[i - 1]["week_pct"]), 0):]
        span = (win[-1]["_t"] - win[0]["_t"]).total_seconds() / 3600
        rate = (win[-1]["week_pct"] - win[0]["week_pct"]) / span if span >= 1 else None
        left = max(0.0, (rst - last["_t"]).total_seconds() / 3600) if rst else None
        tail = {"at": last["_t"].astimezone(PARIS).isoformat(timespec="minutes"), "week_pct": last["week_pct"],
                "rate_24h_pct_h": round(rate, 2) if rate is not None else None,
                "hours_to_reset": round(left, 1) if left is not None else None,
                "lost_at_reset_pct": round(max(0.0, 100 - last["week_pct"] - rate * left), 1)
                if rate is not None and left is not None else None}

    errs = Counter(re.sub(r"\d+", "N", e.get("detail", ""))[:80] for e in evs if e["kind"] == "tick.error")
    holds = Counter(pday(e["_t"]) for e in evs if e["kind"] == "tick.hold")
    days_list = [(first_day + timedelta(days=i)).isoformat() for i in range(days)]
    return {
        "window": {"end": end_day.isoformat(), "days": days, "from": start.isoformat(timespec="minutes"),
                   "to": stop.isoformat(timespec="minutes"), "events": len(evs)},
        "prs": {"by_day": [{"day": d, **{k: prs[d][k] for k in ("opened", "merged", "pushed", "reviewed")}} for d in days_list],
                "opened": sum(c["opened"] for c in prs.values()), "merged": merged,
                "closed": sum(c["closed"] for c in prs.values())},
        "cost_per_merged_pr_usd": {"all": round(total / merged, 2) if merged else None,
                                   "production": round(prod_cost / merged, 2) if merged else None},
        "sessions": {"by_family": {f: {"n": count[f], "cost_usd": round(cost[f], 2),
                                       "median_min": round(quantile(dur[f], .5) / 60, 1) if dur[f] else None,
                                       "production": f in PRODUCTION}
                                   for f in sorted(count, key=lambda f: -cost[f])},
                     "total_cost_usd": round(total, 2), "production_cost_usd": round(prod_cost, 2)},
        "occupation": {
            "families": list(PRODUCTION),
            "half_hours": slots, "idle": idle, "idle_pct": pct(idle, slots),
            "excluded_pause_or_hold": all_slots - slots,
            "all_half_hours": all_slots, "idle_pct_all": pct(all_idle, all_slots),   # pauses and holds included
            "by_day": [{"day": d, **by_day[d], "idle_pct": pct(by_day[d]["idle"], by_day[d]["slots"])}
                       for d in days_list if d in by_day],
            "by_paris_hour": [{"h": h, **by_hour[h], "idle_pct": pct(by_hour[h]["idle"], by_hour[h]["slots"])}
                              for h in range(24) if h in by_hour],
            "concurrency": {"median": quantile(conc, .5), "p90": quantile(conc, .9), "max": max(conc) if conc else None},
        },
        "long_builds": {"over_h": LONG_BUILD.total_seconds() / 3600, "n": len(long_builds), "sessions": long_builds[:15]},
        "review_rounds": {"prs_reviewed": len(reviews), "reviews": sum(reviews.values()),
                          "needs_fixes_median": quantile(rounds, .5), "needs_fixes_max": max(rounds) if rounds else None,
                          "needs_fixes_by_pr": {str(p): n for p, n in fixes.most_common(10)}},
        "quota": {"by_day": [{"day": d, "first": qday[d][0], "last": qday[d][-1], "max": max(qday[d])}
                             for d in days_list if qday[d]],
                  "resets_seen": resets, "window_end": tail, "now": usage_now()},
        "holds": {"n": sum(holds.values()), "by_day": dict(holds)},
        "pauses": {"n": sum(1 for e in evs if e["kind"] == "pause.on"),
                   "hours": round(sum((min(b, stop) - max(a, start)).total_seconds() for a, b in pauses
                                      if b > start and a < stop) / 3600, 1)},
        "tick_errors": {"n": sum(errs.values()), "by_detail": dict(errs.most_common(8))},
    }


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] != ["stats"]:
        sys.exit("usage: production.py stats [YYYY-MM-DD] [days]")
    print(json.dumps(stats(a[1] if len(a) > 1 else None, int(a[2]) if len(a) > 2 else 7), indent=1, ensure_ascii=False))
