"""account: who the console says is logged in to Claude Code, from the account of this machine (`claude auth status --json`).

  read(reveal_email=False)   the account (guildery.domain.account.Account), kept `ttl_s` seconds; the emails masked unless asked

One Claude Code account per machine. Nothing is logged in or out and no token is read: the CLI's `status` answers four fields (the rest is
dropped by `domain.account.parse_status`). A CLI that cannot answer gives an unknown account, never its output. The answer is shared by every
reader of the process (the console's snapshot is one stream), hence the cache; it is read again after `ttl_s`.
"""
from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Callable

from guildery.domain import account as rules
from guildery.domain.account import Account
from guildery.repository import command

TTL_S = 60.0
TIMEOUT_S = 30


class Accounts:
    @classmethod
    def open(cls, cwd: Path | str) -> "Accounts":
        """The real CLI, run in `cwd` (30 s at most, stdin closed)."""
        return cls(lambda argv: command.run(argv, timeout=TIMEOUT_S, cwd=str(cwd)), time.monotonic)

    def __init__(self, run: Callable[[list[str]], command.Answer], monotonic: Callable[[], float], *, ttl_s: float = TTL_S):
        self._run, self._mono, self._ttl = run, monotonic, ttl_s
        self._lock = threading.Lock()
        self._kept: tuple[float, Account] | None = None

    def read(self, *, reveal_email: bool = False) -> Account:
        """The account, from the cache when it is younger than `ttl_s`. Emails (and the organisation's name, which often holds one) are masked
        unless `reveal_email`."""
        with self._lock:
            if self._kept is None or self._mono() - self._kept[0] >= self._ttl:
                a = self._run(["claude", "auth", "status", "--json"])
                self._kept = (self._mono(), rules.parse_status(a.code, a.out))
            account = self._kept[1]
        return account if reveal_email else rules.masked(account)
