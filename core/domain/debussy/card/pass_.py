"""The engine's pass, in the brick Card: what a pass reads of the ledger and the board's rules to decide who works, who waits and what
is due: the board's line (`Pass.line`: its capacity held against its cards; `turns`, `lines`, pure), a routine's state and the cards
the due ones open (`routine`, `open_due`), a card's orchestrator started (`start`) and how it is addressed (`orchestrator`,
`address`, `repositories_brief`). `Cards` owns the verbs and the order of the pass (`Cards.sweep`) and asks this for each step; the
card a routine opens is `Cards`' too, handed in as `open`. Not exported by the brick: `Cards` alone uses it."""

from __future__ import annotations

import builtins
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any, Literal

from debussy.agent import Assignments, AssignmentTell, AssignmentView, Birth
from debussy.board import Boards, Orchestration, RoutineView, Rules
from debussy.card import model as d
from debussy.card.model import CardEntry
from debussy.card.store import CardStore
from debussy.card.views import CardView, RoutineState
from debussy.cycle import Cycles, Facts
from debussy.kernel.caller import Caller, engine
from debussy.kernel.errors import DomainError


class Pass:
    def __init__(
        self,
        store: CardStore,
        lock: Any,
        agents: Assignments,
        boards: Boards,
        *,
        open: Callable[[str, RoutineView, Caller], CardView],
        clock: Callable[[], str],
        paused: Callable[[], bool],
        quota: Callable[[str], bool],
    ):
        """`open`: the card a routine opens, born as any card of its board (`Cards`', the verb that writes it)."""
        self._store, self._lock, self._agents, self._boards = store, lock, agents, boards
        self._open, self._clock, self._paused, self._quota = open, clock, paused, quota

    def open_due(self, board: str, rules: Rules, cycles: Cycles) -> builtins.list[int]:
        """The cards the routines of the board that are due open, one at a time, each judged on the board as the one before left it
        (two routines that ask the last place do not both open). Nothing while Debussy is paused. A routine that fails to open its
        card (its board edited meanwhile) is left for the next pass, the others go on."""
        opened: list[int] = []
        for r in rules.routines:
            if self._paused() or self.routine(board, r, cycles).held:
                continue
            try:
                opened.append(self._open(board, r, engine("routine")).id)
            except DomainError:
                continue
        return opened

    def routine(self, board: str, r: RoutineView, cycles: Cycles) -> RoutineState:
        """Where a routine is now: its last card, when it is due, and the first thing that holds it back, in the order the Director
        would ask: the switch, the pause, its card in flight, its interval, the quota, the places. The quota, which is read outside the
        ledger, is asked last, and only if nothing else holds the routine."""
        with self._lock:
            off = r.id in self._store.routines_off(board)
            last = self._store.last_routines(board).get(r.id)
        turns, live = self.line(board, cycles)
        due = d.due_at(last.created_at, r.every) if last else ""
        held: Literal["", "off", "paused", "running", "waiting", "quota", "places"] = ""
        why = ""
        if off:
            held, why = "off", "coupée sur cette machine"
        elif self._paused():
            held, why = "paused", "Debussy est en pause"
        elif turns.paused:
            held, why = "paused", "le board est en pause"
        elif last is not None and last.id in live:
            held, why = "running", f"la carte {last.id} de cette routine travaille encore"
        elif due > self._clock():
            held, why = "waiting", f"prochaine à {due}"
        elif r.quota and not self._quota(r.quota):
            held, why = "quota", f"le quota dépasse « {r.quota} »"
        elif r.places and (spare := turns.spare) is not None and spare < r.places:
            held, why = "places", f"il faut {r.places} {'place libre' if r.places == 1 else 'places libres'}, il en reste {spare}"
        return RoutineState(
            routine=r, on=not off, card=last.id if last else 0, last_at=last.created_at if last else "", next_at=due, held=held, why=why
        )

    def start(self, c: CardEntry, rules: Rules, caller: Caller) -> bool:
        """The card's orchestrator started on its brief, in the board's workdir; whether it was (a refusal, the pause, is not)."""
        orchestrator = self.orchestrator(c.id)  # born by a start the pause refused: no session yet
        if (o := rules.cards.orchestration(c.type)) is None or (orchestrator is not None and orchestrator.current is not None):
            return False
        try:
            tell = (
                AssignmentTell(name=orchestrator.key)
                if orchestrator
                else self.address(c, o, self._boards.workdir(c.board), "", self.repositories_brief(c))
            )
            self._agents.tell(tell, caller)
        except DomainError:
            return False
        return True

    def line(self, board: str, cycles: Cycles) -> tuple[d.Turns, dict[int, CardEntry]]:
        """The board's capacity held against all its cards that are not at an end state nor archived: who works, who waits, and those
        cards by number. A read of the ledger: the pass and a birth ask it."""
        ends = [s.id for s in cycles.cards.states if s.end]
        with self._lock:
            live = self._store.listed(board=board, outside=ends)
            aside = self._store.paused(c.id for c in live)
        assignments = self._agents.owned_by([f"card:{c.id}" for c in live])
        turns = self.turns(self._boards.capacity(board), self._boards.paused(board), cycles, live, assignments, aside)
        return turns, {c.id: c for c in live}

    @staticmethod
    def turns(
        capacity: int, paused: bool, cycles: Cycles, cards: Sequence[CardEntry], assignments: Mapping[str, Any], aside: Iterable[int] = ()
    ) -> d.Turns:
        """`capacity` held against `cards` (`assignments`: those each card owns, by owner), a `paused` board giving no place: a card at an
        end state, put `aside` by the Director (it neither works nor waits: ADR 0059) or whose type gives no orchestrator holds no place; one whose orchestrator has a session works (or has a sub-session with
        a message waiting); the others wait, the oldest first."""
        ends = {s.id for s in cycles.cards.states if s.end}
        gives: dict[str, bool] = {}
        away = set(aside)
        active: list[int] = []
        waiting: list[int] = []
        for c in sorted(cards, key=lambda c: c.id):
            if (
                c.state in ends
                or c.id in away
                or not gives.setdefault(c.type, cycles.cards.type_of(Facts(type=c.type)).orchestrator is not None)
            ):
                continue
            if (current := assignments[f"card:{c.id}"].current()) is None:
                waiting.append(c.id)
            elif current.status in ("held", "starting", "running") or current.tree_active or current.tree_pending or current.pending:
                # a run, a gate, a sub-session at work or waiting, a message to be read; otherwise it rests, consumes nothing
                active.append(c.id)
        return d.Turns(capacity, tuple(active), tuple(waiting), paused)

    @staticmethod
    def lines(capacities: Mapping[str, int], pauses: Mapping[str, str], cards: Sequence[CardEntry]) -> dict[str, d.StateLine]:
        """The board's capacities and pauses for its states held against `cards` (those not archived): who has a place at each state
        that has a limit or is paused, who is in line."""
        return {
            s: d.lined(capacities.get(s, 0), [(c.id, c.state_at) for c in cards if c.state == s], pauses.get(s, ""))
            for s in {*capacities, *pauses}
        }

    def repositories_brief(self, c: CardEntry) -> str:
        """What the card's orchestrator is told of its board's repositories (nothing for a board with one), read with the lock released."""
        return d.repositories_brief(c, self._boards.repositories(c.board) if c.board else [])

    @staticmethod
    def address(c: CardEntry, o: Orchestration, cwd: str, text: str = "", repositories: str = "") -> AssignmentTell:
        """A message to the card's orchestrator, born with it when it has none: its role for the card, its sessions working in `cwd`
        (its board's `workdir`), and its brief, what its board says, its repositories when it has several, and its card."""
        birth = Birth(
            role=o.role,
            owner=f"card:{c.id}",
            title=f"Orchestrateur de la carte {c.id}",
            cwd=cwd,
            brief=d.briefed(c, o.brief, repositories),
            over=o.over,
            threshold=o.threshold,
        )
        return AssignmentTell(name=d.orchestrator(c.id), text=text, birth=birth)

    def orchestrator(self, card: int) -> AssignmentView | None:
        """The card's orchestrator: the agent it owns, whatever its role, the one not archived first (ADR 0032, D3)."""
        return self._agents.owned(f"card:{card}").assignment()
