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
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Mapping, Optional, Sequence, TextIO

from guildery.repository.git import Git
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service._usage import QuotaSource
from guildery.service.ledger import Ledger

ENDPOINT = "https://api.anthropic.com/api/oauth/usage"


def main(argv: Sequence[str], *, home: Path | str, environ: Mapping[str, str] | None = None, out: TextIO | None = None,
         err: TextIO | None = None, ledger: Ledger | None = None, source: QuotaSource | None = None) -> int:
    """`ledger` and `source`: for a test; otherwise the real files and the real endpoint."""
    out, err = out or sys.stdout, err or sys.stderr
    verb = argv[0] if argv else ""
    if verb not in ("", "refresh", "--json", "check"):
        err.write("usage: usage [refresh|--json|check]\n")
        return 2
    env = dict(os.environ if environ is None else environ)
    if ledger is None:
        settings = Settings.load(Path(home), env)
        state = Path(settings.get("GUILDERY_HOME") or home)
        (Path(settings.get("RUNTIME") or state / "runtime")).mkdir(parents=True, exist_ok=True)
        ledger = Ledger(StateStore(state), settings, home=state, git=Git(state, timeout=10))
        creds = Path(settings.get("CLAUDE_CREDENTIALS") or "~/.claude/.credentials.json").expanduser()
        source = source or _real_source(creds, env)
    r = ledger.usage(source, refresh=verb == "refresh")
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


def _real_source(creds: Path, env: Mapping[str, str]) -> QuotaSource:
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
