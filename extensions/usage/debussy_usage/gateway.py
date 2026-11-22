"""gateway: the extension's route, `POST /usage/events`, served while it is loaded (ADR 0057 D7) behind the Director's door."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from fastapi import APIRouter, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError

from debussy.kernel.errors import invalid
from debussy_usage.events import MAX_EVENTS, Batch
from debussy_usage.service import Usage

if TYPE_CHECKING:
    from debussy.build import Debussy

LIMITS = {"batch_events": MAX_EVENTS, "batch_bytes": 65536}


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(tags=["usage"])
    held: list[Usage] = []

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
        if not held:
            held.append(Usage.of(bricks()))
        await run_in_threadpool(held[0].record, batch)
        return Response(status_code=204)

    return r
