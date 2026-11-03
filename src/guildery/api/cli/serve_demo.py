"""bin/serve-demo's entry point: the demo files of bridge/review/ served read-only on the LAN, every request needing the
secret token (the rules are `guildery.service.demo.Demo`'s; this is the HTTP of them).

  bin/serve-demo                  serve (the guildery-serve-demo unit runs it): binds 0.0.0.0:8904 (DEMO_PORT); /?t=<token> sets a
                                  cookie, then links work without it
  bin/serve-demo links [prefix…]  print the link of each file (those whose name starts with a prefix, if given)
"""
from __future__ import annotations

import http.cookies
import http.server
import mimetypes
import os
import sys
from pathlib import Path
from typing import Optional, Sequence
from urllib.parse import parse_qs, urlsplit

from guildery.service.demo import Demo

USAGE = """Usage: bin/serve-demo                  serve (the guildery-serve-demo unit runs it)
       bin/serve-demo links [prefix…]  print the link of each file (those whose name starts with a prefix, if given)"""


def handler(demo: Demo) -> type:
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            u = urlsplit(self.path)
            t = parse_qs(u.query).get("t", [""])[0]
            c = http.cookies.SimpleCookie(self.headers.get("Cookie", ""))
            if not demo.allows(t, c["demo"].value if "demo" in c else ""):
                return self.send_error(403)
            f = demo.file(u.path)
            if f is None:
                return self.send_error(404)
            data = f.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(f.name)[0] or "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            if t:
                self.send_header("Set-Cookie", f"demo={demo.token()}; Path=/; HttpOnly")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    return H


def main(argv: Sequence[str], *, home: Path | str, demo: Optional[Demo] = None) -> int:
    demo = demo or Demo(home, port=int(os.environ.get("DEMO_PORT", "8904")))
    args = list(argv)
    if args[:1] == ["links"]:
        print("\n".join(demo.links(args[1:])))
        return 0
    if args:
        print(USAGE, file=sys.stderr)
        return 1
    demo.token()
    srv = http.server.ThreadingHTTPServer(("0.0.0.0", demo.port), handler(demo))
    print(f"serving {demo.root} on 0.0.0.0:{demo.port}", flush=True)
    srv.serve_forever()
    return 0
