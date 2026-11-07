"""_usage: the rules of bin/usage that the pure `limits` module does not hold (private to `ledger`).

The reading of the real quota, whether the cached one is still good, the rate of the last 24 h read off the
tick's own log, and the figures of `usage --json` and of its one-line summary. The pace verdict itself
(`usage check`'s codes) stays `limits.pace`.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Optional
from zoneinfo import ZoneInfo

from guildery.domain import limits

PARIS = ZoneInfo("Europe/Paris")
WEEK_S = 7 * 24 * 3600
SAMPLE_LINES = 20000          # the tail of tick.log that is read
_SAMPLE = re.compile(
    r"^(?P<t>[0-9]{4}-[0-9-]{5}T[0-9:]{8}[+-][0-9]{2}:[0-9]{2}) .*?"
    r"(?:week (?P<a>[0-9.]+)% used|(?P<b>[0-9.]+) % utilisés).* resets (?P<r>[0-9]{4}-[0-9-]{5}T[0-9]{2}:[0-9]{2})Z")


@dataclass(frozen=True)
class QuotaSource:
    """Where a reading comes from: `fetch()` the account's quota ({"five_hour": …, "seven_day": …}) or None
    when it cannot be had; `changed_since(epoch)` whether the credentials changed after that moment (another
    account, another quota)."""
    fetch: Callable[[], Optional[dict]]
    changed_since: Callable[[float], bool] = lambda epoch: False


@dataclass(frozen=True)
class UsageReport:
    """What `bin/usage` says. `data`: the cached reading with its pace figures (usage --json), None when the
    quota is unknown. `rc`: usage check's code (0 ok, 1 ahead of pace, 2 5-hour window full, 3 weekly hard
    cap, 4 unknown). `summary`: the one-line text. `fetched`: a new reading was taken; `fetch_failed`: one
    was tried and not had."""
    data: Optional[dict]
    rc: int
    summary: str
    fetched: bool = False
    fetch_failed: bool = False


def iso_epoch(s: Any) -> Optional[int]:
    """An ISO instant as epoch seconds (fraction dropped, `+00:00` as `Z`); None when it is not one."""
    if not isinstance(s, str):
        return None
    s = re.sub(r"\.[0-9]+", "", s, count=1)
    s = re.sub(r"\+00:00$", "Z", s)
    try:
        return int(datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
    except ValueError:
        return None


def is_fresh(raw: dict, now: float, ttl: float, credentials_changed: bool) -> bool:
    """The cached reading is still good: not older than `ttl`, the credentials unchanged since, and no window
    reset since (a 96 % reading from before a reset would re-pause the new week). A 5-hour window with no
    reset date has not started: nothing to pass."""
    fetched = raw.get("fetched_at")
    if not raw or credentials_changed or not _is_num(fetched) or now - fetched >= ttl:
        return False
    week = (iso_epoch(_get(raw, "seven_day", "resets_at") or "") or 0) > now
    five = _get(raw, "five_hour", "resets_at")
    return week and (five is None or (iso_epoch(five) or 0) > now)


def stamp(fetched: dict, now: float) -> dict:
    """A fetched quota as it is cached."""
    return {"fetched_at": int(now), "five_hour": fetched.get("five_hour"), "seven_day": fetched.get("seven_day")}


def samples(lines: Iterable[str]) -> list[tuple[float, float, float]]:
    """The readings the tick logged ("week 31.5% used … resets 2026-11-05T20:00Z", or the French line): (epoch of
    the line, % of the week used, epoch of the reset that reading announced)."""
    out = []
    for line in list(lines)[-SAMPLE_LINES:]:
        m = _SAMPLE.match(line)
        if not m:
            continue
        try:
            t = datetime.fromisoformat(m["t"]).timestamp()
            r = datetime.strptime(m["r"] + ":00Z", "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
            out.append((t, float(m["a"] or m["b"]), r))
        except ValueError:
            continue
    return out


def figures(raw: dict, readings: list[tuple[float, float, float]], now: float, snap: limits.Snapshot) -> Optional[dict]:
    """`usage --json`: the cached reading plus its pace (`limits.pace` on it, however old it is), the hours left,
    the rate of the current window and the share of the week lost at the reset if the last 24 h's rate goes on.
    The rate is taken on the current window only: readings announcing another reset (±1 h) or older than the
    last drop of the reading don't count; under 1 h of readings it is None. None: no reading."""
    reset = iso_epoch(_get(raw, "seven_day", "resets_at"))
    fetched, used = raw.get("fetched_at"), _get(raw, "seven_day", "utilization")
    if reset is None or not _is_num(fetched) or not _is_num(used):
        return None
    base = limits.pace(limits.Snapshot(
        now=now, quota=limits.Quota(week_used=used, resets_at=reset, fetched_at=fetched,
                                    five_hour_used=_five_used(raw)),
        limits=_unbounded(snap.limits), budget=snap.budget))
    start = reset - WEEK_S
    low = max(now - 86400, start)
    win: list[tuple[float, float]] = []
    for t, u in sorted([(t, u) for t, u, r in readings if low <= t < fetched and abs(r - reset) <= 3600]) + [(fetched, used)]:
        win = [(t, u)] if win and u < win[-1][1] else win + [(t, u)]
    span_h = (win[-1][0] - win[0][0]) / 3600
    rate = (win[-1][1] - win[0][1]) / span_h if span_h >= 1 else None
    left = max(0.0, (reset - now) / 3600)
    return {**raw, "week_used": used, "five_hour_used": _five_used(raw),
            "elapsed_h": base.elapsed_h, "allowance": base.allowance, "pace_h": base.pace_h,
            "resets_at": raw["seven_day"]["resets_at"], "hours_left": _tenth(left),
            "rate_pct_h": None if rate is None else _round(rate * 100) / 100,
            "rate_span_h": _tenth(span_h),
            "lost_at_reset": None if rate is None else _tenth(max(0.0, 100 - used - rate * left)),
            "stale_s": int(now - fetched)}


