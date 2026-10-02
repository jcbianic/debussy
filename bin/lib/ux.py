"""ux — the Director's use of the console, the input of its own UI/UX proposals.

The page (bridge/console/index.html) records what he does there, never what he
writes: page loads (device), tab views and how long he stayed, clicks on
buttons and links (their label, digits masked, and the section they sit in),
drawers opened (the card's kind), API errors (endpoint and the server's
message). bin/console's POST /api/ux hands each batch to record(); one JSON
line per event in memory/log/ux/<YYYY-MM-DD>.jsonl (Paris day, git-ignored
like the event log). The Director turns it off per device (Usage sub-tab).

stats() is what reads it: the console's Usage sub-tab, the weekly retro
(bin/compact) and AIOps's UX proposals (departments/ops/charter.md).

  python3 bin/lib/ux.py stats [YYYY-MM-DD] [days]
"""
import json
import re
import sys
import threading
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
DIR = Path(__file__).resolve().parents[2] / "memory/log/ux"
KINDS = ("load", "view", "click", "open", "error")
MAX_BATCH = 200
BOUNCE_MS = 4000      # a view this short: not what he was looking for
RAGE = (3, 2.0)       # this many clicks on one target within this many seconds
RETURN_S = 20         # A → B → A within this long: looking for something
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


def stats(day: str | None = None, days: int = 7) -> dict:
    day = day or datetime.now(PARIS).date().isoformat()
    evs = _load(day, days)
    views = [e for e in evs if e["k"] == "view"]
    clicks = [e for e in evs if e["k"] == "click"]
    per_tab: dict[str, list[int]] = defaultdict(list)
    for e in views:
        per_tab[e.get("tab") or "?"].append(e.get("ms") or 0)
    view_stats = {t: {"n": len(ms), "total_min": round(sum(ms) / 60000, 1),
                      "median_s": round(sorted(ms)[len(ms) // 2] / 1000, 1)}
                  for t, ms in sorted(per_tab.items(), key=lambda x: -sum(x[1]))}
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
    seq = [(e.get("tab") or "?", _ts(e["ts"]), e.get("ms") or 0) for e in views]
    bf = Counter()
    for (a, ta, _), (b, tb, msb), (c, _, _) in zip(seq, seq[1:], seq[2:]):
        if a == c and a != b and msb <= RETURN_S * 1000:
            bf[(a, b)] += 1
    errors = Counter((e.get("path") or "", e.get("msg") or "") for e in evs if e["k"] == "error")
    rows = lambda c, names, n: [dict(zip(names, k)) | {"n": v} for k, v in c.most_common(n)]   # noqa: E731
    return {
        "window": {"end": day, "days": days, "events": len(evs),
                   "first": evs[0]["ts"] if evs else None, "last": evs[-1]["ts"] if evs else None},
        "loads": sum(e["k"] == "load" for e in evs),
        "devices": dict(Counter(e.get("dev") or "?" for e in evs if e["k"] == "load")),
        "views": view_stats,
        "bounces": dict(bounces.most_common()),
        "opens": dict(Counter(e.get("what") or "?" for e in evs if e["k"] == "open").most_common()),
        "clicks": rows(Counter(map(key, clicks)), ("tab", "area", "label"), 25),
        "rage": rows(rage, ("tab", "area", "label"), 10),
        "errors": rows(errors, ("path", "msg"), 10),
        "back_and_forth": rows(bf, ("a", "b"), 10),
    }


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] != ["stats"]:
        sys.exit("usage: ux.py stats [YYYY-MM-DD] [days]")
    print(json.dumps(stats(a[1] if len(a) > 1 else None, int(a[2]) if len(a) > 2 else 7), indent=1, ensure_ascii=False))
