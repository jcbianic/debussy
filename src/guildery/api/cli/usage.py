"""bin/usage: the real Claude subscription quota and the weekly pace (Director rule 2026-09-24: every 24 h of the
week may use about 1/7 of the weekly limit). The text, the JSON and the exit codes are the bash script's
(bin/usage.bash, kept for a way back); the work is `Ledger.usage`.

  usage            human summary          usage refresh   fetch now (ignore the cache), then the summary
  usage --json     cached raw quota + computed pace, hours_left, lost_at_reset
  usage check      exit 0 ok | 1 ahead of pace | 2 5-hour window full | 3 weekly hard cap | 4 quota unknown

The source is the OAuth usage endpoint Claude Code's /usage reads, with the token Claude Code keeps in
$CLAUDE_CREDENTIALS or, no such file (macOS), in the Keychain entry « Claude Code-credentials » (read with `security`).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Mapping, Sequence, TextIO

from guildery.service.ledger import Ledger, QuotaSource

def main(argv: Sequence[str], *, home: Path | str, environ: Mapping[str, str] | None = None, out: TextIO | None = None,
         err: TextIO | None = None, ledger: Ledger | None = None, source: QuotaSource | None = None) -> int:
    """`ledger` and `source`: for a test; otherwise the real files and the real endpoint."""
    out, err = out or sys.stdout, err or sys.stderr
    verb = argv[0] if argv else ""
    if verb not in ("", "refresh", "--json", "check"):
        err.write("usage: usage [refresh|--json|check]\n")
        return 2
    env = dict(os.environ if environ is None else environ)
    real = ledger is None   # a test's own ledger never reaches the account
    ledger = ledger or Ledger.for_tree(Path(home), env)
    r = ledger.usage(source, refresh=verb == "refresh", fetch=real)
    if verb == "refresh" and r.fetch_failed:
        err.write("quota fetch failed (no credentials or endpoint unreachable)\n")
        return 4
    if verb == "check":
        return r.rc
    if verb == "--json":
        if r.data is None:
            out.write('{"error":"quota unknown"}\n')
            return 4
        out.write(json.dumps(_plain(r.data), indent=2, ensure_ascii=False) + "\n")
        return 0
    if r.data is None:
        out.write("quota unknown (no credentials or endpoint unreachable)\n")
        return 4
    out.write(r.summary + "\n")
    return 0


def _plain(x):
    """JSON as jq prints it: 72.0 is 72."""
    if isinstance(x, float) and x == int(x):
        return int(x)
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in x.items()}
    return x
