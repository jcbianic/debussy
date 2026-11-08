"""production — the factory's throughput and quota, the input of the production analyst.

Deterministic, no LLM: reads memory/log/events/ (bin/observe) and bin/usage
--json, and computes what the production analyst (bin/compact production,
core/prompts/production-analyst.md) interprets: PRs opened and merged per
day, cost per merged PR, sessions and cost per family, how busy production was
(half-hours with no build/release/review/split/demo/shaper session running, per
Paris day and per Paris hour, leaving out the half-hours in pause, in a quota
hard stop or in an hour with a tick.hold), its concurrency, the build sessions
over 3 h, the needs-fixes rounds per PR, the quota curve (week_pct per day, 24 h
rate, projected loss at the reset), the holds, the pauses and, apart, the
quota's hard stops, the tick's errors, the immobile cards (stalls():
how long each item the governor's drive verdicts leave waits on the same
waiting_on, from bin/observe's drive.verdict events; the improve-* cards not
landed after 12 h or with a failed/lost run), and the machine (host(): the
hourly host.sample events by number of chantiers running, the saturated hours
and the idle ones).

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
HOME = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))   # the guildery package (src/)
from guildery.repository.settings import Settings  # noqa: E402
EVENTS = HOME / "memory/log/events"
PRODUCTION = ("build", "release", "review", "split", "demo", "shaper")   # session families that produce
SLOT = timedelta(minutes=30)
LONG_BUILD = timedelta(hours=3)
STALL_LOOKBACK = timedelta(days=30)   # how far back a wait or an improve card is followed, before the window
STALL_TOP = 15
STALL_LONG = timedelta(hours=24)
IMPROVE_STALE = timedelta(hours=12)
STALL_KINDS = ("drive.verdict", "pr.opened", "pr.pushed", "pr.reviewed", "pr.merged", "pr.closed",
               "session.start", "session.end", "land.ok", "card.delivered")
HOST_TIERS = (("0", 0, 0), ("1-2", 1, 2), ("3-4", 3, 4), ("5+", 5, None))   # chantiers running at a host.sample
HOST_WAIT_MAX = 30   # cpu_wait_pct over it: a saturated hour (the CPUs wait on the disk or the swap)
HOST_TOP = 15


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


def spans(evs: list[dict], on_kind: str, off_kind: str, stop: datetime) -> list[tuple]:
    """A switch's on → off intervals from its events (still on: until `stop`)."""
    out, on = [], None
    for e in evs:
        if e["kind"] == on_kind and on is None:
            on = e["_t"]
        elif e["kind"] == off_kind and on is not None:
            out.append((on, e["_t"]))
            on = None
    if on is not None:
        out.append((on, stop))
    return out


def span_hours(sp: list[tuple], start: datetime, stop: datetime) -> float:
    """Hours of these intervals inside [start, stop)."""
    return round(sum((min(b, stop) - max(a, start)).total_seconds() for a, b in sp if b > start and a < stop) / 3600, 1)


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


def conf_load_max() -> float:
    """DRIVE_LOAD_PER_CORE_MAX of guildery.conf (the drive's own load ceiling), default 3."""
    try:
        return float(Settings.load(HOME).get("DRIVE_LOAD_PER_CORE_MAX"))
    except (OSError, ValueError):
        return 3.0


def item_keys(item) -> list[str]:
    """The keys a verdict's `item` stands for: each #n of it (a grouped « #2215 #2213 »
    is two PRs), else the item itself, spaces collapsed (a release, a card)."""
    ns = re.findall(r"#(\d+)", str(item or ""))
    if ns:
        return [f"#{n}" for n in dict.fromkeys(ns)]
    k = " ".join(str(item or "").split())
    return [k] if k else []


def hours(d: timedelta) -> float:
    return round(d.total_seconds() / 3600, 1)


