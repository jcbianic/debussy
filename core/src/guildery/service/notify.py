"""notify: a message to the Director, out of the loop (bin/notify).

  send(raw)    the message (markdown with an optional frontmatter: ping, model, effort, context) to his devices (Web Push:
               bin/push decides what it pushes) and to a log line (runtime/logs/notify.log). True: always, neither blocks.

The channels are `repository.channel`'s; this wires them from guildery.conf."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Mapping

from guildery.repository.channel import Channel, LogOnly, WebPush
from guildery.repository.settings import Settings


class Notify:
    def __init__(self, log: Channel, push: Channel):
        self._log, self._push = log, push

    @classmethod
    def open(cls, home: Path | str, environ: Mapping[str, str] | None = None) -> "Notify":
        """The real channels of this home (`home`: the code's tree, where bin/push is; the state is GUILDERY_HOME's)."""
        env = dict(os.environ if environ is None else environ)
        g = Settings.load(home, env).get
        state = Path(g("GUILDERY_HOME") or home)
        return cls(LogOnly(Path(g("LOGS") or state / "runtime/logs") / "notify.log"), WebPush(Path(home) / "bin/push"))

    @property
    def push(self) -> Channel:
        """What `Talk` gives a reply when it flushes the outbox."""
        return self._push

    def send(self, raw: str) -> bool:
        self._push.send(raw)   # his devices; never blocking
        return self._log.send(raw)