def summary(d: dict, week_note: str = "") -> str:
    """The human line of `usage`; `week_note`: the Director's budget instruction, already worded."""
    lost = "~? % perdus (rythme inconnu)" if d["lost_at_reset"] is None else f"~{_round(d['lost_at_reset'])} % perdus à ce rythme"
    ahead = " — AHEAD OF PACE" if d["week_used"] > d["allowance"] else " — on pace"
    paced = f" (paced over {_n(d['pace_h'])}h)" if d["pace_h"] < 168 else ""
    return (f"{_n(_tenth(d['week_used']))} % utilisés · {_round(d['hours_left'])} h avant le reset · {lost}"
            f" · {_n(d['allowance'])}% allowed at +{_n(d['elapsed_h'])}h{ahead}{paced}"
            f" · 5h window {_n(d['five_hour_used'])}% · resets {d['resets_at'][0:16]}Z{week_note}")


def budget_note(levels: Iterable[tuple[str, str, Optional[datetime]]]) -> str:
    """" · Director budget: week burn until Thu 21:00, 5h frugal until Fri 02:00 Paris" from the (label, mode, until)
    levels that are set; "" when none."""
    parts = [f"{label} {mode} until {until.astimezone(PARIS).strftime('%a %H:%M')}"
             for label, mode, until in levels if mode and until]
    return f" · Director budget: {', '.join(parts)} Paris" if parts else ""


# ---------------------------------------------------------------- numbers as jq prints them

def _round(x: float) -> int:
    return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))


def _tenth(x: float) -> float:
    return _round(x * 10) / 10


def _n(x: Any) -> str:
    """A JSON number as jq's string interpolation prints it (null as "null")."""
    if x is None:
        return "null"
    return str(int(x)) if float(x) == int(x) else str(x)


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _get(raw: dict, key: str, sub: str) -> Any:
    inner = raw.get(key)
    return inner.get(sub) if isinstance(inner, dict) else None


def _five_used(raw: dict) -> Optional[float]:
    v = _get(raw, "five_hour", "utilization")
    return v if _is_num(v) else None


def _unbounded(lim: limits.Limits) -> limits.Limits:
    """The same limits with no staleness: the figures of a reading are given however old it is."""
    return limits.Limits(weekly_hard_pct=lim.weekly_hard_pct, five_hour_hold_pct=lim.five_hour_hold_pct,
                         five_hour_frugal_pct=lim.five_hour_frugal_pct, stale_s=math.inf, pace_until=lim.pace_until)


ENDPOINT = "https://api.anthropic.com/api/oauth/usage"


def real_source(creds: Path, env: Mapping[str, str]) -> QuotaSource:
    """The account's quota from the OAuth usage endpoint Claude Code's /usage reads, with the token Claude Code keeps in `creds` or,
    no such file (macOS), in the Keychain entry « Claude Code-credentials » (read with `security`). Through curl and security, as ever."""
    def changed_since(epoch: float) -> bool:
        try:
            return creds.stat().st_mtime > epoch
        except OSError:
            return False

    def token() -> Optional[str]:
        try:
            if creds.exists():
                text = creds.read_text()
            elif shutil.which("security", path=env.get("PATH")):
                p = subprocess.run(["security", "find-generic-password", "-s", "Claude Code-credentials", "-w"],
                                   capture_output=True, text=True, env=dict(env), timeout=30)
                if p.returncode:
                    return None
                text = p.stdout
            else:
                return None
            tok = json.loads(text)["claudeAiOauth"]["accessToken"]
            return tok if isinstance(tok, str) and tok else None
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            return None

    def fetch() -> Optional[dict]:
        tok = token()
        if not tok:
            return None
        try:
            p = subprocess.run(["curl", "-fsS", "-m", "15", ENDPOINT, "-H", f"Authorization: Bearer {tok}",
                                "-H", "anthropic-beta: oauth-2025-04-20"],
                               capture_output=True, text=True, env=dict(env), timeout=30, stdin=subprocess.DEVNULL)
            got = json.loads(p.stdout) if p.returncode == 0 else None
        except (OSError, ValueError, subprocess.SubprocessError):
            return None
        return got if isinstance(got, dict) else None

    return QuotaSource(fetch=fetch, changed_since=changed_since)
