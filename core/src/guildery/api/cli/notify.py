"""bin/notify's entry point: a message to the Director (Web Push, and a log line)."""
from __future__ import annotations

import sys
from pathlib import Path

from guildery.service.notify import Notify

HELP = """notify — a message to the Director.
Usage: notify "text"   |   notify < file.md

Goes to bin/push (his devices; `ping: false` pushes nothing) and to a log line (runtime/logs/notify.log), so
the loop never depends on a channel. Optional frontmatter, never posted: ping: false, model, effort, context.
"""


def main(argv: list[str], *, home: Path | str | None = None, notify: Notify | None = None) -> int:
    if argv and argv[0] in ("-h", "--help"):
        print(HELP)
        return 0
    raw = argv[0] if argv and argv[0] else sys.stdin.read()
    notify = notify or Notify.open(home or next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[4]))
    return 0 if notify.send(raw) else 1
