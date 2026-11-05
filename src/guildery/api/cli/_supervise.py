"""bin/guildery supervise <verb>: the supervision of the orchestrated cards (SUP-1: `scan`, read-only).

  supervise scan [--json]   one row per live orchestrated card (a landed one, class closed, is not listed):
      <card>  <class>[ !]  run <id> <status> · activité 3 min · outil Bash 12 min · sous-agents 1 · attente 41 min (q2)
      `!`: the class needs a supervisor's judgment; the parts with nothing to say are left out. No card: « aucune carte
      orchestrée ». --json: [{card, class, key, since, judgment, run, status, activity_age_s, tool, tool_age_s,
      subagents_live, awaiting, wait_age_s}] (instants in UTC « Z », ages in seconds, null when unknown).
Exit 0 done, 2 usage. Writes nothing (guildery.service.supervision).
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Callable, TextIO

from guildery.domain.moment import z
from guildery.service.supervision import Scan, Supervision

USAGE = """guildery supervise scan [--json]       the live orchestrated cards: class (! = a supervisor's judgment), run, activity,
                                       tool in flight, live sub-agents, the Director's wait; read-only
"""


class Usage(Exception):
    pass


def main(args: list, out: TextIO, make: Callable[[], Supervision]) -> int:
    """`make()` builds the service (only once the arguments are valid). Usage raises `Usage` (exit 2 for the caller)."""
    if args[:1] != ["scan"] or any(a != "--json" for a in args[1:]):
        raise Usage("supervise: scan [--json]")
    rows = [s for s in make().scan() if s.card_class.cls != "closed"]
    if "--json" in args:
        out.write(json.dumps([_doc(s) for s in rows], ensure_ascii=False) + "\n")
    elif not rows:
        out.write("aucune carte orchestrée\n")
    else:
        out.writelines(_line(s) + "\n" for s in rows)
    return 0


def _age(s: Scan, at: datetime | None) -> int | None:
    return max(0, int((s.at - at).total_seconds())) if at else None


def _doc(s: Scan) -> dict:
    c, g = s.card_class, s.signals
    return {"card": c.card, "class": c.cls, "key": c.key, "since": z(c.since) if c.since else None, "judgment": c.judgment,
            "run": g.run_id or None, "status": g.run_status or None, "activity_age_s": _age(s, g.activity_at),
            "tool": g.in_flight.name if g.in_flight else None, "tool_age_s": _age(s, g.in_flight.since) if g.in_flight else None,
            "subagents_live": g.subagents_live, "awaiting": g.wait_item or None, "wait_age_s": _age(s, g.wait_since)}


def _min(seconds: int) -> str:
    return f"{seconds // 60} min"


def _line(s: Scan) -> str:
    d = _doc(s)
    parts = [f"run {d['run']} {d['status']}" if d["run"] else "pas de run"]
    if d["activity_age_s"] is not None:
        parts.append(f"activité {_min(d['activity_age_s'])}")
    if d["tool"]:
        parts.append(f"outil {d['tool']} {_min(d['tool_age_s'])}")
    if d["subagents_live"]:
        parts.append(f"sous-agents {d['subagents_live']}")
    if d["wait_age_s"] is not None:
        parts.append(f"attente {_min(d['wait_age_s'])}" + (f" ({d['awaiting']})" if d["awaiting"] else ""))
    return f"{d['card']}  {d['class']}{' !' if d['judgment'] else ''}  " + " · ".join(parts)
