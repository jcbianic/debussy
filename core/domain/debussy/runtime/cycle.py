"""cycle: the runtime's restart and update cycle, run by `debussy start`, one file that owns its three files (ADR 0015, 0064) and their order. Nothing
else names them. Its interface, the verbs of both halves and one read:

    cycle = Cycle(runtime)
    cycle._ask("restart" | "update", target)
                                      the runtime asks the `debussy start` that runs (`Runtime.restart`, `Runtime.update`; private, only
                                      the runtime asks): `<runtime>/RESTART` or `<runtime>/UPDATE`, holding the time it was asked and,
                                      on a second line, the version an update is asked to reach
    cycle.take()                      `debussy start` takes what is asked (an update before a restart): the record `<runtime>/RESTARTED`
                                      is opened and the request removed, in that order, so that the phase never falls to nothing between
                                      them; returns its kind, or None when nothing is asked
    cycle.advance(stage)              an update goes on: `preparing` (what `take` opens it at), `ready` (the next code is prepared aside
                                      while Debussy serves), `switching` (it stops, the new code runs): what the console follows.
                                      Nothing once failed or settled (`pinning` and `pin`, which the former code wrote, still read)
    cycle.fail(why)                   a step failed: Debussy keeps the former code, or restarts on the former definition
    cycle.settle(debussy)             everything is up again, on that version of Debussy: the cycle taken is done (it went through
                                      unless a step failed); a restart asked of a `start` that was gone is dropped. Returns the kind
                                      of the cycle that went through, None when none was taken or a step failed
    cycle.requests()                  the files a request is (`<runtime>/RESTART`, `<runtime>/UPDATE`): what the waiter of `debussy
                                      start`, which imports nothing of Debussy, watches to run the start again
    cycle.phase()                     Phase: nothing | asked (requested, not taken yet) | going (taken, not settled: an update stays
                                      going until settled) | done | failed, with its kind and times. A request is the newest thing: it
                                      shows as asked over an earlier record, which a `start` killed half-way would leave going for good
    cycle._stamp()                    where its three files stand, by `stat` alone: it moves whenever `phase` may (private, only the
                                      runtime asks: `Runtime.stamp`)

A restart asked of a `start` that is not running stays asked. The files and the record's format are those of the former code, which a
runtime may hold across an update: what an update adds (its target, its stage, its pin) comes after, with a default, and the former
code ignores it."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ValidationError

from debussy.kernel.clock import now
from debussy.kernel.stamp import stat_stamp
from debussy.kernel.views import View

Kind = Literal["restart", "update"]
Stage = Literal["", "preparing", "ready", "switching", "pinning"]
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
    target: str = ""  # an update: the version it was asked to reach (empty: its checkout's next commits)
    stage: Stage = ""  # an update going: where it is (empty: not an update, or over)
    pin: str = ""  # what the former code said of a pin it could not push; nothing writes it now, a record may still hold it


class Record(BaseModel):
    """What `<runtime>/RESTARTED` holds: the cycle taken (the format the former code wrote)."""

    kind: Kind
    asked_at: str
    done_at: str | None = None
    ok: bool | None = None  # None: going on; False: a step failed
    why: str = ""
    debussy: str = ""
    target: str = ""
    stage: Stage = ""
    pin: str = ""


class Cycle:
    def __init__(self, runtime: Path, *, clock: Callable[[], str] = now):
        self._runtime, self._clock = runtime, clock

    def _ask(self, kind: Kind, target: str = "") -> str:
        """The time it was asked, which the request holds, on its first line; `target` (an update's version) on its second."""
        at = self._clock()
        file = self._request(kind)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(f"{at}\n{target}" if target else at)
        return at

    def take(self) -> Kind | None:
        kind = self._asked()
        if kind is None:
            return None
        file = self._request(kind)
        at, target = self._asked_at(kind)
        self._keep(Record(kind=kind, asked_at=at or self._clock(), target=target, stage="preparing" if kind == "update" else ""))
        file.unlink(missing_ok=True)
        return kind

    def advance(self, stage: Stage) -> None:
        if (r := self._open()) is not None and r.kind == "update":
            self._keep(r.model_copy(update={"stage": stage}))

    def fail(self, why: str) -> None:
        if (r := self._open()) is not None:
            self._keep(r.model_copy(update={"ok": False, "why": why, "stage": ""}))

    def settle(self, debussy: str) -> Kind | None:
        went: Kind | None = None
        if (r := self._record()) is not None and r.done_at is None:
            self._keep(r.model_copy(update={"done_at": self._clock(), "ok": r.ok is not False, "debussy": debussy, "stage": ""}))
            went = r.kind if r.ok is not False else None
        self._request("restart").unlink(missing_ok=True)
        return went

    def requests(self) -> tuple[Path, Path]:
        """The files whose presence makes `phase` say asked: each is written by a request, and removed by `take`."""
        return self._request("restart"), self._request("update")

    def phase(self) -> Phase:
        if (kind := self._asked()) is not None:
            return Phase(state="asked", kind=kind, asked_at=(asked := self._asked_at(kind))[0], target=asked[1])
        if (r := self._record()) is None:
            return Phase()
        state: Literal["going", "done", "failed"] = "going" if r.done_at is None else "done" if r.ok else "failed"
        return Phase(
            state=state,
            kind=r.kind,
            asked_at=r.asked_at,
            done_at=r.done_at,
            why=r.why,
            debussy=r.debussy,
            target=r.target,
            stage=r.stage,
            pin=r.pin,
        )

    # ------------------------------------------------------------------------------------------------------------------ internals

    def _stamp(self) -> str:
        return stat_stamp([self._request("update"), self._request("restart"), self._runtime / RESTARTED])

    def _request(self, kind: Kind) -> Path:
        return self._runtime / (RESTART if kind == "restart" else UPDATE)

    def _asked(self) -> Kind | None:
        """What is asked: an update first, since it restarts as well."""
        if self._request("update").is_file():
            return "update"
        return "restart" if self._request("restart").is_file() else None

    def _asked_at(self, kind: Kind) -> tuple[str, str]:
        """What a request holds: the time it was asked and its target, each empty when the file says none."""
        try:
            at, _, target = self._request(kind).read_text().strip().partition("\n")
        except OSError:
            return "", ""
        return at.strip(), target.strip()

    def _open(self) -> Record | None:
        """The record of the cycle taken, while it is neither settled nor failed."""
        r = self._record()
        return r if r is not None and r.done_at is None and r.ok is not False else None

    def _record(self) -> Record | None:
        try:
            return Record.model_validate_json((self._runtime / RESTARTED).read_text())
        except OSError, ValidationError:
            return None

    def _keep(self, r: Record) -> None:
        (self._runtime / RESTARTED).parent.mkdir(parents=True, exist_ok=True)
        (self._runtime / RESTARTED).write_text(r.model_dump_json())
