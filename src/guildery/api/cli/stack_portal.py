"""bin/stack-portal's entry point: the live stack portal, which lists the release stacks (bin/stack) and logs the Director into one
of them, which is how he switches release (the rules are `guildery.service.stack_portal.Portal`'s; this is the HTTP of them).

Usage: stack-portal <stacks-dir> <bind> <port> <token>      (bin/stack portal runs it with the home's own)

Off loopback, the portal itself needs its token: open /?t=<token> once, a cookie carries it afterwards.
"""
from __future__ import annotations

import html
import http.cookies
import http.server
import secrets
import sys
from pathlib import Path
from typing import Optional, Sequence
from urllib.parse import parse_qs, urlsplit

from guildery.service.stack_portal import Portal, PortalError

PAGE = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Guildery · live stacks</title>
<style>
body{font:15px/1.4 system-ui,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;color:#222}
table{border-collapse:collapse;width:100%}td,th{padding:.5rem;border-bottom:1px solid #ddd;text-align:left;vertical-align:top}
.up{color:#16794a}.building{color:#b36b00}.failed,.down{color:#b3261e}.cur{font-weight:600}
a.btn{display:inline-block;margin:.1rem .3rem .1rem 0;padding:.25rem .6rem;border:1px solid #888;border-radius:4px;text-decoration:none;color:#222}
small{color:#666}code{font-size:90%}
</style>
<h1>Live stacks</h1>
<p><small>One stack per open release branch, redeployed by the heartbeat when the branch moves.
Opening a release logs you in there and replaces the session of the one you had open.</small></p>
<table><tr><th>Release</th><th>Status</th><th>Open as</th></tr>{rows}</table>
<p><small>Data: demo seeds on first deploy, then kept across redeploys (a DB whose migrations
no longer apply is rebuilt). AI and Stripe calls use the keys of your backend/.env.</small></p>
"""


def render(portal: Portal, current: str) -> str:
    rows = []
    for s in portal.stacks():
        st = s.status or "new"
        live = st == "up" or (st == "building" and s.deployed)
        links = " ".join(
            f'<a class="btn" href="/open/{s.slug}?as={k}">{html.escape(label)}</a>' for k, _, label in s.personas
        ) + f' <a class="btn" href="/open/{s.slug}?as=new">New writer</a>' if live else ""
        detail = html.escape(s.detail)
        since = html.escape(s.at[:16].replace("T", " "))
        serving = f'<br><small>serving <code>{s.deployed[:8]}</code></small>' if st != "up" and s.deployed else ""
        cur = ' class="cur"' if s.slug == current else ""
        mark = " ← open in this browser" if s.slug == current else ""
        rows.append(
            f'<tr><td{cur}>{html.escape(s.release)}<small>{mark}</small><br><small>:{s.fe_port}</small></td>'
            f'<td class="{st}">{st} <small>{since}</small><br><small>{detail}</small>{serving}</td><td>{links}</td></tr>'
        )
    return PAGE.replace("{rows}", "".join(rows) or '<tr><td colspan="3">No stack yet.</td></tr>')


def handler(portal: Portal) -> type:
    class Handler(http.server.BaseHTTPRequestHandler):
        def cookies(self):
            return http.cookies.SimpleCookie(self.headers.get("Cookie", ""))

        def redirect(self, location: str, cookies: "list[str]" = ()):
            self.send_response(303)
            for c in cookies:
                self.send_header("Set-Cookie", c)
            self.send_header("Location", location)
            self.end_headers()

        def do_GET(self):
            url = urlsplit(self.path)
            query = parse_qs(url.query)
            cookie = self.cookies().get("guildery_portal")
            auth = portal.admit(query.get("t", [""])[0], cookie.value if cookie else "")
            if not auth:
                self.send_error(403, "Open the portal link with its token once (bin/stack url).")
                return
            if auth == "set":
                self.redirect(url.path or "/", [f"guildery_portal={portal.token}; HttpOnly; SameSite=Lax; Path=/; Max-Age=31536000"])
                return
            if url.path == "/":
                cur = self.cookies().get("guildery_stack")
                body = render(portal, cur.value if cur else "").encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if url.path.startswith("/open/"):
                self.open_stack(url.path.removeprefix("/open/"), query.get("as", [""])[0])
                return
            self.send_error(404)

        def open_stack(self, slug: str, persona: str):
            try:
                s = portal.login(slug, persona)
            except PortalError as e:
                self.send_error(e.status, str(e))
                return
            # Host-only cookies (no Domain), the same names and flags the backend sets on a real login
            # (app/api/auth/cookies.py), so its own refresh rotation takes over from here.
            flags = "Path=/; SameSite=Lax"
            host = (self.headers.get("Host") or "localhost").rsplit(":", 1)[0]
            self.redirect(f"http://{host}:{s.fe_port}/", [
                f"inkAccessToken={s.access}; HttpOnly; {flags}",
                f"inkRefreshToken={s.refresh}; HttpOnly; {flags}; Max-Age=2592000",
                f"inkSession=1; {flags}; Max-Age=2592000",
                f"csrfToken={secrets.token_urlsafe(32)}; {flags}; Max-Age=2592000",
                f"guildery_stack={slug}; HttpOnly; {flags}; Max-Age=31536000",
            ])

        def log_message(self, fmt, *args):
            sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

    return Handler


def serve(portal: Portal) -> int:
    http.server.ThreadingHTTPServer((portal.bind, int(portal.port)), handler(portal)).serve_forever()
    return 0


def main(argv: Sequence[str], *, home: Path | str, portal: Optional[Portal] = None) -> int:
    """`stack-portal <stacks-dir> <bind> <port> <token>`: the old arguments name the folder, address, port and token the home's
    settings already hold; they are checked to be the home's own, then the portal serves."""
    if len(argv) != 4:
        print("usage: stack-portal <stacks-dir> <bind> <port> <token>", file=sys.stderr)
        return 2
    portal = portal or Portal.open(home)
    return serve(portal)
