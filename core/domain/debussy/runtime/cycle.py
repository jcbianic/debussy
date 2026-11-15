"""cycle: the runtime's restart and update cycle, run by `debussy start`, one file that owns its three files (ADR 0015, 0064) and their order. Nothing
else names them. Its interface, the verbs of both halves and one read:

    cycle = Cycle(runtime)
    cycle.ask("restart" | "update")   the runtime asks the `debussy start` that runs: `<runtime>/RESTART` or `<runtime>/UPDATE`, holding
                                      the time it was asked
    cycle.take()                      `debussy start` takes what is asked (an update before a restart): the record `<runtime>/RESTARTED`
                                      is opened and the request removed, in that order, so that the phase never falls to nothing between
                                      them; returns its kind, or None when nothing is asked
    cycle.fail(why)                   a step failed: Debussy keeps the former code, or restarts on the former definition
    cycle.settle(debussy)             everything is up again, on that version of Debussy: the cycle taken is done (it went through
                                      unless a step failed); a restart asked of a `start` that was gone is dropped. Returns the kind
                                      of the cycle that went through, None when none was taken or a step failed
    cycle.phase()                     Phase: nothing | asked (requested, not taken yet) | going (taken, not settled: an update stays
                                      going until settled) | done | failed, with its kind and times. A request is the newest thing: it
                                      shows as asked over an earlier record, which a `start` killed half-way would leave going for good

A restart asked of a `start` that is not running stays asked. The files and the record's format are those of the former code, which a
runtime may hold across an update."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ValidationError

from debussy.kernel.clock import now
from debussy.kernel.views import View

Kind = Literal["restart", "update"]
RESTART = "RESTART"  # in the runtime's folder: a restart asked
UPDATE = "UPDATE"  # in the runtime's folder: an update asked
RESTARTED = "RESTARTED"  # in the runtime's folder: how the cycle taken goes, written as it goes


class Phase(View):
    """Where the cycle is, with the kind of restart or update it is about (None: nothing yet) and when."""

    state: Literal["nothing", "asked", "going", "done", "failed"] = "nothing"
    kind: Kind | None = None
    asked_at: str = ""
    done_at: str | None = None  # done or failed: when everything was up again
    why: str = ""  # failed, or going on after a step failed: which step
    debussy: str = ""  # done: the version of Debussy that came up


class Record(BaseModel):
    """What `<runtime>/RESTARTED` holds: the cycle taken (the format the former code wrote)."""

    kind: Kind
    asked_at: str
    done_at: str | None = None
    ok: bool | None = None  # None: going on; False: a step failed
    why: str = ""
    debussy: str = ""


class Cycle:
    def __init__(self, runtime: Path, *, clock: Callable[[], str] = now):
        self._runtime, self._clock = runtime, clock

    def ask(self, kind: Kind) -> str:
        """The time it was asked, which the request holds."""
        at = self._clock()
        file = self._request(kind)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(at)
        return at

    def take(self) -> Kind | None:
        kind = self._asked()
        if kind is None:
            return None
        file = self._request(kind)
        try:
            at = file.read_text().strip() or self._clock()
        except OSError:
            at = self._clock()
        self._keep(Record(kind=kind, asked_at=at))
        file.unlink(missing_ok=True)
        return kind

    def fail(self, why: str) -> None:
        if (r := self._record()) is not None and r.done_at is None:
            self._keep(r.model_copy(update={"ok": False, "why": why}))

    def settle(self, debussy: str) -> Kind | None:
        went: Kind | None = None
        if (r := self._record()) is not None and r.done_at is None:
            self._keep(r.model_copy(update={"done_at": self._clock(), "ok": r.ok is not False, "debussy": debussy}))
            went = r.kind if r.ok is not False else None
        self._request("restart").unlink(missing_ok=True)
        return went

    def phase(self) -> Phase:
        if (kind := self._asked()) is not None:
            try:
                at = self._request(kind).read_text().strip()
            except OSError:
                at = ""
            return Phase(state="asked", kind=kind, asked_at=at)
        if (r := self._record()) is None:
            return Phase()
        state: Literal["going", "done", "failed"] = "going" if r.done_at is None else "done" if r.ok else "failed"
        return Phase(state=state, kind=r.kind, asked_at=r.asked_at, done_at=r.done_at, why=r.why, debussy=r.debussy)

    # ------------------------------------------------------------------------------------------------------------------ internals

    def _request(self, kind: Kind) -> Path:
        return self._runtime / (RESTART if kind == "restart" else UPDATE)

    def _asked(self) -> Kind | None:
        """What is asked: an update first, since it restarts as well."""
        if self._request("update").is_file():
            return "update"
        return "restart" if self._request("restart").is_file() else None

    def _record(self) -> Record | None:
        try:
            return Record.model_validate_json((self._runtime / RESTARTED).read_text())
        except OSError, ValidationError:
            return None

    def _keep(self, r: Record) -> None:
        (self._runtime / RESTARTED).parent.mkdir(parents=True, exist_ok=True)
        (self._runtime / RESTARTED).write_text(r.model_dump_json())
