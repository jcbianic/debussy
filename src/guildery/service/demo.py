"""demo: the demo files of bridge/review/ (videos, screenshots, md) the Director is sent links to, on the LAN
(bin/serve-demo; authorised by the Director on 2026-10-01).

  token()          the stable secret every request needs (runtime/serve-demo.token, 0600, made at first use): no time limit,
                   so a link once sent keeps working across restarts (Director 2026-10-07: « pas la peine de limiter ces liens de
                   partage »). A missing or too short one (an empty token would let every request in) is replaced by a fresh one.
  links(prefixes)  the link of each file whose name starts with a prefix (every file without one): http://<LAN ip>:<port>/<file>?t=<token>
  allows(t, c)     whether the token of a request (`t`, the query) or its cookie `c` is the secret
  file(name)       the file of bridge/review/ called `name`: only files directly there (no listing, no subdirectory, no
                   `..`), None for anything else
"""
from __future__ import annotations

import secrets
from pathlib import Path
from typing import Callable, Sequence

from guildery.repository.host import lan_ip
from guildery.repository.state_store import StateStore

MIN_TOKEN = 16


class Demo:
    def __init__(self, home: Path | str, *, port: int = 8904, ip: Callable[[], str] = lan_ip):
        self.home = Path(home)
        self.port, self._ip = port, ip
        self._root = self.home / "bridge" / "review"
        self._token_file = self.home / "runtime" / "serve-demo.token"
        self._token = ""   # read once: a running server keeps the secret it started with

    @property
    def root(self) -> Path:
        return self._root

    def token(self) -> str:
        if not self._token:
            self._token = self._load()
        return self._token

    def _load(self) -> str:
        try:
            t = self._token_file.read_text().strip()
        except FileNotFoundError:
            t = ""
        if len(t) >= MIN_TOKEN:
            return t
        t = secrets.token_urlsafe(MIN_TOKEN)
        StateStore(self.home).write(self._token_file, t + "\n", private=True)
        return t

    def links(self, prefixes: Sequence[str] = ()) -> "list[str]":
        token, ip = self.token(), self._ip()
        return [f"http://{ip}:{self.port}/{f}?t={token}"
                for f in sorted(p.name for p in self._root.iterdir() if p.is_file() and p.suffix != ".py")
                if not prefixes or f.startswith(tuple(prefixes))]

    def allows(self, query_token: str, cookie: str = "") -> bool:
        return secrets.compare_digest((query_token or cookie or "").encode(), self.token().encode())

    def file(self, name: str) -> "Path | None":
        f = (self._root / name.lstrip("/")).resolve()
        return f if f.parent == self._root.resolve() and f.is_file() else None
