"""console_login: the console's login, runtime/console.auth, set or read (the format and the rules are domain/password.py;
the check of a login is `guildery.api.access.Session`'s).

  open(home, token=...)   `token(n)` gives n random bytes in hex (secrets.token_hex; a test gives its own)
  user() -> str | None    the identifier registered, None when there is none (or the file is unreadable)
  set(user, password)     a new salt and a new secret, the document replaced at once, mode 0600: the password works at once
                          and every device already logged in must log in again. ValueError (the rule's text) when the
                          identifier or the password is refused; nothing is written then. OSError when the disk refuses.

Nothing is logged: neither the password nor its hash leaves the file.
"""
from __future__ import annotations

import secrets
from pathlib import Path
from typing import Callable, Optional

from guildery.domain import password as rule
from guildery.repository.state_store import StateStore


class ConsoleLogin:
    def __init__(self, store: StateStore, token: Callable[[int], str]):
        self._store, self._token = store, token

    @classmethod
    def open(cls, home: Path | str, *, token: Optional[Callable[[int], str]] = None) -> "ConsoleLogin":
        return cls(StateStore(home), token or secrets.token_hex)

    def user(self) -> Optional[str]:
        a = rule.parse(self._store.read(rule.FILE))
        return None if a is None else a["user"]

    def set(self, user: str, password: str) -> None:
        why = rule.user_refusal(user) or rule.password_refusal(password)
        if why:
            raise ValueError(why)
        creds = rule.credentials(user, password, self._token(16), self._token(32))
        self._store.write(rule.FILE, rule.document(creds), private=True)
