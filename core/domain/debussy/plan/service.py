"""service: `Plan`, the deep module of the Plan brick: what the Director means to do before a card is born.

  read(cut)                    the plan at a cut: its columns, one tile per intake still alive, and the intakes still raw. The ledger alone
  create(NewIdea, caller)      an idea typed in: a raw intake, no card
  set(key, change, caller)     one decision (`model.PlanChange`), kept whole or refused; it answers `Changed`, whose `before` undoes it

A decision is read and written in one transaction, under the ledger's lock. Nothing here makes a card."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from debussy.board import Boards
from debussy.card import Arm, Cards, CardView, NewCard
from debussy.kernel.caller import Caller
from debussy.kernel.caller import key as caller_key
from debussy.kernel.clock import now
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import TITLE_MAX, checked_title
from debussy.plan import cut as c
from debussy.plan import definition, files, progress
from debussy.plan import model as m
from debussy.plan.store import PlanStore
from debussy.plan.views import (
    Changed,
    ColumnView,
    IntakeProgress,
    IntakeView,
    NewIdea,
    PlanArming,
    PlanIssue,
    PlanIssues,
    PlanView,
    TakeIssue,
    TileView,
)


class Plan:
    def __init__(
        self,
        ledger: Ledger,
        *,
        clock: Callable[[], str] = now,
        file: Path | None = None,
        boards: Boards | None = None,
        cards: Cards | None = None,
    ):
        self._store, self._clock, self._lock, self._file = PlanStore(ledger), clock, ledger.lock, file
        self._boards, self._cards = boards, cards
        self._arming = threading.Lock()  # one arming at a time: Card creates, then the plan writes, without a transaction in common

    def issues(self, fresh: bool = False) -> PlanIssues:
        """The issues of every group of every board, read on GitHub through Card (`fresh`: asked anew; never otherwise), each once, those
        already taken into the plan left out (dropped or merged included). A group GitHub does not answer for is said in `failure`."""
        if self._boards is None or self._cards is None:
            return PlanIssues(issues=[])
        with self._lock:
            known = {i.source for i in self._store.all()}
        found: dict[str, PlanIssue] = {}
        failures: list[str] = []
        for board in self._boards.list().boards:
            for group in board.issues:
                try:
                    read = self._cards.armable(board.id, group.id, fresh)
                except DomainError as e:
                    failures.append(e.why)
                    continue
                for x in read.issues:
                    found.setdefault(x.issue.ref, PlanIssue(
                        source=x.issue.ref, number=x.issue.number, title=x.issue.title, body=x.issue.body, url=x.issue.url,
                        board=board.id, group=group.id, card=x.card,
                    ))  # fmt: skip
        return PlanIssues(
            issues=[i for i in found.values() if f"issue:{i.source}" not in known], failure="; ".join(dict.fromkeys(failures))
        )

    def take(self, req: TakeIssue, caller: Caller) -> IntakeView:
        """An issue of a board's group taken into the plan, raw: from then on it is an intake like an idea, and the group offers it no more.
        Taking one already taken gives the intake it made."""
        if self._cards is None:
            raise not_found("NOT_FOUND", "pas d'issue à prendre")
        read = self._cards.armable(req.board, req.group)
        if (x := next((x for x in read.issues if x.issue.number == req.number), None)) is None:
            raise refused("NOT_IN_GROUP", f"l'issue #{req.number} de {read.repository} n'est pas dans le groupe « {read.group.label} »")
        source = f"issue:{x.issue.ref}"
        with self._lock, self._store.transaction():
            if (had := next((i for i in self._store.all() if i.source == source), None)) is not None:
                return IntakeView.of(had)
            made = m.Intake(
                id=0, source=source, title=x.issue.title.splitlines()[0][:TITLE_MAX] if x.issue.title.strip() else x.issue.ref,
                brief=x.issue.body.strip(), created_at=self._clock(), created_by=caller_key(caller), board=read.board, grp=read.group.id,
                seq=self._store.next_seq(),
            )  # fmt: skip
            return IntakeView.of(self._found(self._store.add(made)))

    def arm(self, key: str, caller: Caller) -> CardView:
        """A ready intake born as a card, by Card's common creation: `NewCard` for an idea, `Arm` for an issue. Once: an intake that has its
        card is refused (ARMED), so is one not ready (NOT_READY). The intake then reads its card's state, which no change of the plan can
        undo. One arming at a time, under a lock of its own (the ledger's is not held while Card reaches GitHub)."""
        if self._cards is None:
            raise not_found("NOT_FOUND", "pas de carte à armer")
        with self._arming:
            with self._lock:
                i = self._found(m.number(key))
            if i.card is not None:
                raise refused("ARMED", f"{key} a déjà sa carte : #{i.card}")
            if i.triage != "ready":
                raise refused("NOT_READY", "seule une entrée prête s'arme")
            born: NewCard | Arm = (
                NewCard(title=i.title, brief=i.brief, board=i.board, type=i.type)
                if i.source == "idea"
                else Arm(board=i.board, group=i.grp, issue=int(i.source.rpartition("#")[2]), type=i.type)
            )
            card = self._cards.create(born, caller)
            with self._lock, self._store.transaction():
                self._store.update(replace(self._found(i.id), card=card.id))
            return card

    def arming(self, key: str) -> PlanArming:
        """What arming `key` would meet: the load of the board it would be armed on, its place (`capacity`, 0: no limit), what works and what
        waits there. Asked when the Director opens the arming, never polled; the ledger alone."""
        if self._cards is None or self._boards is None:
            raise not_found("NOT_FOUND", "pas de board où armer")
        with self._lock:
            i = self._found(m.number(key))
        if i.card is not None:
            raise refused("ARMED", f"{key} a déjà sa carte : #{i.card}")
        if i.triage != "ready":
            raise refused("NOT_READY", "seule une entrée prête s'arme")
        line = next((b for b in self._cards.lines().boards if b.board == i.board), None)
        if line is None:
            raise not_found("NOT_FOUND", f"pas de board {i.board!r}")
        if line.problem:
            raise refused("BOARD_PROBLEM", f"le board {line.board_name} ne se lit plus : {line.problem}")
        capacity = self._boards.capacity(i.board)
        return PlanArming(
            key=key, board=line.board, board_name=line.board_name, capacity=capacity, running=line.running, queued=line.queued,
            full=0 < capacity <= line.running, paused=line.paused,
        )  # fmt: skip

    def sync(self) -> None:
        """The plan's file read into the ledger, as the boards' folder is: a valid file becomes the definition, a missing one gives the
        defaults, a wrong one leaves the last valid definition standing and the problem is kept beside it. Idempotent."""
        found = files.read(self._file)
        with self._lock:
            kept, was = self._store.definition()
        text, problem = kept, ""
        try:
            definition.horizons(found or "")
            text = found or ""
        except ValueError as e:
            problem = str(e)
        if (text, problem) == (kept, was):
            return  # nothing changed: the pass writes nothing, so the ledger's mark stays
        with self._lock, self._store.transaction():
            self._store.define(text, problem, self._clock())

    def _horizons(self) -> tuple[str, ...]:
        text, _ = self._store.definition()
        return definition.horizons(text)

    def read(self, cut: c.Cut) -> PlanView:
        c.checked(cut)
        with self._lock:
            intakes, (_, problem), horizons = self._store.all(), self._store.definition(), self._horizons()
        alive = [i for i in intakes if i.triage not in ("dropped", "merged")]
        seen = self._progress(alive)  # one batch of Card's, the ledger alone
        views = {i.id: IntakeView.of(i, seen.get(i.id)) for i in alive}
        armed = [v for i in alive if (v := views[i.id]).progress is not None or v.card is not None]
        columns = [
            ColumnView(key=definition.LIVE, live=True, tiles=[TileView(kind="intake", intake=v) for v in armed]),
            *(
                ColumnView(key=h, tiles=[TileView(kind="intake", intake=views[i.id]) for i in alive if views[i.id] not in armed and _horizon(i, horizons) == h])
                for h in (*horizons, "")
            ),
        ]  # fmt: skip
        raw = [views[i.id] for i in alive if i.triage == "raw" and views[i.id] not in armed]
        return PlanView(cut=cut, columns=columns, triage=raw, problem=problem)

    def _progress(self, alive: list[m.Intake]) -> dict[int, IntakeProgress]:
        """What each armed intake reads of its card, by the intake's number: a card the plan wrote down, or the card an issue was armed
        from on its board (found by the issue). One batch for all of them; none when there is no Card."""
        if self._cards is None:
            return {}
        ids = [i.card for i in alive if i.card is not None]
        issues = [i.source.removeprefix("issue:") for i in alive if i.card is None and i.source.startswith("issue:")]
        if not ids and not issues:
            return {}
        found = self._cards.progress(ids=ids, issues=issues)
        by_issue = {p.issue: p for p in found.values() if p.issue}
        made = {}
        for i in alive:
            p = found.get(i.card) if i.card is not None else by_issue.get(i.source.removeprefix("issue:"))
            if p is not None:
                made[i.id] = progress.of(p)
        return made

    def create(self, new: NewIdea, caller: Caller) -> IntakeView:
        title = checked_title(new.title, required=True)
        with self._lock, self._store.transaction():
            made = m.Intake(
                id=0, source="idea", title=title, brief=new.brief.strip(), created_at=self._clock(), created_by=caller_key(caller),
                seq=self._store.next_seq(),
            )  # fmt: skip
            return IntakeView.of(self._found(self._store.add(made)))

    def set(self, key: str, change: m.PlanChange, caller: Caller) -> Changed:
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

    def _placed(self, i: m.Intake, change: m.PlanChange, everyone: dict[int, m.Intake]) -> m.PlanChange:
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
