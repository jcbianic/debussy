"""The landings not yet verified by a whole suite (service.land step 8): runtime/land-unverified.json, a list of
{slug, sha, landed_at, tried} since the last green full, written under runtime/land-unverified.lock. A whole suite is due
when LAND_FULL_BATCH (5) landings are waiting or the oldest has waited LAND_FULL_MAX_WAIT_S (20 min); it then runs once, on
main's tip, which holds them all. `tried` marks the ones a red (or failed) full already covered: they stay suspects until the
next green but no longer count toward a threshold, so a red full is not rerun at every tick."""
from __future__ import annotations

from typing import Callable, Mapping

from guildery.repository.state_store import StateStore
from guildery.service._land_ctx import held

STATE = "runtime/land-unverified.json"
STATE_LOCK = "runtime/land-unverified.lock"
FULL_LOCK = "runtime/land-full.lock"
FULL_BATCH = 5                  # landings waiting that make a whole suite due
FULL_MAX_WAIT_S = 20 * 60       # seconds the oldest waiting landing may wait before it does
LOCK_WAIT_S = 30                # the state lock is held for a read and a write only


def thresholds(env: Mapping[str, str]) -> "tuple[int, float]":
    """(LAND_FULL_BATCH, LAND_FULL_MAX_WAIT_S) from the landing's env; not a number, or a batch under 1: the default."""
    def num(name: str, default: float, low: float) -> float:
        raw = str(env.get(name, "")).strip()
        try:
            v = float(raw)
        except ValueError:
            return default
        return v if v >= low else default
    return int(num("LAND_FULL_BATCH", FULL_BATCH, 1)), num("LAND_FULL_MAX_WAIT_S", FULL_MAX_WAIT_S, 0)


def load(store: StateStore) -> "list[dict]":
    doc = store.read(STATE)
    return [e for e in doc if isinstance(e, dict) and e.get("sha")] if isinstance(doc, list) else []


def is_due(entries: "list[dict]", now: float, batch: int, max_wait: float) -> bool:
    waiting = [e for e in entries if not e.get("tried")]
    return bool(waiting) and (len(waiting) >= batch or now - min(float(e.get("landed_at", now)) for e in waiting) >= max_wait)


def suspects(entries: "list[dict]") -> str:
    return ", ".join(f"{e.get('slug', '?')}@{str(e['sha'])[:7]}" for e in entries)


def update(store: StateStore, fn: "Callable[[list[dict]], list[dict]]", sleep: Callable[[float], None],
           monotonic: Callable[[], float]) -> "list[dict] | None":
    """Read, change by `fn`, write the list under the state lock; the new list, None when the lock was not got."""
    with held(store, STATE_LOCK, LOCK_WAIT_S, sleep, monotonic) as got:
        if not got:
            return None
        entries = fn(load(store))
        store.write(STATE, entries)
        return entries


def peek(store: StateStore, sleep: Callable[[float], None], monotonic: Callable[[], float]) -> "list[dict] | None":
    with held(store, STATE_LOCK, LOCK_WAIT_S, sleep, monotonic) as got:
        return load(store) if got else None
