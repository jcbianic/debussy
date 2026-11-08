"""ux — the Director's use of the console, the input of its own UI/UX proposals.

The console v1's page (retired 2026-11-06; the v2 records no such log) recorded what he does there, never what he
writes: page loads (device), tab views, how long he stayed and how many screens
he scrolled there (scr: the window's and any scrolling box's vertical distance
after a gesture of his, over the window's height), clicks on buttons and links
(their label, digits masked, and the section they sit in), drawers opened (the
card's kind), API errors (endpoint and the server's
message). bin/console's POST /api/ux hands each batch to record(); one JSON
line per event in memory/log/ux/<YYYY-MM-DD>.jsonl (Paris day, git-ignored
like the event log). The Director turns it off per device (Analytics sub-tab).

stats() is what reads it: the console's Analytics sub-tab (key `usage`), the
weekly retro (bin/compact) and AIOps's UX proposals (departments/ops/charter.md).
With a tab, the views (time, screens scrolled), bounces, long scrolls (views of
more than LONG_SCR screens, per device), clicks (and their repeats),
back-and-forths and drawers opened keep only that tab; by_day and by_hour always
cover the window.

  python3 bin/lib/ux.py stats [YYYY-MM-DD] [days] [tab]
"""
import json
import re
import sys
import threading
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
DIR = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "memory/log/ux"
KINDS = ("load", "view", "click", "open", "error")
MAX_BATCH = 200
BOUNCE_MS = 4000      # a view this short: not what he was looking for
RAGE = (3, 2.0)       # this many clicks on one target within this many seconds
RETURN_S = 20         # A → B → A within this long: looking for something
LONG_SCR = 5          # a view scrolled over this many screens: hard to find what he wanted
_LOCK = threading.Lock()


def _txt(s, n: int) -> str:
    """One line, digits masked (PR numbers, versions, counts): a label, not content."""
    return re.sub(r"\d+", "N", re.sub(r"\s+", " ", str(s or ""))).strip()[:n]


def _ts(s) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else None
    except ValueError:
        return None


def record(events, device: str = "") -> int:
    """Appends a batch from the page; returns how many lines were kept. The
    page's clock dates an event unless it is off by more than a day."""
    if not isinstance(events, list):
        raise ValueError("events: une liste")
    now = datetime.now(PARIS)
    dev = "mobile" if device == "mobile" else "desktop"
    lines: dict[str, list[str]] = defaultdict(list)
    for e in events[:MAX_BATCH]:
        if not isinstance(e, dict) or e.get("k") not in KINDS:
            continue
        at = _ts(e.get("at"))
        at = at.astimezone(PARIS) if at and abs((now - at).total_seconds()) < 86400 else now
        row = {"ts": at.isoformat(timespec="milliseconds"), "k": e["k"], "dev": dev, "tab": _txt(e.get("tab"), 40)}
        if e["k"] == "view":
            try:
                row["ms"] = max(0, min(int(e.get("ms") or 0), 6 * 3600_000))
            except (TypeError, ValueError):
                continue
            if "scr" in e:   # screens scrolled; absent from views logged before it existed
                try:
                    row["scr"] = round(max(0.0, min(float(e["scr"]), 500.0)), 1)
                except (TypeError, ValueError):
                    pass
        elif e["k"] == "click":
            row |= {"label": _txt(e.get("label"), 40), "area": _txt(e.get("area"), 40)}
            if not row["label"]:
                continue
        elif e["k"] == "open":
            row["what"] = _txt(e.get("what"), 20)
        elif e["k"] == "error":
            row |= {"path": _txt(e.get("path"), 40), "msg": _txt(e.get("msg"), 120)}
        lines[at.date().isoformat()].append(json.dumps(row, ensure_ascii=False))
    with _LOCK:
        DIR.mkdir(parents=True, exist_ok=True)
        for day, ls in lines.items():
            with (DIR / f"{day}.jsonl").open("a") as f:
                f.write("\n".join(ls) + "\n")
    return sum(len(ls) for ls in lines.values())


def _load(day: str, days: int) -> list[dict]:
    end = datetime.fromisoformat(day).date()
    out = []
    for i in range(days):
        try:
            text = (DIR / f"{(end - timedelta(days=i)).isoformat()}.jsonl").read_text()
        except OSError:
            continue
        for line in text.splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if isinstance(e, dict) and _ts(e.get("ts")):
                out.append(e)
    out.sort(key=lambda e: e["ts"])
    return out


def _minutes(views, start: datetime, end: datetime):
    """Each view's time split over the Paris days and hours it spans (it is
    recorded when it ends), clipped to [start, end): (day, hour, minutes)."""
    for e in views:
        ts = _ts(e["ts"])
        t, t1 = max(ts - timedelta(milliseconds=e.get("ms") or 0), start), min(ts, end)
        while t < t1:   # hour by hour in UTC: Paris's offsets are whole hours, its DST days aren't 24 h
            nxt = min(t.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1), t1)
            p = t.astimezone(PARIS)
            yield p.date().isoformat(), p.hour, (nxt - t).total_seconds() / 60
            t = nxt


