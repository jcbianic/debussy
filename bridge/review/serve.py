#!/usr/bin/env python3
"""Serve debussy's feedback page (feedback-server.py, vendored unmodified) on a
chosen interface. Off loopback, every request needs the session token: open
/?t=<token> once, and a cookie carries it to the API calls the page makes.

Usage: serve.py <request.json> <bind-host> <port> <token>
"""
import http.cookies
import http.server
import importlib.util
import os
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

request_file, host, port, token = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
sys.argv = [sys.argv[0], request_file, "0"]  # what the vendored module parses at import
spec = importlib.util.spec_from_file_location(
    "feedback_server", Path(__file__).with_name("feedback-server.py"))
fs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fs)


class TokenHandler(fs.FeedbackHandler):
    def _authorized(self):
        query = parse_qs(urlsplit(self.path).query)
        if query.get("t", [""])[0] == token:
            return "set-cookie"
        cookie = http.cookies.SimpleCookie(self.headers.get("Cookie", ""))
        return "ok" if cookie.get("review") and cookie["review"].value == token else None

    def _gate(self, method):
        auth = self._authorized()
        if not auth:
            self.send_response(403)
            self.end_headers()
            return
        if auth == "set-cookie":
            # Drop the token from the URL so it doesn't linger in history.
            self.send_response(303)
            self.send_header("Set-Cookie", f"review={token}; HttpOnly; SameSite=Strict; Path=/")
            self.send_header("Location", urlsplit(self.path).path or "/")
            self.end_headers()
            return
        method(self)

    def do_GET(self):
        self._gate(fs.FeedbackHandler.do_GET)

    def do_POST(self):
        self._gate(fs.FeedbackHandler.do_POST)

    def do_OPTIONS(self):
        self.send_response(403)
        self.end_headers()


server = http.server.HTTPServer((host, port), TokenHandler)
workspace = Path(request_file).parent
(workspace / "server.pid").write_text(str(os.getpid()))
(workspace / "server.port").write_text(str(server.server_address[1]))
server.serve_forever()
