"""_stack_layout: where a live stack lives and what is known of it, shared by `Stacks` (which deploys) and `Portal` (which
lists and opens them). Private to the service layer.

A release's stack is the folder runtime/stacks/<slug> (the release with every character outside [A-Za-z0-9] a `-`): `env`
(RELEASE, BRANCH, INDEX, FE_PORT, BE_PORT, DB, WORKTREE, SECRET_KEY, DEBUG_SECRET), `status.json` ({status, detail, at}),
`deployed` and `attempted` (a commit), `want`, `personas`, `output` (the frontend build), `deploy.log`, `run.log`, `lock`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore


@dataclass(frozen=True)
class Config:
    """What guildery.conf says of the stacks (STACKS, LOGS, RUNTIME, PRODUCT_DIR, PRODUCT_REPO, STACK_*)."""
    home: Path               # the Guildery's state (GUILDERY_HOME)
    code: Path               # the tree the scripts (bin/stack, bin/notify) are in
    stacks: Path
    logs: Path
    runtime: Path
    product_dir: Path
    product_repo: str
    host: str = ""           # STACK_HOST: the name the Director's machine uses; empty = the LAN address
    bind: str = "0.0.0.0"
    portal_port: str = "8903"
    fe_base: int = 3200
    be_base: int = 8200
    pg: str = ""
    demo_domain: str = "demo.example"   # DEMO_EMAIL_DOMAIN: the domain of the demo accounts the stacks seed and the portal logs in

    @classmethod
    def of(cls, home: "Path | str", settings: Settings) -> "Config":
        """The stacks' settings from guildery.conf; `home` is the code tree, the state is GUILDERY_HOME's."""
        g = settings.get
        state = Path(g("GUILDERY_HOME") or home)
        return cls(home=state, code=Path(home), stacks=Path(g("STACKS") or state / "runtime/stacks"),
                   logs=Path(g("LOGS") or state / "runtime/logs"), runtime=Path(g("RUNTIME") or state / "runtime"),
                   product_dir=Path(g("PRODUCT_DIR")), product_repo=g("PRODUCT_REPO"), host=g("STACK_HOST"),
                   bind=g("STACK_BIND") or "0.0.0.0", portal_port=g("STACK_PORTAL_PORT") or "8903",
                   fe_base=int(settings.number("STACK_FE_BASE", 3200)), be_base=int(settings.number("STACK_BE_BASE", 8200)),
                   pg=g("STACK_PG"), demo_domain=g("DEMO_EMAIL_DOMAIN") or "demo.example")


def release_of(r: str) -> str:
    """`origin/release/1.3.10`, `release/1.3.10` or `1.3.10` -> `1.3.10`."""
    r = r.removeprefix("origin/")
    return r.removeprefix("release/")


def slug_of(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9\n]", "-", s)


def read_env(d: Path) -> "dict[str, str]":
    """The KEY=VALUE lines of a stack's `env` file ({} when there is none)."""
    env: "dict[str, str]" = {}
    try:
        text = (d / "env").read_text()
    except OSError:
        return env
    for line in text.splitlines():
        k, eq, v = line.partition("=")
        if eq and k:
            env[k] = v
    return env


class Layout:
    def __init__(self, config: Config, store: StateStore, run: Callable, clock: Callable[[], datetime]):
        self.c, self.store, self._run, self.clock = config, store, run, clock

    def dir_of(self, release: str) -> Path:
        return self.c.stacks / slug_of(release)

    def stack_dirs(self) -> "list[Path]":
        """The stacks that have an `env`, sorted by folder name."""
        try:
            return sorted(d for d in self.c.stacks.iterdir() if (d / "env").is_file())
        except OSError:
            return []

    def now(self) -> str:
        """`date -Iseconds`."""
        return self.clock().astimezone().isoformat(timespec="seconds")

    def log(self, msg: str) -> None:
        self.c.logs.mkdir(parents=True, exist_ok=True)
        with open(self.c.logs / "stack.log", "a") as f:
            f.write(f"{self.now()} [stack] {msg}\n")

    def host(self) -> str:
        """STACK_HOST, else the address the machine routes out from, else its name."""
        if self.c.host:
            return self.c.host
        m = re.search(r"src (\S+)", self._run(["ip", "-4", "route", "get", "1.1.1.1"]).out)
        if m:
            return m[1]
        import socket
        return socket.gethostname()

    def token(self) -> str:
        """The portal's token (runtime/stacks/portal.token, 0600), made at first use."""
        f = self.c.stacks / "portal.token"
        try:
            t = f.read_text().strip()
        except OSError:
            t = ""
        if not t:
            import secrets
            t = secrets.token_urlsafe(18)
            self.c.stacks.mkdir(parents=True, exist_ok=True)
            self.store.write(f, t + "\n", private=True)
        return t

    def url(self) -> str:
        return f"http://{self.host()}:{self.c.portal_port}/?t={self.token()}"

    def field(self, d: Path, key: str) -> str:
        doc = self.store.read(d / "status.json")
        value = doc.get(key) if isinstance(doc, dict) else None
        return "" if value in (None, False) else str(value)

    def set_status(self, d: Path, status: str, detail: str = "") -> None:
        self.store.write(d / "status.json", {"status": status, "detail": detail, "at": self.now()}, indent=2)

    def text(self, path: Path) -> str:
        """A one-line file's content, stripped ("" when absent)."""
        try:
            return path.read_text().strip()
        except OSError:
            return ""
