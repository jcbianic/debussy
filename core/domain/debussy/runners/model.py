"""model: the words of the module Runners (ADR 0106), pure. Nothing here touches a file, a process or the ledger.

A **runner** is a place where runs happen: the Hub's own (`HUB`, the shared work) or a Director's machine. `renews` is the rule of a join:
a runner that comes back from its own folder, with its id and its token, keeps its id; any other join is a new runner."""

from __future__ import annotations

import hashlib
import hmac

HUB = ""  # the id of the Hub's runner, and the director it has: the shared work
PROTOCOL = 1  # the number a runner and its Hub must share


def digest(token: str) -> str:
    """What is kept of a runner's token: its SHA-256, never the token."""
    return hashlib.sha256(token.encode()).hexdigest()


def renews(held_id: str, held_hash: str, presented_id: str, presented_token: str) -> bool:
    """Whether a join presents the runner `held_id` (with its token's hash `held_hash`): the same folder, so the same runner."""
    return bool(held_id) and held_id == presented_id and hmac.compare_digest(held_hash, digest(presented_token))