def stalls(evs: list[dict], start: datetime, stop: datetime) -> dict:
    """The immobile cards, from the events in time order (STALL_LOOKBACK before
    the window). A wait is an item of the drive verdicts' `left` on the same
    `waiting_on` from verdict to verdict: it starts at the first verdict that
    lists it so, and ends at the verdict that drops it (`left`) or names another
    waiting_on (`changed`, a new wait starts), or when its PR is merged or
    closed (a merged PR still listed starts no wait). `by_waiting_on` sums the
    waits' hours inside [start, stop); `longest` gives their whole length."""
    state, last_pr, cur, eps, verdicts = {}, {}, {}, [], []
    runs, landed, first_land = defaultdict(list), set(), None
    for e in evs:
        t, k = e["_t"], e["kind"]
        if t >= stop:
            break
        if k.startswith("pr.") and str(e.get("pr", "")).isdigit():
            n = str(e["pr"])
            last_pr[n] = t
            if k in ("pr.opened", "pr.merged", "pr.closed"):
                state[n] = {"pr.opened": "open", "pr.merged": "merged", "pr.closed": "closed"}[k]
                if k != "pr.opened" and f"#{n}" in cur:
                    eps.append(cur.pop(f"#{n}") | {"until": t, "end": state[n]})
        elif k == "drive.verdict":
            verdicts.append(t)
            new = {}
            for row in e.get("left") or []:
                if not isinstance(row, dict):
                    continue
                w = str(row.get("waiting_on") or "?")
                for key in item_keys(row.get("item")):
                    if key in new or (key[0] == "#" and state.get(key[1:]) in ("merged", "closed")):
                        continue
                    ep = cur.get(key)
                    if not ep or ep["waiting_on"] != w:
                        ep = {"item": key, "waiting_on": w, "since": t}
                    new[key] = ep | {"why": str(row.get("why") or "")[:120]}
            for key, ep in cur.items():
                if key not in new or new[key]["since"] != ep["since"]:
                    eps.append(ep | {"until": t, "end": "changed" if key in new else "left"})
            cur = new
        elif k in ("land.ok", "card.delivered"):
            landed.add(e.get("slug"))
            first_land = first_land or t
        elif k.startswith("session.") and (e.get("role") or "").startswith("improve-"):
            rs = runs[e["role"]]
            r = next((r for r in rs if r["id"] == e.get("id") and r["b"] is None), None)
            if k == "session.start" and not r:
                rs.append({"id": e.get("id"), "a": t, "b": None, "status": "running"})
            elif k == "session.end":
                if not r:   # its start is before the events read
                    r = {"id": e.get("id"), "a": t - timedelta(seconds=e.get("duration_s") or 0), "b": None}
                    rs.append(r)
                r |= {"b": t, "status": e.get("status")}
    eps += [ep | {"until": stop, "end": None} for ep in cur.values()]

    seen = [ep for ep in eps if ep["until"] > start]
    by_w = defaultdict(lambda: {"hours": 0.0, "episodes": 0, "over_24h": 0})
    for ep in seen:
        b = by_w[ep["waiting_on"]]
        b["hours"] += (min(ep["until"], stop) - max(ep["since"], start)).total_seconds() / 3600
        b["episodes"] += 1
        b["over_24h"] += ep["until"] - ep["since"] > STALL_LONG
    longest = [{"item": ep["item"], "waiting_on": ep["waiting_on"], "why": ep["why"],
                "since": ep["since"].astimezone(PARIS).isoformat(timespec="minutes"),
                "hours": hours(ep["until"] - ep["since"]), "ongoing": ep["end"] is None, "end": ep["end"],
                "pr_state": state.get(ep["item"][1:]) if ep["item"][0] == "#" else None,
                "hours_since_pr_event": hours(stop - last_pr[ep["item"][1:]])
                if ep["item"][0] == "#" and ep["item"][1:] in last_pr else None}
               for ep in sorted(seen, key=lambda ep: ep["since"] - ep["until"])[:STALL_TOP]]

    # Auto-amélioration cards: an improve-<id> run seen and no land.ok for it; a
    # run done before bin/land landed anything (first land.ok) was landed by hand.
    cards = []
    for role, rs in runs.items():
        last = max(rs, key=lambda r: r["a"])
        if role in landed or (last["status"] == "done" and (first_land is None or last["b"] < first_land)):
            continue
        if last["status"] != "running" and max(r["b"] or r["a"] for r in rs) < start:
            continue   # nothing in the window: closed on the board, most likely
        first, bad = min(r["a"] for r in rs), sum(r["status"] in ("failed", "lost") for r in rs)
        if stop - first > IMPROVE_STALE or bad:
            cards.append({"card": role[len("improve-"):], "since": first.astimezone(PARIS).isoformat(timespec="minutes"),
                          "hours": hours(stop - first), "status": last["status"], "runs": len(rs), "failed_or_lost": bad})
    cards.sort(key=lambda c: -c["hours"])
    return {
        "verdicts": sum(start <= t for t in verdicts),
        "last_verdict": verdicts[-1].astimezone(PARIS).isoformat(timespec="minutes") if verdicts else None,
        "left_now": len(cur),
        "by_waiting_on": {w: b | {"hours": round(b["hours"], 1)} for w, b in sorted(by_w.items(), key=lambda x: -x[1]["hours"])},
        "guildery_hours": round(sum(b["hours"] for w, b in by_w.items() if w != "director"), 1),
        "longest": longest,
        "improve_cards": {"stale_after_h": hours(IMPROVE_STALE), "n": len(cards), "cards": cards[:STALL_TOP]},
    }


