"""clock: the ledger's time stamps (UTC, to the second) and its ids. Bricks take them as arguments, so a test can read them."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

STAMP = "%Y-%m-%dT%H:%M:%SZ"


def now() -> str:
    return datetime.now(UTC).strftime(STAMP)


def new_id() -> str:
    return str(uuid.uuid4())
