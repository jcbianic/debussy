"""bin/guildery postmortems: the task-masters' post-mortems and the Board Master's roll-ups (SUP-17). Read-only.

  postmortems [--kind tm|bm] [--instance tm-<board>-<n>] [--cause C] [--outcome landed|close|reassigned] [--since YYYY-MM-DD] [--json]
      the reports of memory/log/supervision/postmortems/, newest facts first, one row each: id, kind, status, day,
      cards · landed · episodes, causes; --instance: its own report and the roll-ups covering it; --cause one of
      incidents.CAUSES; --since a Paris day; --json: the reports' JSON, a list
  postmortems <id> [--json]
      one report: its markdown (rendered from its JSON when the file is missing), --json its JSON
Exit 0 done, 1 no such report, 2 usage. Writes nothing (guildery.service.postmortems.Postmortems).
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from typing import TYPE_CHECKING, Callable, TextIO

from guildery.domain import incidents, postmortem
from guildery.domain.moment import PARIS

if TYPE_CHECKING:   # bin/guildery imports this module for its USAGE: the service is built by the caller
    from guildery.service.postmortems import Postmortems

USAGE = """guildery postmortems [--kind tm|bm] [--instance X] [--cause C] [--outcome O] [--since YYYY-MM-DD] [--json] [<id>]
                                       the post-mortems (task-masters) and roll-ups (Board Master): listed, or one as
                                       markdown (--json its JSON); read-only
"""
_VALUED = ("--kind", "--instance", "--cause", "--outcome", "--since")
_ID = re.compile(r"tm-[a-z0-9]+-[1-9][0-9]*|bm-[1-9][0-9]*")
_OUTCOMES = ("landed", "close", "reassigned")


class Usage(Exception):
    pass


def _parse(args: list) -> tuple[dict, str | None]:
    opts: dict = {}
    ids = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--json":
            opts[a] = True
        elif a in _VALUED:
            if i + 1 >= len(args):
                raise Usage(f"postmortems: {a} needs a value")
            opts[a] = args[i + 1]
            i += 1
        elif a.startswith("-"):
            raise Usage(f"postmortems: unknown argument {a}")
        else:
            ids.append(a)
        i += 1
    if len(ids) > 1:
        raise Usage("postmortems: one report id at most")
    if opts.get("--kind", "tm") not in ("tm", "bm"):
        raise Usage("postmortems: --kind tm or bm")
    if "--cause" in opts and opts["--cause"] not in incidents.CAUSES:
        raise Usage(f"postmortems: --cause is one of {', '.join(incidents.CAUSES)}")
    if "--outcome" in opts and opts["--outcome"] not in _OUTCOMES:
        raise Usage(f"postmortems: --outcome is one of {', '.join(_OUTCOMES)}")
    if "--since" in opts:
        try:
            opts["--since"] = datetime.strptime(opts["--since"], "%Y-%m-%d").replace(tzinfo=PARIS)
        except ValueError:
            raise Usage("postmortems: --since takes a day, YYYY-MM-DD") from None
    if ids and not _ID.fullmatch(ids[0]):
        raise Usage("postmortems: an id is tm-<board>-<n> or bm-<n>")
    return opts, (ids[0] if ids else None)


def main(args: list, out: TextIO, make: Callable[[], Postmortems], *, err: TextIO | None = None) -> int:
    """`make()` builds the service (only once the arguments are valid). Usage raises `Usage` (exit 2 for the caller)."""
    opts, id = _parse(args)
    pm = make()
    if id is not None:
        got = pm.get(id)
        if got is None:
            if err is not None:
                err.write(f"postmortems: no report {id}\n")
            return 1
        out.write(json.dumps(got["json"], ensure_ascii=False, indent=1) + "\n" if opts.get("--json")
                  else got["md"] or postmortem.render(got["json"]))
        return 0
    docs = pm.list(kind=opts.get("--kind"), instance=opts.get("--instance"), cause=opts.get("--cause"),
                   outcome=opts.get("--outcome"), since=opts.get("--since"))
    if opts.get("--json"):
        out.write(json.dumps(docs, ensure_ascii=False) + "\n")
    elif not docs:
        out.write("aucun post-mortem\n")
    else:
        out.writelines(_row(d) + "\n" for d in docs)
    return 0


def _row(d: dict) -> str:
    m = d.get("metrics") if isinstance(d.get("metrics"), dict) else {}
    causes = ", ".join((d.get("index") or {}).get("causes") or []) or "no incident"
    return (f"{d.get('id')}  {d.get('kind')}  {d.get('status')}  {str(d.get('facts_at') or '')[:10]}  "
            f"cards {m.get('cards', 0)} · landed {m.get('landed', 0)} · episodes {m.get('episodes', 0)}  {causes}")
