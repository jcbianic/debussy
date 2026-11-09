"""journal: a card's journal, read in one place. It touches no file, no process, no ledger: it is handed the lines the ledger holds (and
what their boards call their words, and the parties' names) and returns what the card shows of them, the brick's views. A line's data
is written and read here, and nowhere else.

The **journal** is the ordered, append-only list of what happened to a card, each line typed and signed by who declared it: the only
truth about the card. Each line keeps the state the card was at once it was written (the one a `state` line enters), so a journal is
read at any scope: a card's, a board's (the lines of its cards), a lane's (the lines written while a card was at one state of a board),
the instance's (every card's line). Lines always come in the journal's order.

    deposit(card, at, actor, name, d, state)       the line of an artifact deposited: its type, the file where it is kept
    decision(card, at, actor, text, c, state)      the line of a decision taken: which, its option, its note, green or not
    deposited(line) / chosen(line)                 what such a line holds, typed
    facts(state, lines)                            what a board reads of a card: its last deposit of each type, its last decision of each
    artifacts(lines, words) / decisions(lines)     the deposits and the decisions, as the card shows them; taken(line): one decision
    read(lines, cards, names, words)               the lines as a person reads them: each with its card, its state, who wrote it
    WEIGHED                                        the kinds of line a board reads"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from debussy.board import Facts
from debussy.card.model import CardEntry, Choice, Deposit, Entry, EntryKind
from debussy.card.views import ArtifactView, DecisionTaken, JournalLine
from debussy.kernel.caller import Caller, key, shown

WEIGHED: tuple[EntryKind, ...] = ("artifact", "decision")


@dataclass(frozen=True)
class Words:
    """What a board calls its states and its types of artifact now; a word it does not declare (any more) is shown as it is."""

    states: Mapping[str, str] = field(default_factory=dict)
    artifacts: Mapping[str, str] = field(default_factory=dict)


# ---------------------------------------------------------------------------------------------------------------- the lines


def deposit(card: int, at: str, actor: Caller, name: str, d: Deposit, state: str) -> Entry:
    """The line of a file deposited on a card as an artifact: `name`, the name it was deposited with."""
    return Entry(card, at, actor, "artifact", name, data={"type": d.type, "file": d.file}, state=state)


def decision(card: int, at: str, actor: Caller, text: str, c: Choice, state: str) -> Entry:
    """The line of a decision taken on a card: `text`, the decision and its option in words, as the board names them now."""
    data = {"decision": c.decision, "option": c.option, "note": c.note, "green": "1" if c.green else ""}
    return Entry(card, at, actor, "decision", text, data=data, state=state)


def deposited(e: Entry) -> Deposit:
    return Deposit(type=e.data["type"], file=e.data["file"])


def chosen(e: Entry) -> Choice:
    x = e.data
    return Choice(decision=x["decision"], option=x["option"], note=x.get("note", ""), green=bool(x.get("green")))


# ---------------------------------------------------------------------------------------------------------------- the reads


def facts(state: str, lines: Iterable[Entry]) -> Facts:
    """What a board reads of a card: where it is, the place of the last deposit of each type of artifact, and the last decision of each
    (its option, its place), by the journal's order."""
    deposits: dict[str, int] = {}
    decisions: dict[str, tuple[str, int]] = {}
    for e in lines:
        if e.id is None:
            continue
        if e.kind == "artifact":
            deposits[deposited(e).type] = e.id
        elif e.kind == "decision":
            c = chosen(e)
            decisions[c.decision] = (c.option, e.id)
    return Facts(state=state, deposits=deposits, decisions=decisions)


def artifacts(lines: Iterable[Entry], words: Words) -> list[ArtifactView]:
    """The files deposited on a card, in the journal's order, each type as its board names it now."""
    out: list[ArtifactView] = []
    for e in lines:
        if e.kind == "artifact":
            t = deposited(e).type
            out.append(ArtifactView(id=e.id or 0, type=t, label=words.artifacts.get(t, t), name=e.text, at=e.at, actor=key(e.actor)))
    return out


def taken(e: Entry) -> DecisionTaken:
    """A decision's line, as it was taken."""
    c = chosen(e)
    return DecisionTaken(
        id=e.id or 0, decision=c.decision, option=c.option, text=e.text, green=c.green, note=c.note, at=e.at, actor=key(e.actor)
    )


def decisions(lines: Iterable[Entry]) -> list[DecisionTaken]:
    """The decisions taken on a card, in the journal's order."""
    return [taken(e) for e in lines if e.kind == "decision"]


def read(lines: Iterable[Entry], cards: Mapping[int, CardEntry], names: Mapping[str, str], words: Mapping[str, Words]) -> list[JournalLine]:
    """The lines as a person reads them, in the order given: each with its card (from `cards`, by number), the state the card was at,
    as its board names it (`words`, by board), who wrote it (a session by its name, from `names`), and its data."""
    out: list[JournalLine] = []
    for e in lines:
        c = cards[e.card]
        w = words.get(c.board, Words())
        line = JournalLine(
            id=e.id or 0,
            at=e.at,
            actor=key(e.actor),
            actor_name=shown(e.actor, names),
            kind=e.kind,
            text=e.text,
            card=c.id,
            card_title=c.title,
            board=c.board,
            state=e.state,
            state_label=w.states.get(e.state, e.state),
        )
        if e.kind == "artifact":
            t = deposited(e).type
            line = line.model_copy(update={"artifact": t, "label": w.artifacts.get(t, t)})
        elif e.kind == "decision":
            x = chosen(e)
            line = line.model_copy(update={"decision": x.decision, "option": x.option, "green": x.green, "note": x.note})
        out.append(line)
    return out
