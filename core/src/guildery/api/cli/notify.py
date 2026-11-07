"""bin/notify's entry point: a message to the Director (Discord as the responder's bot, the webhook, a log line; Web Push)."""
from __future__ import annotations

import sys
from pathlib import Path

from guildery.service.notify import Notify

HELP = """notify — post a message to the Director's Discord channel (ADR 0009 D28).
Usage: notify "text"   |   notify < file.md

Posts as the responder's bot (REST), falls back to the webhook, then to a log line (runtime/logs/notify.log), so
the loop never depends on Discord. Optional frontmatter, never posted: reply_to, chat_id, ping: false, model,
effort, context. Every message also goes to bin/push (his devices; ping: false pushes nothing).
"""


def main(argv: list[str], *, home: Path | str | None = None, notify: Notify | None = None) -> int:
    if argv and argv[0] in ("-h", "--help"):
        print(HELP)
        return 0
    raw = argv[0] if argv and argv[0] else sys.stdin.read()
    notify = notify or Notify.open(home or next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[4]))
    if notify.send(raw):
        return 0
    print("notify: the webhook post failed", file=sys.stderr)
    return 1
