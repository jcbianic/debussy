#!/usr/bin/env python3
"""A stand-in for Mistral's billing API (the page Compte's month allowance, ADR 0020 D12): `fake-mistral.py PORT STATE` listens on 127.0.0.1;
the mode it plays is read from the file STATE at every request, so a test changes it without a restart: `normal` (42 % of the month),
`near` (88 %), `full` (100 %, no payment by use), `payg` (112 %, payment by use), `billed` (no allowance: an initial budget of 0), `denied`
(a 403), `error` (a 500). Every body carries the `Authorization` header it was asked with (`echo`), as the domain's fake does: a key that leaks
into a log or a page would be found."""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RESET = "2999-12-14T09:00:00Z"
state = Path(sys.argv[2])


def budget(mode: str) -> dict:
    used = {"normal": 42.0, "near": 88.0, "full": 100.0, "payg": 112.0}.get(mode, 0.0)
    initial = 0.0 if mode == "billed" else 510.0
    return {"vibe_budget": {"usage_percentage": used, "initial_budget": initial, "currency": "EUR", "reset_at": RESET, "payg_enabled": mode == "payg"}}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        mode = state.read_text().strip() if state.exists() else "normal"
        path = self.path.split("?")[0].removeprefix("/v1/")
        auth = self.headers.get("Authorization", "")
        status, body = 200, {}
        if mode == "denied":
            status, body = 403, {"detail": "forbidden"}
        elif mode == "error":
            status, body = 500, {"detail": "boom"}
        elif path == "billing/budget":
            body = budget(mode)
        elif path == "billing/subscription":
            body = {"plan_name": "TEAM", "payg_enabled": mode == "payg", "vibe_payg_enabled": mode == "payg", "enterprise": False}
        else:
            status, body = 404, {"detail": "not found"}
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({**body, "echo": auth}).encode())

    def log_message(self, *args: object) -> None:
        return None


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
