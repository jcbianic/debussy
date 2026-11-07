"""stack_portal: the live stacks (service/stacks) as the Director sees them, and how he gets into one. Every stack serves its
frontend on its own port of the same host, and browsers scope cookies by host, not port: all stacks share one cookie jar. Opening a
stack mints a session on its backend (non-prod POST /debug/test-login, gated by the stack's DEBUG_ENDPOINT_SECRET that only the portal
knows) for a demo owner of that stack or a new writer; opening another release replaces the session: one release at a time per browser.

  stacks()        what is on disk, one `StackInfo` per stack (release, ports, status, the commit it serves, its demo owners)
  listing()       the table `bin/stack ls` prints, a stack that says `up` but whose unit is not active shown as `down`
  url()           the portal link, with its token
  tunnel(dest)    the ssh command that forwards the portal and every stack's port to the Director's machine (each port keeps its
                  number on the client, so the portal's redirect to <same host>:<stack port> lands on the tunnel)
  login(slug, as) a session on that stack for the persona `as` ("" = the first; "new" = a new writer): its tokens, or a `PortalError`
  admit(t, cookie) off loopback the portal needs its token: open /?t=<token> once, a cookie carries it afterwards (same scheme as
                  bridge/review/serve.py): "set" (the token is right: plant the cookie), "ok" (the cookie is), "" (refused)
"""
from __future__ import annotations

import json
import secrets
import time
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping

from guildery.repository import command
from guildery.repository.host import Host, for_platform, stack_unit
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service._stack_layout import Config, Layout, read_env


class PortalError(Exception):
    """A refusal with its HTTP status (404 no such stack or demo user, 502 the stack did not answer)."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class StackInfo:
    slug: str
    release: str
    fe_port: str
    be_port: str
    status: str            # up, building, failed, stopped, new… (status.json, "new" without one)
    detail: str
    at: str
    deployed: str          # the commit it serves ("" when none)
    personas: "list[tuple[str, str, str]]"   # (key, email, label) of the demo owners seeded on its first deploy


@dataclass(frozen=True)
class Session:
    access: str
    refresh: str
    fe_port: str


def _post_json(url: str, body: dict, headers: "dict[str, str]") -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


class Portal:
    @classmethod
    def open(cls, home: "Path | str", environ: "Mapping[str, str] | None" = None) -> "Portal":
        """The real thing for this home (`home`: the code tree, the state is GUILDERY_HOME's)."""
        c = Config.of(home, Settings.load(home, environ))
        return cls(c, store=StateStore(c.home), run=command.run, host=for_platform(c.home))

    def __init__(self, config: Config, *, store: StateStore, run: Callable, clock: Callable[[], datetime] = datetime.now,
                 host: Host | None = None, post: Callable[[str, dict, "dict[str, str]"], dict] = _post_json,
                 epoch: Callable[[], float] = time.time):
        self._l, self._c, self._host, self._post, self._epoch = Layout(config, store, run, clock), config, host, post, epoch

    @property
    def token(self) -> str:
        return self._l.token()

    @property
    def bind(self) -> str:
        return self._c.bind

    @property
    def port(self) -> str:
        return self._c.portal_port

    def stacks(self) -> "list[StackInfo]":
        out = []
        for d in self._l.stack_dirs():
            env = read_env(d)
            doc = self._l.store.read(d / "status.json")
            doc = doc if isinstance(doc, dict) else {"status": "new"}
            out.append(StackInfo(d.name, env.get("RELEASE", ""), env.get("FE_PORT", ""), env.get("BE_PORT", ""),
                                 str(doc.get("status", "")), str(doc.get("detail", "")), str(doc.get("at", "")),
                                 self._l.text(d / "deployed"), _personas(d)))
        return out

    def listing(self) -> str:
        lines = ["%-10s %-9s %-9s %-28s %s" % ("RELEASE", "STATUS", "COMMIT", "URL", "DETAIL")]
        for s in self.stacks():
            st = s.status
            if st == "up" and self._host is not None and not self._host.is_active(stack_unit(s.release)):
                st = "down"
            lines.append("%-10s %-9s %-9s %-28s %s" % (s.release, st or "new", s.deployed[:8] or "-",
                                                      f"http://{self._l.host()}:{s.fe_port}", s.detail))
        lines.append(f"portal: {self._l.url()}")
        return "\n".join(lines) + "\n"

    def url(self) -> str:
        return self._l.url()

    def tunnel(self, dest: str = "") -> str:
        ports = sorted({int(s.fe_port) for s in self.stacks() if s.fe_port.isdigit()})
        fwd = " ".join(f"-L {p}:127.0.0.1:{p}" for p in [int(self._c.portal_port), *ports])
        import os
        return f"ssh -N {fwd} {dest or os.environ.get('USER', '') + '@<this host>'}"

    def login(self, slug: str, persona: str = "") -> Session:
        stack = next((s for s in self.stacks() if s.slug == slug), None)
        if stack is None:
            raise PortalError(404, "No such stack")
        if persona == "new":
            email, name = f"director+{int(self._epoch())}@{self._c.demo_domain}", "New writer"
        else:
            match = next((p for p in stack.personas if p[0] == persona or not persona), None)
            if match is None:
                raise PortalError(404, "No such demo user on this stack")
            _, email, name = match
        secret = read_env(self._c.stacks / slug).get("DEBUG_SECRET", "")
        try:
            body = self._post(f"http://127.0.0.1:{stack.be_port}/api/v1/debug/test-login", {"email": email, "name": name},
                              {"Content-Type": "application/json", "X-Debug-Secret": secret})
            return Session(body.get("accessToken") or body["access_token"], body.get("refreshToken") or body["refresh_token"], stack.fe_port)
        except Exception as e:   # the stack is down or mid-restart: say so, don't 500
            raise PortalError(502, f"Stack {stack.release} did not answer the login: {e}")

    def admit(self, query_token: str, cookie: str = "") -> str:
        if query_token == self.token:
            return "set"
        return "ok" if cookie and secrets.compare_digest(cookie.encode(), self.token.encode()) else ""


def _personas(d: Path) -> "list[tuple[str, str, str]]":
    """(key, email, label) of the demo owners seeded on this stack's first deploy. test-login is idempotent on email, so logging
    in as one returns that seeded user with its projects."""
    try:
        lines = (d / "personas").read_text().splitlines()
    except OSError:
        return []
    return [tuple(line.split("|", 2)) for line in lines if line.count("|") == 2]   # type: ignore[misc]
