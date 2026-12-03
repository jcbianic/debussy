"""model: the words of the module Runners (ADR 0106), pure. Nothing here touches a file, a process or the ledger.

A **runner** is a place where runs happen: the Hub's own (`HUB`, the shared work) or a Director's machine. `renews` is the rule of a join:
a runner that comes back from its own folder, with its id and its token, keeps its id; any other join is a new runner."""

from __future__ import annotations

import hashlib
import hmac
import re

from debussy.kernel.clock import seconds

HUB = ""  # the id of the Hub's runner, and the director it has: the shared work
PROTOCOL = 1  # the number a runner and its Hub must share
BEAT_S = 25  # a runner asks for its orders about every this many seconds: `seen_at` is written once per beat at most
HEARD_S = 90  # a runner unheard for this long (three beats) is absent
KIND = re.compile(r"[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*")  # `<family>.<verb>`


def digest(token: str) -> str:
    """What is kept of a runner's token: its SHA-256, never the token."""
    return hashlib.sha256(token.encode()).hexdigest()


def renews(held_id: str, held_hash: str, presented_id: str, presented_token: str) -> bool:
    """Whether a join presents the runner `held_id` (with its token's hash `held_hash`): the same folder, so the same runner."""
    return bool(held_id) and held_id == presented_id and hmac.compare_digest(held_hash, digest(presented_token))


def well_formed(kind: str) -> bool:
    """Whether `kind` says `<family>.<verb>`: the module reads no more of an order's kind."""
    return KIND.fullmatch(kind) is not None


def state(taken_at: str, cancelled_at: str, ended_at: str) -> str:
    """Where an order is: `waiting` (given, not taken), `cancelled` (before its take), `taken`, `ended`."""
    if cancelled_at:
        return "cancelled"
    if ended_at:
        return "ended"
    return "taken" if taken_at else "waiting"


def may_cancel(taken_at: str, cancelled_at: str, ended_at: str) -> bool:
    """An order is cancelled before its take only."""
    return state(taken_at, cancelled_at, ended_at) == "waiting"


def beats(seen_at: str, at: str) -> bool:
    """Whether a runner heard at `seen_at` is to be written again at `at`: once per beat at most."""
    return not seen_at or seconds(seen_at, at) >= BEAT_S


def absent(id: str, joined_at: str, seen_at: str, retired_at: str, at: str) -> str:
    """Why work may not be sent to a runner at `at`, `''` when it may: the Hub's is never absent; a retired one is gone; one unheard for
    `HEARD_S` says since when (its join counts as the first time it was heard)."""
    if id == HUB:
        return ""
    if retired_at:
        return f"retiré depuis {retired_at}"
    heard = seen_at or joined_at
    return "" if seconds(heard, at) < HEARD_S else f"silencieux depuis {heard}"


def next_offset(size: int, offset: int, data: bytes, tail: bytes) -> int | None:
    """Where a stream stands after `data` pushed at `offset`, `size` bytes being kept and `tail` what lies from `offset` on: `None` for a gap
    or for a push that disagrees with what is kept; the same size for a push already kept (a push is idempotent)."""
    if offset > size:
        return None
    overlap = size - offset
    return None if tail[:overlap] != data[:overlap] else max(size, offset + len(data))


def proves(held_hash: str, secret: str) -> bool:
    """Whether `secret` is the one whose hash is `held_hash`."""
    return bool(held_hash) and bool(secret) and hmac.compare_digest(held_hash, digest(secret))
