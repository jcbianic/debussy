"""L'application FastAPI. Lecture seule : aucune route n'écrit dans l'état de Guildery."""
from fastapi import FastAPI

CONTRACT_VERSION = 1   # miroir de CONTRACT_VERSION de src/gateway/contract.ts (Debussy 791c1b0)

app = FastAPI(title="guildery-gateway", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "v": CONTRACT_VERSION}
