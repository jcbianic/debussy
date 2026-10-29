"""L'application FastAPI. Lecture seule : aucune route n'écrit dans l'état de Guildery.
Les routes suivent src/gateway/http.ts de Debussy (mêmes chemins, mêmes formes d'erreur)."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool

from . import host as host_mod
from .models import CONTRACT_VERSION
from . import stream
from .state import SOURCE

@asynccontextmanager
async def lifespan(_: FastAPI):
    # Le premier calcul à froid coûte ~6 s (7 300 sessions, git pour les vieilles cartes) : fait au démarrage, pas à la 1re requête.
    warm = asyncio.create_task(run_in_threadpool(SOURCE.current))   # noqa: F841 (gardée vivante jusqu au yield)
    yield


app = FastAPI(title="guildery-gateway", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


def respond(body, status: int = 200) -> JSONResponse:
    return JSONResponse(body, status_code=status, headers={"cache-control": "no-store"})


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "v": CONTRACT_VERSION}


@app.get("/api/state")
def state() -> JSONResponse:
    return respond(SOURCE.current().dump())


@app.get("/api/host")
def host() -> JSONResponse:
    SOURCE.current()
    return respond(host_mod.host_view(SOURCE.running).dump())


@app.get("/api/stream")
async def api_stream() -> StreamingResponse:
    return StreamingResponse(stream.events(SOURCE), media_type="text/event-stream",
                             headers={"cache-control": "no-store", "connection": "keep-alive"})


UNSUPPORTED = {"ok": False, "error": {"code": "unsupported", "message": "pas encore servi par cette passerelle"}}


@app.get("/api/sessions")
@app.get("/api/session/{ident}")
@app.get("/api/card/{task}")
def not_yet(ident: str = "", task: str = "") -> JSONResponse:
    # Servis en A4 (sessions, détail de carte) : en attendant, la forme d'erreur de Debussy pour « ce cœur ne le sert pas ».
    return respond(UNSUPPORTED, 404)
