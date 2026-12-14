"""host: the Host brick over HTTP. Each route calls `Host` and returns its view.

GET  /host                       the machine now: its numbers, its measures and their levels, its level (cheap: the console polls it)
GET  /host/history?period=24h    its samples over the period (24h, 7d, 30d), in buckets; 422 for another period"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter

from debussy.build import Debussy
from debussy.host import HostHistory, HostView
from debussy_gateway.lanes import Route


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(route_class=Route, prefix="/host", tags=["host"])

    @r.get("", response_model=HostView)
    def get_host() -> HostView:
        return bricks().host.now()

    @r.get("/history", response_model=HostHistory)
    def get_history(period: str = "24h") -> HostHistory:
        return bricks().host.history(period)

    return r
