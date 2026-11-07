"""bin/guildery incidents: the event log's incidents of the last days, aggregated or listed (SUP-2, design § 6). Read-only.

  incidents [--days N] [--json] [--list] [--cause C] [--card ID] [--board B]
      the incident.* entries of the last N Paris days (7 by default, today's included), normalized (a v1 incident.card is
      `stall-restart`, an incident.core `core-slow`) and one per episode (guildery.domain.incidents);
      default: one row per cause: n, p50 and p90 of the duration, the share with a remedy, the outcomes;
      --json: the aggregate {n, by_cause, by_step} (guildery.domain.incidents.aggregate);
      --list: one line per incident (when, card, cause, step, duration, outcome, episode); with --json, their objects;
      --cause, --card, --board: keep those only (a cause outside incidents.CAUSES is refused).
Exit 0 done, 2 usage. Writes nothing (guildery.service.supervision.Supervision.incidents).
"""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Callable, TextIO

from guildery.domain import incidents
from guildery.domain.incidents import Incident
from guildery.domain.moment import z

if TYPE_CHECKING:   # bin/guildery imports this module for its USAGE: the service is built by the caller (review 2 Q6)
    from guildery.service.supervision import Supervision

USAGE = """guildery incidents [--days N] [--json] [--list] [--cause C] [--card ID] [--board B]
                                       the incidents of the last N days (7): per cause n, p50/p90, share with a remedy,
                                       outcomes; --json the aggregate, --list one line each; read-only
"""
DAYS = 7
_ALL = (datetime.min.replace(tzinfo=timezone.utc), datetime.max.replace(tzinfo=timezone.utc))
_VALUED = ("--days", "--cause", "--card", "--board")
_FLAGS = ("--json", "--list")


class Usage(Exception):
    pass


def _parse(args: list) -> dict:
    opts: dict = {"--days": str(DAYS)}
    i = 0
    while i < len(args):
        a = args[i]
        if a in _FLAGS:
            opts[a] = True
        elif a in _VALUED:
            if i + 1 >= len(args):
                raise Usage(f"incidents: {a} needs a value")
            opts[a] = args[i + 1]
            i += 1
        else:
            raise Usage(f"incidents: unknown argument {a}")
        i += 1
    if not opts["--days"].isdigit() or int(opts["--days"]) < 1:
        raise Usage("incidents: --days takes a whole number of days, 1 or more")
    if "--cause" in opts and opts["--cause"] not in incidents.CAUSES:
        raise Usage(f"incidents: --cause is one of {', '.join(incidents.CAUSES)}")
    return opts


def main(args: list, out: TextIO, make: Callable[[], Supervision]) -> int:
    """`make()` builds the service (only once the arguments are valid). Usage raises `Usage` (exit 2 for the caller)."""
    opts = _parse(args)
    days = int(opts["--days"])
    found = [i for i in make().incidents(days)
             if opts.get("--cause", i.cause) == i.cause and opts.get("--card", i.card) == i.card
             and opts.get("--board", i.board) == i.board]
    if opts.get("--list"):
        if opts.get("--json"):
            out.write(json.dumps([_doc(i) for i in found], ensure_ascii=False) + "\n")
        else:
            out.writelines(_row(i) + "\n" for i in found)
        return 0
    agg = incidents.aggregate(found, *_ALL)
    if opts.get("--json"):
        out.write(json.dumps(agg, ensure_ascii=False) + "\n")
        return 0
    out.write(f"incidents, {days} derniers jours : {agg['n']}\n")
    if agg["by_cause"]:
        out.write(f"{'cause':<16}{'n':>2}{'p50':>9}{'p90':>9}{'remède':>9}  issues\n")
    for cause, b in agg["by_cause"].items():
        outcomes = " · ".join(f"{o} {n}" for o, n in b["outcomes"].items())
        out.write(f"{cause:<16}{b['n']:>2}{_dur(b['p50_s']):>9}{_dur(b['p90_s']):>9}  {b['remedied_pct']:>5} %  {outcomes}\n")
    return 0


def _dur(s) -> str:
    if s is None:
        return "–"
    return f"{int(s)} s" if s < 60 else f"{round(s / 60)} min"


def _doc(i: Incident) -> dict:
    d = asdict(i)
    for k in ("at", "since", "until"):
        d[k] = z(d[k]) if d[k] else None
    d["remedies"] = list(i.remedies)
    return d


def _row(i: Incident) -> str:
    return "  ".join([z(i.at) if i.at else "–", i.card or "–", i.cause, i.step or "–", _dur(i.duration_s), i.outcome or "–", i.episode or "–"])
