"""merge_rules — what bin/auto-merge and bin/release-merge share: guildery.conf's
values, gh, a GitHub timestamp, and the verification queue's word on a PR's
head (a green `make ci-fast`, bin/verify). No path of its own: each script
passes its own (tests/paths.py patches them there)."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))   # the guildery package (src/)
from guildery.repository.settings import Settings  # noqa: E402


def conf(home: Path, keys: list[str]) -> dict[str, str]:
    """`keys` as guildery.conf sets them for `home` (GUILDERY_HOME from the
    environment wins, as in every script)."""
    settings = Settings.load(home)
    return {k: settings.get(k) for k in keys}


def gh(*args: str) -> str:
    p = subprocess.run(["gh", *args], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(f"gh {' '.join(args[:3])}: {(p.stderr or p.stdout).strip()[:300]}")
    return p.stdout


def ts(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def ci_green(results: Path, pr: int, sha: str) -> bool:
    """A green `make ci-fast` of `pr` on exactly `sha` in the queue's results."""
    for f in results.glob(f"*-pr{pr}-{sha[:8]}.json"):
        try:
            r = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if r.get("pr") == pr and r.get("sha") == sha and r.get("mode") == "fast" and r.get("status") == "green":
            return True
    return False
