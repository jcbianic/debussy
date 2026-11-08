"""openapi: the gateway's contract, its OpenAPI document as JSON, printed. It is the source of the console's types: the console never
writes a view's shape by hand, it generates `app/utils/gateway.gen.ts` from this (`pnpm gen:gateway`, which `pnpm typecheck` runs).

    uv run python -m debussy_gateway.openapi"""

from __future__ import annotations

import json
from typing import Any

from debussy_gateway.app import create_app


def document() -> dict[str, Any]:
    """The OpenAPI document of every route. Nothing is opened: the bricks are built on a request's first use, never here."""
    return create_app(sweep_every=0).openapi()


if __name__ == "__main__":  # pragma: no cover - a print of `document()`
    print(json.dumps(document(), ensure_ascii=False))
