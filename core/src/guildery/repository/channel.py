"""channel: where the Guildery's words to the Director go out (the port `Channel`, three adapters).

  send(raw) -> bool     one message, as bin/notify takes it: markdown text with an optional frontmatter
                        (`ping:`, `model:`, `effort:`, `context:`…: metadata, never posted). True: delivered,
                        or deliberately only logged; False: a channel that was tried and failed.

  LogOnly       the journal alone (runtime/logs/notify.log): every message is a line, none leaves the machine.
  FakeChannel   (channel_fake.py) keeps what it was given, for tests.
  WebPush       bin/push: the Director's subscribed devices (Web Push, RFC 8291), through the script, which
                keeps the `cryptography` package out of this one (it never blocks: a failure is only a False
                nobody reads, as bin/notify's `|| true`).

Every log line is `<ISO time> [notify:<why>] <text cut at 200>` in runtime/logs/notify.log.
"""
from __future__ import annotations

import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional, Protocol

from guildery.repository.state_store import PARIS


class Channel(Protocol):
    def send(self, raw: str) -> bool: ...


def split(raw: str) -> tuple[str, str]:
    """(frontmatter lines, body) of a message as bin/notify's awk reads it: the block between the `---` of
    the first line and the next, the rest after it; no block: ("", raw)."""
    lines = raw.split("\n")
    if lines and re.fullmatch(r"---[ \t]*", lines[0]):
        for i in range(1, len(lines)):
            if re.fullmatch(r"---[ \t]*", lines[i]):
                return "\n".join(lines[1:i]), "\n".join(lines[i + 1:])
        return "\n".join(lines[1:]), ""
    return "", raw


class _Journal:
    def __init__(self, log: Path | str, clock: Optional[Callable[[], datetime]] = None):
        self._log = Path(log)
        self._clock = clock or (lambda: datetime.now(PARIS))

    def note(self, why: str, text: str) -> None:
        self._log.parent.mkdir(parents=True, exist_ok=True)
        with open(self._log, "a") as f:
            f.write(f"{self._clock().isoformat(timespec='seconds')} [notify:{why}] {text[:200]}\n" if why else
                    f"{self._clock().isoformat(timespec='seconds')} [notify] {text}\n")


class LogOnly:
    """The journal alone: every message is a line of the notify log, none leaves the machine."""

    def __init__(self, log: Path | str, clock: Optional[Callable[[], datetime]] = None):
        self._journal = _Journal(log, clock)

    def send(self, raw: str) -> bool:
        fm, body = split(raw)
        self._journal.note("journal", (body.rstrip("\n") if fm and body.strip() else raw.rstrip("\n")))
        return True


class WebPush:
    """bin/push as a channel: the message goes to the script's stdin, as bin/notify gave it. `run(cmd, text)`
    runs it (subprocess by default); whatever it does, `send` is True: Web Push never blocks a post."""

    def __init__(self, script: Path | str, run: Optional[Callable[[list, str], object]] = None):
        self._script = str(script)
        self._run = run or (lambda cmd, text: subprocess.run(cmd, input=text, text=True, capture_output=True, timeout=60))

    def send(self, raw: str) -> bool:
        try:
            self._run([self._script], raw)
        except Exception:
            pass
        return True
