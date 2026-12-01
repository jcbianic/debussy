"""service: `Plan`, the deep module of the Plan brick: what the Director means to do before a card is born.

  read(cut)                    the plan at a cut: its columns, one tile per intake still alive, and the intakes still raw. The ledger alone
  create(NewIdea, caller)      an idea typed in: a raw intake, no card
  set(key, change, caller)     one decision (`model.Change`), kept whole or refused; it answers `Changed`, whose `before` undoes it

A decision is read and written in one transaction, under the ledger's lock. Nothing here makes a card."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from debussy.kernel.caller import Caller
from debussy.kernel.caller import key as caller_key
from debussy.kernel.clock import now
from debussy.kernel.errors import invalid, not_found
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import checked_title
from debussy.plan import cut as c
from debussy.plan import model as m
from debussy.plan import definition, files
from debussy.plan.store import PlanStore
from debussy.plan.views import Changed, ColumnView, IntakeView, NewIdea, PlanView, TileView


class Plan:
    def __init__(self, ledger: Ledger, *, clock: Callable[[], str] = now, file: Path | None = None):
        self._store, self._clock, self._lock, self._file = PlanStore(ledger), clock, ledger.lock, file

    def sync(self) -> None:
        """The plan's file read into the ledger, as the boards' folder is: a valid file becomes the definition, a missing one gives the
        defaults, a wrong one leaves the last valid definition standing and the problem is kept beside it. Idempotent."""
        found = files.read(self._file)
        with self._lock, self._store.transaction():
            text, _ = self._store.definition()
            try:
                definition.horizons(found if found is not None else "")
                text, problem = found or "", ""
            except ValueError as e:
                problem = str(e)
            self._store.define(text, problem, self._clock())

    def _horizons(self) -> tuple[str, ...]:
        text, _ = self._store.definition()
        return definition.horizons(text)

    def read(self, cut: c.Cut) -> PlanView:
        c.checked(cut)
        with self._lock:
            intakes, (_, problem), horizons = self._store.all(), self._store.definition(), self._horizons()
        alive = [i for i in intakes if i.triage not in ("dropped", "merged")]
        columns = [
            ColumnView(key=h, tiles=[TileView(kind="intake", intake=IntakeView.of(i)) for i in alive if _horizon(i, horizons) == h])
            for h in (*horizons, "")
        ]
        return PlanView(cut=cut, columns=columns, triage=[IntakeView.of(i) for i in alive if i.triage == "raw"], problem=problem)

    def create(self, new: NewIdea, caller: Caller) -> IntakeView:
        title = checked_title(new.title, required=True)
        with self._lock, self._store.transaction():
            made = m.Intake(
                id=0, source="idea", title=title, brief=new.brief.strip(), created_at=self._clock(), created_by=caller_key(caller),
                seq=self._store.next_seq(),
            )  # fmt: skip
            return IntakeView.of(self._found(self._store.add(made)))

    def set(self, key: str, change: m.Change, caller: Caller) -> Changed:
        n = m.number(key)
        with self._lock, self._store.transaction():
            before, everyone = self._found(n), {i.id: i for i in self._store.all()}
            if change.kind == "placed":
                undo = self._placed(before, change, everyone)
            else:
                self._store.update(m.applied(before, change, everyone))
                undo = m.restoring(before)
        return Changed(key=key, before=undo, after=change)

    def _found(self, n: int) -> m.Intake:
        if (i := self._store.get(n)) is None:
            raise not_found("NOT_FOUND", f"pas d'entrée {m.intake_key(n)!r}")
        return i

    def _placed(self, i: m.Intake, change: m.Change, everyone: dict[int, m.Intake]) -> m.Change:
        """`i` put in a horizon after another intake of it; each horizon it touches is numbered again. The change that puts it back."""
        if change.horizon and change.horizon not in self._horizons():
            raise invalid("HORIZON", f"horizon inconnu : {change.horizon!r}")
        after = m.number(change.after) if change.after else None
        order = _order(everyone, i.horizon)
        undo = m.position(i, order)
        into = _order(everyone, change.horizon)
        if after is not None and (after == i.id or after not in into):
            raise invalid("AFTER", "la place demandée n'est pas dans cet horizon")
        if i.horizon != change.horizon:
            self._number([x for x in order if x != i.id])
        self._number(m.inserted(into, i.id, after))
        self._store.update(replace(self._found(i.id), horizon=change.horizon))
        return undo

    def _number(self, order: list[int]) -> None:
        for seq, n in enumerate(order, 1):
            self._store.update(replace(self._found(n), seq=seq))


def _horizon(i: m.Intake, horizons: tuple[str, ...]) -> str:
    return i.horizon if i.horizon in horizons else ""


def _order(everyone: dict[int, m.Intake], horizon: str) -> list[int]:
    return [i.id for i in sorted(everyone.values(), key=lambda x: (x.seq, x.id)) if i.horizon == horizon]
