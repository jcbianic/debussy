"""launch_watch — sessions no longer start (proposal 2026-10-31-d7).

On 2026-10-31 omp lost its Anthropic key: every session died within a second
(0 turn, $0) and the tick woke the governor 17 to 23 times an hour, for 13 h,
without anyone being told. This reads the session records of the last
WINDOW_H hours and says which roles are in a launch outage; bin/tick, step 6,
holds the governor's ops wake on it and notifies the Director once.

    python3 bin/lib/launch_watch.py [--role R] [--now WHEN] [--home DIR]

One JSON line per role in outage (only R's with --role), nothing otherwise:
  {"role", "error", "help", "deaths", "since", "last", "next_try",
   "touched": [{"role", "deaths"}, …]}   (times in epoch seconds)

- A launch death: a record with status failed, 0 turn, and DEATH_S seconds or
  less between started_at and ended_at. Its error: for a Claude Code session
  (`agent: claude`, proposal 2026-10-31-d14), the text of the failed `result`
  of runtime/logs/<id>.jsonl (« Not logged in · Please run /login », on stdout,
  nothing on stderr; bin/guildery records no turn when no model answered), its
  first line and the next one as help. Otherwise, or without one, the first
  `error:` line of runtime/logs/<id>.err (else its last non-empty line), and the
  non-empty line after it (omp's help); nothing else of either file is quoted.
  Neither: not a death.
- An outage: a role's last OUTAGE_N sessions are launch deaths with the same
  error. A session running or that held (a turn, or over DEATH_S), or another
  error, resets the count.
- Next try: the last death's end + min(15, 5 × (n − 2)) minutes: 5, 10, then 15.
- touched: every role whose last sessions are launch deaths of that error.
- An unreadable record, or one without a field this needs, in the window: no
  outage at all (never worse than without this guard).
WHEN: epoch seconds or an ISO date (default: now), to replay a past day; the
home: --home, else $GUILDERY_HOME, else this tree. Read-only.
"""
import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

WINDOW_H = 2
DEATH_S = 10
OUTAGE_N = 3
ERROR_LINE = re.compile(r"^\s*error:")


class Unreadable(Exception):
    pass


def _epoch(value) -> float:
    if not isinstance(value, str):
        raise Unreadable(value)
    try:
        return datetime.fromisoformat(value).timestamp()
    except ValueError as e:
        raise Unreadable(value) from e


def _help(lines: list[str], at: int) -> tuple[str, str]:
    return lines[at], next((l for l in lines[at + 1:] if l), "")


def stream_error(events: Path) -> tuple[str, str] | None:
    """(error, help) from a Claude Code run's failed `result` event, or None."""
    try:
        raw = events.read_text(errors="replace").splitlines()
    except OSError:
        return None
    for line in reversed(raw):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict) and e.get("type") == "result":
            text = e.get("result") if e.get("is_error") else None
            lines = [l.strip() for l in text.splitlines()] if isinstance(text, str) else []
            at = next((i for i, l in enumerate(lines) if l), None)
            return None if at is None else _help(lines, at)
    return None


def launch_error(err: Path) -> tuple[str, str] | None:
    """(error, help) from a session's .err, or None when there is none to read."""
    try:
        lines = [l.strip() for l in err.read_text(errors="replace").splitlines()]
    except OSError:
        return None
    at = next((i for i, l in enumerate(lines) if ERROR_LINE.match(l)), None)
    if at is None:
        at = next((i for i in range(len(lines) - 1, -1, -1) if lines[i]), None)
        if at is None:
            return None
    return _help(lines, at)


def records(sessions: Path, now: float) -> list[dict]:
    """The records started in the window up to `now`, oldest first. Unreadable
    raised by any record of the window that can't be read."""
    since = now - WINDOW_H * 3600
    out = []
    try:
        entries = list(os.scandir(sessions))
    except OSError:
        return []
    for e in entries:
        if not e.name.endswith(".json"):
            continue
        try:
            # A record is written at its start and its end: older than the window, skipped unread.
            if e.stat().st_mtime < since:
                continue
            r = json.loads(Path(e.path).read_text())
        except (OSError, ValueError) as err:
            raise Unreadable(e.name) from err
        if not isinstance(r, dict) or not isinstance(r.get("role"), str) or not isinstance(r.get("id"), str):
            raise Unreadable(e.name)
        start = _epoch(r.get("started_at"))
        if since <= start <= now:
            out.append({**r, "_start": start})
    return sorted(out, key=lambda r: r["_start"])


def death(r: dict, logs: Path, now: float) -> dict | None:
    """The launch death `r` is at `now` ({end, error, help}), or None."""
    if r.get("status") != "failed" or r.get("turns") != 0 or not r.get("ended_at"):
        return None
    end = _epoch(r["ended_at"])
    if end > now or not 0 <= end - r["_start"] <= DEATH_S:
        return None
    err = (r.get("agent") == "claude" and stream_error(logs / f"{r['id']}.jsonl")) or launch_error(logs / f"{r['id']}.err")
    if err is None:
        return None
    return {"end": end, "error": err[0], "help": err[1]}


def streaks(home: Path, now: float) -> dict:
    """Per role, its current run of launch deaths of one error, newest first."""
    by_role: dict[str, list[dict]] = {}
    for r in records(home / "runtime/sessions", now):
        by_role.setdefault(r["role"], []).append(r)
    out = {}
    for role, rs in by_role.items():
        run = []
        for r in reversed(rs):
            d = death(r, home / "runtime/logs", now)
            if d is None or (run and d["error"] != run[0]["error"]):
                break
            run.append(d)
        if run:
            out[role] = run
    return out


def outages(home: Path, now: float) -> list[dict]:
    try:
        runs = streaks(home, now)
    except Unreadable:
        return []
    out = []
    for role, run in sorted(runs.items()):
        n = len(run)
        if n < OUTAGE_N:
            continue
        error = run[0]["error"]
        out.append({"role": role, "error": error, "help": run[0]["help"], "deaths": n,
                    "since": int(run[-1]["end"]), "last": int(run[0]["end"]),
                    "next_try": int(run[0]["end"] + min(15, 5 * (n - 2)) * 60),
                    "touched": [{"role": o, "deaths": len(r)} for o, r in sorted(runs.items())
                                if r[0]["error"] == error]})
    return out


def _when(s: str) -> float:
    try:
        return float(s)
    except ValueError:
        return datetime.fromisoformat(s).timestamp()


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Roles whose sessions die at launch.")
    p.add_argument("--role")
    p.add_argument("--now", type=_when, default=None)
    p.add_argument("--home", default=os.environ.get("GUILDERY_HOME") or str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])))
    a = p.parse_args(argv)
    now = time.time() if a.now is None else a.now
    for o in outages(Path(a.home), now):
        if a.role is None or o["role"] == a.role:
            print(json.dumps(o, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