def host(samples: list[dict], stopped: list[tuple], hold_hours: set, load_max: float) -> dict:
    """The machine, from the window's host.sample events (bin/observe, hourly, `workers`
    the chantiers running): per tier of chantiers, the median and p90 of cpu_wait_pct,
    load per core and swap_pct; the saturated hours (cpu_wait_pct > HOST_WAIT_MAX or load
    per core > load_max) by tier; the idle hours (no chantier, outside a pause, a quota
    hard stop or an hour with a tick.hold). A measure absent from a sample is left out."""
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)   # noqa: E731
    keys = ("cpu_wait_pct", "load_per_core", "swap_pct")
    tiers = {name: {"n": 0, **{k: [] for k in keys}} for name, _, _ in HOST_TIERS}
    sat, sat_by, idle_by = [], Counter(), Counter()
    for e in samples:
        w = e.get("workers") if num(e.get("workers")) else None
        tier = next((name for name, lo, hi in HOST_TIERS if w is not None and w >= lo and (hi is None or w <= hi)), None)
        m = {}
        if num(e.get("cpu_wait_pct")):
            m["cpu_wait_pct"] = e["cpu_wait_pct"]
        if num(e.get("load")) and num(e.get("cores")) and e["cores"] > 0:
            m["load_per_core"] = round(e["load"] / e["cores"], 2)
        if num(e.get("swap_pct")):
            m["swap_pct"] = e["swap_pct"]
        if tier:
            tiers[tier]["n"] += 1
            for k, v in m.items():
                tiers[tier][k].append(v)
        loc = e["_t"].astimezone(PARIS)
        if m.get("cpu_wait_pct", 0) > HOST_WAIT_MAX or m.get("load_per_core", 0) > load_max:
            sat_by[tier or "?"] += 1
            sat.append({"at": loc.isoformat(timespec="minutes"), "workers": w, **m})
        if w == 0 and loc.replace(minute=0, second=0, microsecond=0) not in hold_hours \
                and not any(a <= e["_t"] < b for a, b in stopped):
            idle_by[loc.date().isoformat()] += 1
    q = lambda xs: {"median": quantile(xs, .5), "p90": quantile(xs, .9)} if xs else None   # noqa: E731
    return {
        "samples": len(samples),
        "by_workers": {name: {"n": t["n"], **{k: q(t[k]) for k in keys}} for name, t in tiers.items() if t["n"]},
        "saturated": {"cpu_wait_pct_over": HOST_WAIT_MAX, "load_per_core_over": load_max,
                      "hours": len(sat), "by_workers": dict(sat_by),
                      "worst": sorted(sat, key=lambda s: -s.get("cpu_wait_pct", 0))[:HOST_TOP]},
        "idle": {"hours": sum(idle_by.values()), "by_day": dict(sorted(idle_by.items()))},
    }


def stats(day: str | None = None, days: int = 7) -> dict:
    now = datetime.now(PARIS)
    end_day = datetime.fromisoformat(day).date() if day else now.date()
    first_day = end_day - timedelta(days=days - 1)
    start = datetime(first_day.year, first_day.month, first_day.day, tzinfo=PARIS)
    stop = min(now, datetime(end_day.year, end_day.month, end_day.day, tzinfo=PARIS) + timedelta(days=1))
    # A day on each side: sessions started before the window, ended after it.
    every = load(first_day - timedelta(days=1), end_day + timedelta(days=1))
    evs = [e for e in every if start <= e["_t"] < stop]
    hist = [e for e in load(first_day - STALL_LOOKBACK, end_day) if e["kind"] in STALL_KINDS]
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

    # Pauses (operating/PAUSE) and the quota's hard stops (runtime/quota.hardstop)
    # as intervals, holds as the Paris hours they fell in.
    pauses = spans(every, "pause.on", "pause.off", stop)
    hardstops = spans(every, "quota.hardstop.on", "quota.hardstop.off", stop)
    stopped = pauses + hardstops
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
        if loc.replace(minute=0, second=0, microsecond=0) in hold_hours or any(a < u and b > t for a, b in stopped):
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
            "excluded_pause_or_hold": all_slots - slots,   # quota hard stops included
            "all_half_hours": all_slots, "idle_pct_all": pct(all_idle, all_slots),   # pauses, hard stops and holds included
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
        "pauses": {"n": sum(1 for e in evs if e["kind"] == "pause.on"), "hours": span_hours(pauses, start, stop)},
        "hardstops": {"n": sum(1 for e in evs if e["kind"] == "quota.hardstop.on"), "hours": span_hours(hardstops, start, stop)},
        "tick_errors": {"n": sum(errs.values()), "by_detail": dict(errs.most_common(8))},
        "stalls": stalls(hist, start, stop),
        "host": host([e for e in evs if e["kind"] == "host.sample"], stopped, hold_hours, conf_load_max()),
    }


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] != ["stats"]:
        sys.exit("usage: production.py stats [YYYY-MM-DD] [days]")
    print(json.dumps(stats(a[1] if len(a) > 1 else None, int(a[2]) if len(a) > 2 else 7), indent=1, ensure_ascii=False))
