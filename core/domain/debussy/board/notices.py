"""notices: what Board tells its stage stewards, as data (card 410, T2): which cards are due and what each is told, once per entry. Pure: no ledger, no
agent. `stewards.py` runs it. The archivist's message (ADR 0055, D6) and the line of a notice delivered (`staged_text`) are said here."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from debussy.kernel.clock import shifted

ARCHIVED_PER_PASS = 3  # the cards the archivist is told in one pass: the catch-up of the cards already finished is spread (ADR 0056)


class Posting(Protocol):
    """What a board's post gives a stage steward, by the fields a notice reads (Board's `Posting` is one)."""

    @property
    def role(self) -> str: ...
    @property
    def brief(self) -> str: ...
    @property
    def threshold(self) -> int: ...
    @property
    def after(self) -> int: ...
    @property
    def pruning(self) -> bool: ...
    @property
    def archiving(self) -> bool: ...


class SignalCard(Protocol):
    """A card alive as `Cards.signals` gives it, by its fields."""

    @property
    def id(self) -> int: ...
    @property
    def title(self) -> str: ...
    @property
    def state(self) -> str: ...
    @property
    def state_at(self) -> str: ...


@dataclass(frozen=True)
class Notice:
    """What a card is told to its stage steward: the steward (its post's `rules`), the text and the entry it announces (`state`, `state_at`)."""

    card: SignalCard
    text: str
    state: str
    steward: Posting
    archiving: bool


def entry(c: SignalCard) -> tuple[str, str]:
    """The entry of a card: the state and when it entered it."""
    return c.state, c.state_at


def archiving(c: SignalCard, outcome: str, pruning: bool) -> str:
    """What the archivist is told of a card that stayed at a final state: the data (the card, its state and since when, delivered or
    closed, whether the instance asks to prune) and where to read it; what to do is its agent's instructions (ADR 0055, D6)."""
    how = "livrée" if outcome == "success" else "fermée sans être livrée"
    head = f"La carte {c.id} « {c.title} » est {how} : elle est restée à l'état `{c.state}` depuis {c.state_at}."
    ask = " L'instance demande l'élagage de ses artefacts (`[archive] prune`)." if pruning else ""
    return f"{head}{ask} Relis-la : `debussy card show --id {c.id}`."


def due(
    live: Sequence[SignalCard],
    told: dict[int, tuple[str, ...]],
    stage: Callable[[str], Posting | None],
    now: str,
    aside: Sequence[int],
) -> list[tuple[SignalCard, Posting]]:
    """The cards that entered a state naming a stage steward and were not told this entry, in the order they entered (the steward says
    `after`: once the card has stayed that long); the cards put aside are summoned by no one, their proof is not written."""
    away = set(aside)
    out = []
    for c in sorted(live, key=lambda c: (c.state_at, c.id)):
        o = stage(c.state)
        if c.id in away or o is None or told.get(c.id) == entry(c) or (o.after and shifted(c.state_at, o.after * 60) > now):
            continue
        out.append((c, o))
    return out


def noticed(
    waiting: Sequence[tuple[SignalCard, Posting]],
    live: Sequence[SignalCard],
    came: dict[int, list[str]],
    outcome: Callable[[str], str],
) -> list[Notice]:
    """What each of those cards is told: to the steward, which cards are there and where this one came from; the card's data to the archivist
    of a final state. `came`: the states each went through, the last this one."""
    out = []
    for c, o in waiting:
        if o.archiving:
            text = archiving(c, outcome(c.state), o.pruning)
        else:
            moves = came.get(c.id, [])
            there = [x.id for x in live if x.state == c.state and x.id != c.id]
            where = f"venue de `{moves[-2]}`" if len(moves) > 1 else "née là"
            sojourn = f"est dans l'état `{c.state}` depuis {c.state_at}" if o.after else f"est entrée dans l'état `{c.state}`"
            text = f"La carte {c.id} « {c.title} » {sojourn} ({where}). " + (
                f"Les cartes déjà là : {', '.join(map(str, there))}." if there else "Aucune autre carte n'y est."
            )
            text += f"\nRelis-la : `debussy card show --id {c.id}`."
        out.append(Notice(c, text, c.state, o, o.archiving))
    return out


def staged_text(agent: str, n: int, relief: bool) -> str:
    """What a `staged` line says: the agent told, and its relief by rank, or that the notice waits for the next relief."""
    if relief:
        return f"annoncée à {agent}, gardée pour sa relève"
    return f"annoncée à {agent}, relève {n}" if n else f"annoncée à {agent}"


def title_of(o: Posting, state: str, named: str) -> str:
    """The title of the steward of a state (the archivist of a final state) as its post says it."""
    return f"{'Archiviste' if o.archiving else 'Stage Steward'} de l'état {state} du board {named}"
