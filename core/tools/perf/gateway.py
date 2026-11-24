"""gateway: the gateway of the copy under test, served on a local port with no background loop, for the bench's GET reads.

`DEBUSSY_RUNTIME` must name a COPY of the ledger (README.md): the app is built with no sweep, no update check and no watch, so
nothing writes. Card 146's bench tool, run by hand, outside CI."""

from __future__ import annotations

import os
import statistics
import threading
import time
import urllib.error
import urllib.request

import uvicorn

from debussy_gateway.app import create_app


def serve(port: int) -> uvicorn.Server:
    """Start the gateway on `port`, without its lifespan (no background loop), and return once it listens."""
    if not os.environ.get("DEBUSSY_RUNTIME"):
        raise SystemExit("DEBUSSY_RUNTIME must name the runtime of a copy of the ledger (see README.md)")
    app = create_app(sweep_every=0, update_every=0, watch_every=0)
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, lifespan="off", log_level="warning"))
    threading.Thread(target=srv.run, daemon=True).start()
    while not srv.started:
        time.sleep(0.05)
    return srv


class Reader:
    """GET a path of the served gateway, and time it."""

    def __init__(self, port: int) -> None:
        self.base = f"http://127.0.0.1:{port}"

    def get(self, path: str) -> tuple[int, int, float]:
        """(status, bytes, seconds) of one GET."""
        t = time.perf_counter()
        try:
            with urllib.request.urlopen(self.base + path, timeout=900) as h:
                status, body = h.status, h.read()
        except urllib.error.HTTPError as e:
            status, body = e.code, e.read()
        return status, len(body), time.perf_counter() - t

    def warm(self) -> None:
        """Build the app's state once (first read), so it is not counted."""
        self.get("/health")
        self.get("/instance")


def lines(path: str) -> list[str]:
    """The non-empty lines of a data file."""
    with open(path, encoding="utf-8") as f:
        return [s.strip() for s in f if s.strip()]


def median(xs: list[float]) -> float:
    return statistics.median(xs)
