"""bin/tick's ported steps: `tick [--followup] [--dry-run] at=<epoch> bin=<dir> ctl=<file> run=<step>,<step>…`.

bin/tick (bash) keeps the pass's flow, its lock and the steps not ported yet, and calls this for the ones that are
(`service/heartbeat.py`: the names, the order, what each does). The steps run in one process, in the order given, up to
the first that ends the pass.

  --followup   the pass is a session's followup (bin/tick's --followup)
  --dry-run    what the steps would do, printed: nothing is written (bin/tick's header)
  at=<epoch>   the start of the pass, once it holds the lock (the throttled steps' clock)
  bin=<dir>    where the scripts the steps start are (bin/tick's own directory)
  ctl=<file>   where to write what the bash that follows needs, as shell assignments (`pace`, `rc`, `quota_unknown`…)
  run=<steps>  the steps, comma separated

Exit status: 0 the pass goes on, 10 (`STOP`) a step ended it (bin/tick then `exit 0`), 2 a wrong call.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Mapping, Sequence, TextIO

from guildery.service.heartbeat import STOP, Heartbeat


def main(argv: Sequence[str], *, home: Path | str, environ: Mapping[str, str] | None = None, out: TextIO | None = None,
         heartbeat: Heartbeat | None = None) -> int:
    opts = {"followup": False, "dry": False}
    kv: dict[str, str] = {}
    for a in argv:
        if a == "--followup":
            opts["followup"] = True
        elif a == "--dry-run":
            opts["dry"] = True
        elif "=" in a and a.split("=", 1)[0] in ("at", "bin", "ctl", "run"):
            k, v = a.split("=", 1)
            kv[k] = v
        else:
            print(f"tick: unknown argument {a}", file=sys.stderr)
            return 2
    names = [n for n in kv.get("run", "").split(",") if n]
    if not names or (kv.get("at") and not kv["at"].isdigit()):
        print("usage: tick [--followup] [--dry-run] [at=<epoch>] [bin=<dir>] [ctl=<file>] run=<step>,<step>…", file=sys.stderr)
        return 2
    hb = heartbeat or Heartbeat.open(home, environ, bin_dir=kv.get("bin") or None, tick_at=int(kv["at"]) if kv.get("at") else None,
                                     followup=opts["followup"], dry=opts["dry"], out=out)
    unknown = [n for n in names if n not in hb.steps()]
    if unknown:
        print(f"tick: no such step: {', '.join(unknown)}", file=sys.stderr)
        return 2
    stop = hb.run(names)
    if kv.get("ctl"):
        Path(kv["ctl"]).write_text(hb.exports())
    return STOP if stop else 0
