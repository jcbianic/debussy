"""extension: the routes the instance's extensions add to the gateway, found by entry point (ADR 0056, D7). The core names no extension.

    # the extension's package, in its pyproject.toml: the entry point's name is the extension's, its value its gateway module
    [project.entry-points."debussy.gateway"]
    <name> = "debussy_<name>.gateway"

    router(bricks)    the module's router, of the same shape as a brick's: a function of `() -> Debussy` that returns an APIRouter
    LIMITS            optional: the most a person may send it, `{name: number}`, served by `GET /limits` so the console copies none

`Edges(found)` imports the modules of the environment and `mount` includes their routers behind a gate: a route answers only while its
extension is loaded (`debussy.extensions.report`), so one that is off, absent or failed has no route (404, as any path nothing serves)."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from importlib.metadata import entry_points
from types import ModuleType
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, HTTPException

from debussy.build import Debussy

GROUP = "debussy.gateway"

Found = Callable[[], Mapping[str, Callable[[], Any]]]  # what provides gateway modules: extension names, each the loader of its module


def discover() -> dict[str, Callable[[], Any]]:
    """The gateway modules the environment provides: the entry points of the group, by extension name."""
    return {e.name: e.load for e in entry_points(group=GROUP)}


class Edges:
    """The gateway modules of the extensions installed, imported once; a module that does not import is logged and left out."""

    def __init__(self, found: Found = discover) -> None:
        self.modules: dict[str, ModuleType] = {}
        for name, load in found().items():
            try:
                self.modules[name] = load()
            except Exception:  # an extension's own import may fail in any way: Debussy serves without its route
                logging.getLogger("debussy.gateway").warning("the gateway module of extension %r does not import", name, exc_info=True)

    @staticmethod
    def loaded(debussy: Debussy) -> set[str]:
        return {e.name for e in debussy.extensions.report if e.state == "loaded"}

    def limits(self, debussy: Debussy) -> dict[str, dict[str, int]]:
        """The input limits of each extension that is loaded and declares some, by its name."""
        loaded = self.loaded(debussy)
        return {n: dict(m.LIMITS) for n, m in self.modules.items() if n in loaded and getattr(m, "LIMITS", None)}

    def mount(self, app: FastAPI, bricks: Callable[[], Debussy]) -> None:
        """Include the router of each module, each behind the gate of its extension."""
        for name, module in self.modules.items():
            router: APIRouter = module.router(bricks)

            def gate(name: str = name) -> None:
                if name not in self.loaded(bricks()):
                    raise HTTPException(404)

            app.include_router(router, dependencies=[Depends(gate)])
