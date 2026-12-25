"""gateway: the extension's routes (`POST /usage/events`, `GET /usage/digest`, `DELETE /usage/events`, `POST /usage/analyses`), served while it is loaded (ADR 0057 D7) behind the Director's door."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from fastapi import APIRouter, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError

from debussy.kernel.errors import invalid
from debussy_gateway import Who
from debussy_usage.events import MAX_EVENTS, Batch
from debussy_usage.service import Usage
from debussy_usage.views import Analysed, Analysis, UsageDigest

if TYPE_CHECKING:
    from debussy.build import Debussy

LIMITS = {"batch_events": MAX_EVENTS, "batch_bytes": 65536}


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(tags=["usage"])
    held: list[Usage] = []

    def usage() -> Usage:
        if not held:
            held.append(Usage.of(bricks()))
        return held[0]

    @r.post("/usage/events", status_code=204, response_class=Response)
    async def events(request: Request) -> Response:
        """Record a batch of closed events; anything outside the vocabulary or the bounds refuses the whole batch."""
        body = await request.body()
        if len(body) > LIMITS["batch_bytes"]:
            raise invalid("USAGE_TOO_BIG", f"un lot de {LIMITS['batch_bytes']} octets au plus")
        try:
            batch = Batch.model_validate_json(body)
        except ValidationError as e:
            where = ".".join(str(p) for p in e.errors()[0]["loc"]) if e.errors() else ""
            raise invalid("USAGE_BATCH", f"lot refusé ({where})") from None
        await run_in_threadpool(usage().record, batch)
        return Response(status_code=204)

    @r.get("/usage/digest")
    async def digest(days: int = 7) -> UsageDigest:
        """The last `days` days, said in Markdown (1 to the days kept): read on demand, and again only while it fails."""
        return await run_in_threadpool(usage().digest, days)

    @r.delete("/usage/events", status_code=204, response_class=Response)
    async def clear() -> Response:
        """« Effacer »: delete the whole trace."""
        await run_in_threadpool(usage().clear)
        return Response(status_code=204)

    @r.post("/usage/analyses", status_code=201)
    async def analyse(body: Analysis, who: Who) -> Analysed:
        """« Analyser »: a card on the configured board, the text received joined to its brief byte for byte."""
        return Analysed(card=await run_in_threadpool(usage().analyse, body.days, body.markdown, who))

    return r
