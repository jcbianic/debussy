"""Le journal des coupures de la passerelle : une ligne par événement sur stderr (celle d'uvicorn), horodatée en ISO UTC, sans jamais
le contenu d'une requête (ni corps, ni en-têtes, ni chaîne de requête : méthode et chemin seulement).

    2026-10-30T16:02:11.482Z gateway slow GET /api/state status=200 ms=1873 recompute_ms=1432 waiting=3 threads=12
    2026-10-30T16:02:11.490Z gateway error POST /api/command exc=OSError: [Errno 28] No space left on device ms=4 ...
    2026-10-30T16:02:12.000Z gateway start pid=4242 version=56122c4 contract=1
    2026-10-30T16:02:40.000Z gateway stop pid=4242 version=56122c4 contract=1 uptime_s=28

Le contexte de chaque ligne (`recompute_ms`, `waiting`, `threads`) est celui du snapshot au moment de l'événement : si le cœur « n'est pas
joignable » pendant qu'un recalcul de plusieurs secondes tient le verrou, on le voit d'ici.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

from .paths import CODE_ROOT
from .models import CONTRACT_VERSION

SLOW_S = 1.5
STARTED = time.monotonic()


def stamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def emit(event: str, head: str = "", **fields) -> None:
    """Une ligne, jamais une exception (un journal ne doit pas faire tomber la passerelle)."""
    line = f"{stamp()} gateway {event}" + (f" {head}" if head else "") + "".join(f" {k}={v}" for k, v in fields.items() if v is not None)
    try:
        print(line.replace("\n", " ")[:600], file=sys.stderr, flush=True)
    except Exception:   # noqa: BLE001
        pass


def version() -> str:
    """Le commit du code servi (court), `unknown` hors d'un dépôt git."""
    try:
        r = subprocess.run(["git", "-C", str(CODE_ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else "unknown"
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"


def context(source) -> dict:
    """Ce qui dit l'état du snapshot : durée du dernier recalcul, threads en attente du verrou, threads vivants."""
    return dict(recompute_ms=None if source.last_compute_s is None else round(source.last_compute_s * 1000), waiting=source.waiting,
                threads=threading.active_count())


def started(source) -> None:
    emit("start", pid=os.getpid(), version=version(), contract=CONTRACT_VERSION)


def stopped(source) -> None:
    emit("stop", pid=os.getpid(), version=version(), contract=CONTRACT_VERSION, uptime_s=round(time.monotonic() - STARTED), **context(source))


class Journal:
    """Middleware ASGI pur (pas de BaseHTTPMiddleware : il tamponnerait le flux SSE). Mesure jusqu'au premier octet de la réponse et jusqu'à
    sa fin ; le flux (/api/stream) dure par nature, seul son délai de réponse compte et son ouverture/fermeture est dite par stream.py."""

    STREAM = "/api/stream"

    def __init__(self, app, source):
        self.app, self.source = app, source

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        t0, first, status = time.monotonic(), [], [0]

        async def spy(message):
            if message["type"] == "http.response.start":
                first.append(time.monotonic() - t0)
                status[0] = message["status"]
            await send(message)

        what = f"{scope['method']} {scope['path']}"
        try:
            await self.app(scope, receive, spy)
        except Exception as e:   # noqa: BLE001
            emit("error", what, exc=f"{type(e).__name__}: {e}"[:200], ms=round((time.monotonic() - t0) * 1000), **context(self.source))
            raise
        took = first[0] if first and scope["path"] == self.STREAM else time.monotonic() - t0
        if took > SLOW_S:
            emit("slow", what, status=status[0] or None, ms=round(took * 1000), **context(self.source))
