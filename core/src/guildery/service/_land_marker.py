"""The marker of a landing in progress: runtime/landing/<slug>, so a console can say « landing » / « queued » for a card.

A landing writes nothing before it ends (land.ok / land.refused), and waiting for runtime/land.lock is silent too. The marker is the
signal: `{"slug", "pid", "phase": "queued" | "running", "since"}`, `queued` until the lock is held, `running` after. It is removed on exit
whatever the outcome (exception, SystemExit, SIGTERM turned into one); a marker whose pid is dead (SIGKILL, power loss) is ignored by `active`.
"""
from __future__ import annotations

import json
import os
import signal
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import quote, unquote

DIR = "runtime/landing"
MAX_AGE_S = 6 * 3600   # a landing never lasts that long: a pid reused by another process cannot keep a card « landing » for ever


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:   # EPERM: it exists, another user's
        return True
    return True


class Marker:
    """`with Marker(home, slug) as m:` then `m.running()` once the lock is held. Best effort: a marker that cannot be written never stops a landing."""

    def __init__(self, home: "Path | str", slug: str, pid: Optional[int] = None):
        self.path = Path(home) / DIR / quote(slug, safe="")
        self.slug, self.pid, self._since = slug, os.getpid() if pid is None else pid, _now()
        self._old = None

    def _write(self, phase: str) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(f".{self.path.name}.{self.pid}.tmp")
            tmp.write_text(json.dumps({"slug": self.slug, "pid": self.pid, "phase": phase, "since": self._since}))
            os.replace(tmp, self.path)
        except OSError:
            pass

    def running(self) -> None:
        self._since = _now()
        self._write("running")

    def __enter__(self) -> "Marker":
        if threading.current_thread() is threading.main_thread():
            try:
                self._old = signal.signal(signal.SIGTERM, lambda n, f: (_ for _ in ()).throw(SystemExit(128 + n)))
            except (ValueError, OSError):
                self._old = None
        self._write("queued")
        return self

    def __exit__(self, *exc) -> None:
        try:
            self.path.unlink()
        except OSError:
            pass
        if self._old is not None:
            try:
                signal.signal(signal.SIGTERM, self._old)
            except (ValueError, OSError):
                pass


def active(home: "Path | str", now: Optional[datetime] = None) -> "dict[str, dict]":
    """{slug: {"phase", "since"}} of the landings in progress: unreadable, malformed, dead-pid and over-age markers are left out."""
    out: dict[str, dict] = {}
    now = now or datetime.now(timezone.utc)
    try:
        entries = list((Path(home) / DIR).iterdir())
    except OSError:
        return out
    for p in entries:
        if p.name.startswith("."):
            continue
        try:
            d = json.loads(p.read_text())
            since = datetime.strptime(d["since"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if not isinstance(d, dict) or d.get("phase") not in ("queued", "running") or not isinstance(d.get("pid"), int) \
                or not _alive(d["pid"]) or (now - since).total_seconds() > MAX_AGE_S:
            continue
        out[str(d.get("slug") or unquote(p.name))] = {"phase": d["phase"], "since": d["since"]}
    return out
