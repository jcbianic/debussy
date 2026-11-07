"""bin/verify's entry point: the single-slot verification queue (design: docs/operating/verify-queue.md).

Parses the subcommands (request, release, deps, auto, worker, kick, status, import-full, auto-scan), calls
guildery.service.verification and prints what bin/verify always printed (the receipt or the answer as JSON,
`verify status`'s lines, the queue's log lines on stderr). Exit codes of `request`, `release`, `deps` and
`auto`: 0 green · 1 red · 2 refused at once · 3 not verified (stale commit, worker error, timeout); with
--repeat: 0 all green · 1 one red at least · 3 otherwise one not verified.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from guildery.service.verification import Refused, Verifier

DESCRIPTION = "verify — the single-slot verification queue (design: docs/operating/verify-queue.md)."
FULL_KINDS = ("release", "deps", "auto")   # the keys of a make ci request, in the queue's order
_KEY = {"release": "version", "deps": "month", "auto": "date"}   # the argument each one takes


def say(tag: str, text: str) -> None:
    """The queue's progress: a stamped line on stderr (the worker's, appended to runtime/logs/verify.log); a
    refusal as `verify: refused: <reason>`."""
    if tag == "verify":
        print(f"{datetime.now().astimezone().isoformat(timespec='seconds')} [verify] {text}", file=sys.stderr, flush=True)
    elif tag == "refused":
        print(f"verify: refused: {text}", file=sys.stderr)


def _fmt_s(s: int | None) -> str:
    return "-" if s is None else f"{s // 60}m{s % 60:02d}s" if s >= 60 else f"{s}s"


def _what(r: dict) -> str:
    return next((f"{k} {r[k]}" for k in FULL_KINDS if r.get(k)), f"#{r['pr']}")


def _positive_int(s: str) -> int:
    n = int(s)
    if n < 1:
        raise argparse.ArgumentTypeError(f"{s}: N must be 1 or more")
    return n


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="verify", description=DESCRIPTION)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def waiting(p: argparse.ArgumentParser) -> None:
        g = p.add_mutually_exclusive_group()
        g.add_argument("--wait", dest="wait", action="store_true")
        g.add_argument("--no-wait", dest="wait", action="store_false")
        p.set_defaults(wait=False)

    r = sub.add_parser("request")
    r.add_argument("pr")
    waiting(r)
    r.add_argument("--mode", default="fast")
    r.add_argument("--repeat", type=_positive_int, metavar="N",
                   help="N runs of the commit in a row, never answered from the ledger (default: one request)")
    rel = sub.add_parser("release", help="the release's final make ci (mode full) and its ledger commit")
    rel.add_argument("version", metavar="x.y.z")
    waiting(rel)
    dep = sub.add_parser("deps", help="a dependency lot's make ci (mode full) on deps/<YYYY-MM>, no commit")
    dep.add_argument("month", metavar="YYYY-MM")
    waiting(dep)
    au = sub.add_parser("auto", help="an auto lot's make ci (mode full) on auto/<YYYY-MM-DD>[-<n>], no commit")
    au.add_argument("date", metavar="YYYY-MM-DD")
    waiting(au)
    sub.add_parser("worker")
    sub.add_parser("kick")
    s = sub.add_parser("status")
    s.add_argument("--json", action="store_true")
    sub.add_parser("import-full")
    sub.add_parser("auto-scan")
    return ap


def _status(verifier: Verifier, as_json: bool) -> int:
    s = verifier.status()   # queued in priority order: the worker's and the console's
    if as_json:
        print(json.dumps(s, indent=2))
        return 0
    c = s["current"]
    print(("à l'arrêt (operating/NO_VERIFY): no request taken · " if s["off"] else "")
          + f"depth {s['depth']} · worker {'pid ' + str(s['worker_pid']) if s['worker_pid'] else 'not running'}")
    print("running: " + (f"{_what(c)} {c['sha'][:8]} for {_fmt_s(c['running_s'])} (asked by {c['requester']})" if c else "-"))
    for i, r in enumerate(s["queued"], 1):
        print(f"  {i}. {_what(r)} {r['sha'][:8]} waiting {_fmt_s(r['waiting_s'])} (asked by {r['requester']})")
    print(f"wait before a run started, last {s['runs_counted']} runs: avg {_fmt_s(s['avg_wait_s'])} · "
          f"last {_fmt_s(s['last_wait_s'])} · max {_fmt_s(s['max_wait_s'])}")
    return 0


def main(argv: list[str], *, verifier: Verifier | None = None, home: Path | str | None = None) -> int:
    a = _parser().parse_args(argv)
    verifier = verifier or Verifier.open(home, say=say)
    if a.cmd == "status":
        return _status(verifier, a.json)
    if a.cmd in ("worker", "kick", "import-full", "auto-scan"):
        return verifier.work(a.cmd)
    try:
        if a.cmd == "request":
            v = verifier.verify("request", a.pr, wait=a.wait, repeat=a.repeat, mode=a.mode)
        else:
            v = verifier.verify(a.cmd, getattr(a, _KEY[a.cmd]), wait=a.wait)
    except Refused:
        return 2   # said on stderr at once (the "refused" tag)
    if not v.answers:
        print(json.dumps(v.queued))
    elif (v.queued or {}).get("repeat"):
        print(json.dumps(list(v.answers), indent=2, ensure_ascii=False))
    else:
        print(json.dumps(v.answers[0], indent=2, ensure_ascii=False))
    return v.exit_code
