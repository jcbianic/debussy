"""L'application FastAPI. Lecture seule : aucune route n'écrit dans l'état de Guildery.
Les routes suivent src/gateway/http.ts de Debussy (mêmes chemins, mêmes formes d'erreur)."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from . import host as host_mod
from .models import CONTRACT_VERSION
from .state import SOURCE

app = FastAPI(title="guildery-gateway", docs_url=None, redoc_url=None, openapi_url=None)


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
