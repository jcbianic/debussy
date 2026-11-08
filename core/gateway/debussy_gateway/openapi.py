"""openapi: the gateway's contract, its OpenAPI document as JSON. It is the source of the console's types: the console never writes a
view's shape by hand, it generates it (`pnpm gen:gateway` in core/console: this document, then `app/utils/gateway.gen.ts`), and a test
of each side fails while either is stale.

    uv run python -m debussy_gateway.openapi > console/gateway.openapi.json"""

from __future__ import annotations

import json
from typing import Any

from debussy_gateway.app import create_app


def document() -> dict[str, Any]:
    """The OpenAPI document of every route. Nothing is opened: the bricks are built on a request's first use, never here."""
    return create_app(sweep_every=0).openapi()


def text() -> str:
    return json.dumps(document(), indent=2, ensure_ascii=False) + "\n"


def main() -> None:  # pragma: no cover - a print, its text is tested
    print(text(), end="")


if __name__ == "__main__":  # pragma: no cover
    main()