def stats(day: str | None = None, days: int = 7, tab: str | None = None) -> dict:
    day = day or datetime.now(PARIS).date().isoformat()
    evs = _load(day, days)
    all_views = [e for e in evs if e["k"] == "view"]
    mine = (lambda e: (e.get("tab") or "?") == tab) if tab else (lambda e: True)   # noqa: E731
    views = [e for e in all_views if mine(e)]
    clicks = [e for e in evs if e["k"] == "click" and mine(e)]
    per_tab: dict[str, list[int]] = defaultdict(list)
    per_scr: dict[str, list[float]] = defaultdict(list)
    for e in views:
        per_tab[e.get("tab") or "?"].append(e.get("ms") or 0)
        if isinstance(e.get("scr"), (int, float)):
            per_scr[e.get("tab") or "?"].append(e["scr"])
    def scr(s):   # screens per view: unknown on a tab whose views all predate it
        return {"scr_total": round(sum(s), 1), "scr_median": sorted(s)[len(s) // 2]} if s \
            else {"scr_total": None, "scr_median": None}
    view_stats = {t: {"n": len(ms), "total_min": round(sum(ms) / 60000, 1),
                      "median_s": round(sorted(ms)[len(ms) // 2] / 1000, 1)} | scr(per_scr.get(t))
                  for t, ms in sorted(per_tab.items(), key=lambda x: -sum(x[1]))}
    long_scrolls = Counter((e.get("tab") or "?", e.get("dev") or "?") for e in views
                           if isinstance(e.get("scr"), (int, float)) and e["scr"] > LONG_SCR)
    bounces = Counter(e.get("tab") or "?" for e in views if (e.get("ms") or 0) < BOUNCE_MS)
    key = lambda e: (e.get("tab") or "", e.get("area") or "", e.get("label") or "")   # noqa: E731
    # Rage: RAGE[0] clicks on one target within RAGE[1] seconds, counted once per burst.
    rage, recent = Counter(), defaultdict(list)
    for e in clicks:
        k, t = key(e), _ts(e["ts"])
        burst = [x for x in recent[k] if (t - x).total_seconds() <= RAGE[1]] + [t]
        recent[k] = burst
        if len(burst) == RAGE[0]:
            rage[k] += 1
    # Back and forth: A → B → A, the return within RETURN_S of leaving A.
    seq = [(e.get("tab") or "?", _ts(e["ts"]), e.get("ms") or 0) for e in all_views]
    bf = Counter()
    for (a, ta, _), (b, tb, msb), (c, _, _) in zip(seq, seq[1:], seq[2:]):
        if a == c and a != b and msb <= RETURN_S * 1000 and (not tab or tab in (a, b)):
            bf[(a, b)] += 1
    errors = Counter((e.get("path") or "", e.get("msg") or "") for e in evs if e["k"] == "error")
    rows = lambda c, names, n: [dict(zip(names, k)) | {"n": v} for k, v in c.most_common(n)]   # noqa: E731
    # The window, day by day and hour by hour (Paris), whatever the tab.
    end = datetime.fromisoformat(day).date()
    span = [(end - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]
    t0 = datetime.fromisoformat(span[0]).replace(tzinfo=PARIS)
    t1 = datetime.fromisoformat((end + timedelta(days=1)).isoformat()).replace(tzinfo=PARIS)
    by_day = {d: {"day": d, "events": 0, "view_min": 0.0, "loads": 0} for d in span}
    by_hour = [0.0] * 24
    for e in evs:
        d = by_day.get(_ts(e["ts"]).astimezone(PARIS).date().isoformat())
        if d:
            d["events"] += 1
            d["loads"] += e["k"] == "load"
    for d, h, m in _minutes(all_views, t0, t1):
        if d in by_day:
            by_day[d]["view_min"] += m
            by_hour[h] += m
    for d in by_day.values():
        d["view_min"] = round(d["view_min"], 1)
    return {
        "window": {"end": day, "days": days, "events": len(evs),
                   "first": evs[0]["ts"] if evs else None, "last": evs[-1]["ts"] if evs else None},
        "loads": sum(e["k"] == "load" for e in evs),
        "devices": dict(Counter(e.get("dev") or "?" for e in evs if e["k"] == "load")),
        "views": view_stats,
        "bounces": dict(bounces.most_common()),
        "opens": dict(Counter(e.get("what") or "?" for e in evs if e["k"] == "open" and mine(e)).most_common()),
        "clicks": rows(Counter(map(key, clicks)), ("tab", "area", "label"), 200 if tab else 25),
        "rage": rows(rage, ("tab", "area", "label"), 10),
        "errors": rows(errors, ("path", "msg"), 10),
        "back_and_forth": rows(bf, ("a", "b"), 10),
        "long_scrolls": rows(long_scrolls, ("tab", "dev"), 10),
        "by_day": list(by_day.values()),
        "by_hour": [round(m, 1) for m in by_hour],
    }


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] != ["stats"]:
        sys.exit("usage: ux.py stats [YYYY-MM-DD] [days] [tab]")
    print(json.dumps(stats(a[1] if len(a) > 1 else None, int(a[2]) if len(a) > 2 else 7, a[3] if len(a) > 3 else None),
                     indent=1, ensure_ascii=False))
