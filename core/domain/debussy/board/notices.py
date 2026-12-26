"""notices: what Board tells its stage stewards, as data (card 410, T2): which cards are due and what each is told, once per entry. Pure: no ledger, no
agent. `stewards.py` runs it. The archivist's message (ADR 0055, D6) and the line of a notice delivered (`staged_text`) are said here."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from debussy.board.model import steward_name
from debussy.card import TARGET_PROOF, stop_told, target_key
from debussy.cycle import Gap
from debussy.kernel.caller import Party, is_director
from debussy.kernel.clock import seconds, shifted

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
    @property
    def pool(self) -> int: ...
    @property
    def stalled(self) -> int: ...
    @property
    def tries(self) -> int: ...
    @property
    def relieve_after(self) -> int: ...


class SignalCard(Protocol):
    """A card alive as `BoardReads.signals` gives it, by its fields."""

    @property
    def id(self) -> int: ...
    @property
    def title(self) -> str: ...
    @property
    def state(self) -> str: ...
    @property
    def state_at(self) -> str: ...
    @property
    def type(self) -> str: ...


class SaidLine(Protocol):
    """A card's journal line, by the fields the watch reads: who wrote it and when."""

    @property
    def actor(self) -> Party: ...
    @property
    def at(self) -> str: ...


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
    counted: Mapping[str, int] = {},
) -> list[Notice]:
    """What each of those cards is told: to the steward, which cards are there and where this one came from; the card's data to the archivist
    of a final state. `came`: the states each went through, the last this one. `counted`: by state, the cards the engine counts for the steward alive
    (what its relief reads, `steward_relieve_after`), the cards of this pass included; a state absent is one whose steward is born at this notice."""
    out = []
    batch = Counter(c.state for c, o in waiting if o.relieve_after and not o.archiving)
    seen: Counter[str] = Counter()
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
            if o.relieve_after:
                seen[c.state] += 1
                m, j = batch[c.state], seen[c.state]
                text += "\n" + _count_said(max(1, counted.get(c.state, m) - (m - j)), o.relieve_after)
            text += f"\nRelis-la : `debussy card show --id {c.id}`."
        out.append(Notice(c, text, c.state, o, o.archiving))
    return out


def _count_said(k: int, n: int) -> str:
    """Where a steward stands in the engine's count of its relief, and that it never refuses nor leaves a card by itself."""
    where = (
        f"carte {k} sur {n}, au compte du board, qui te relève de lui-même à ton premier repos une fois ce compte atteint"
        if k <= n
        else f"carte {k}, au-delà des {n}, au compte du board, qui te relève de lui-même à ton prochain repos"
    )
    return f"Ta relève : {where}. Ne refuse ni ne laisse aucune carte de ton propre chef."


def staged_text(agent: str, n: int, relief: bool) -> str:
    """What a `staged` line says: the agent told, and its relief by rank, or that the notice waits for the next relief."""
    if relief:
        return f"annoncée à {agent}, gardée pour sa relève"
    return f"annoncée à {agent}, relève {n}" if n else f"annoncée à {agent}"


def title_of(o: Posting, state: str, named: str) -> str:
    """The title of the steward of a state (the archivist of a final state) as its post says it."""
    return f"{'Archiviste' if o.archiving else 'Stage Steward'} de l'état {state} du board {named}"


@dataclass(frozen=True)
class Steward:
    """A task steward a card is told to: its name, its title, and the post's `o`; `thread` what the board gives it to hold, as it is born with it
    (`task:<n>`, ADR 0076, H6)."""

    name: str
    title: str
    o: Posting
    thread: str = ""


@dataclass(frozen=True)
class Task:
    """What the pass tells about a card to a task steward or to the Board Steward, once per entry: `text`, the `proof` kept when it was told (its
    `kind` and `key`; `keeper`, the task steward that keeps the card) and, for a stop, `steward` (None: the Board Steward, for a figure over its
    target; with nobody told when `tell` is false, as for a board without a steward). `ask` is the line (kind, text) the core writes to the
    Director's journal with the proof; `line` the core's own `watch` line, said when it was told."""

    card: SignalCard
    text: str
    kind: str
    key: tuple[str, ...]
    keeper: str = ""
    steward: Steward | None = None
    ask: tuple[str, str] | None = None
    tell: bool = True
    line: str = ""


def watched(
    board: str,
    stalled: Sequence[tuple[SignalCard, str, bool, str, str]],
    told: Mapping[int, tuple[str, ...]],
    kept: Mapping[int, str],
    o: Posting,
    now: str,
    questions: Mapping[int, str] = {},
    named: str = "",
    last: Mapping[int, SaidLine] = {},
) -> list[Task]:
    """What each card stalled or silent (`stalled`: each with the stamp it is keyed by, since it stands still or since its journal's last
    line, and whether it is silent, ADR 0046 D2 bis, then whom it waits for and what) is told to a task steward of the board, once per stop or silence: the agent that
    already keeps it (`kept`), or the first with a place in its pool (`o.pool` cards), or a new one, born at its first card. The places
    are counted as if every summons were told; one that is not is chosen again by the next pass.

    A try (ADR 0046, D5) counts the stops of one entry in a state: its key is (`state_at`, n, `since`), n never past `o.tries`, a key of
    the old form (`since`) standing for none before. From the first to the last of `o.tries` the task steward is told, « essai n/N ».
    Past the last, the steward asks first and the core only failing that: it asks the Director, a line of the kind `questions` gives for
    the card (the kind his answer answers; none: no question, ever), when the stop told at the last try still stands `o.stalled` minutes
    after the call, or when the card stops anew with no answer of his since. `last`: by card, the last line among the call (`watch`), the
    question and the Director's answer; his, the new stop is told to the steward again, « après une réponse du Directeur »."""
    keepers = Counter(kept.values())
    numbered = {
        i: steward_name(board, n=i) for i in range(1, len(kept) + len(stalled) + 2)
    }  # the number a keeper's name was given: kept, never read back
    out: list[Task] = []
    for c, since, silent, waits_for, waits_on in sorted(stalled, key=lambda x: x[0].id):
        before, line = told.get(c.id, ()), last.get(c.id)
        n = int(before[1]) if len(before) == 3 and before[0] == c.state_at else 0
        spent, same = n >= o.tries, stop_told(before, since)  # spent: the last try was told in this entry
        kind = questions.get(c.id, "")
        if same and not (spent and kind and line and shifted(line.at, o.stalled * 60) <= now):
            continue
        key = (c.state_at, str(min(n + 1, o.tries)), since)
        if spent and (same or not (line and is_director(line.actor))):
            ask = (kind, _stopped(c, since, now, silent)) if kind else None
            out.append(Task(c, "", "watch", key, kept.get(c.id, ""), ask=ask, tell=False))
            continue
        if c.id in kept:
            name = kept[c.id]
            number = next((i for i, n in numbered.items() if n == name), 0)  # 0: a name this pass did not number, its thread born with it
        else:
            number = next(i for i in range(1, len(keepers) + 2) if keepers[numbered[i]] < o.pool)
            name = numbered[number]
        ago = round(seconds(since, now) / 60)
        what = "travaille sans un mot" if silent else "est arrêtée"
        why = "" if silent else ", sans explication"
        text = f"La carte {c.id} « {c.title} » {what} depuis {since} (il y a {ago} min){why}. Relis-la : `debussy card show --id {c.id}`."
        waits = f"{waits_for} : {waits_on}" if waits_for and waits_on else waits_for or waits_on or "rien d'identifié"
        text += "" if silent else f" Elle attend : {waits}."  # a silent card works: it waits for nothing
        if spent:
            said = "après une réponse du Directeur"
            end = "Debussy l'interroge de nouveau seulement si personne ne l'a fait." if kind else "aucune question ne lui est posée."
            text = f"{text} Après une réponse du Directeur : {end}"
        else:
            said = f"essai {n + 1}/{o.tries}"
            end = "Debussy interroge le Directeur seulement si personne ne l'a fait." if kind else "aucune question ne lui est posée."
            text = f"{text} Essai {n + 1}/{o.tries}." + (f" Dernier essai : {end}" if n + 1 == o.tries else "")
        steward = Steward(name, f"Task Steward {number or name} du board {named or board}", o, f"task:{number}" if number else "")
        out.append(
            Task(
                c,
                text,
                "watch",
                key,
                name,
                steward,
                line=f"signalée à {name}, {said} (arrêtée depuis {since})",
            )
        )
        keepers[name] += c.id not in kept
    return out


def targeted(
    board: str,
    found: Sequence[tuple[SignalCard, Sequence[Gap]]],
    told: Mapping[str, Mapping[int, tuple[str, ...]]],
    steward: bool,
) -> list[Task]:
    """What each card over a target is told to the Board Steward (`steward`: whether the board has one), once per figure and per key (`target_key`): the data and
    where to read it, no verdict. `found`: each live card with its gaps, `told`: the keys kept by proof kind. `steward` false: the board has
    no steward, so nobody is told and the proof is kept all the same, or the pass would judge it again at each turn."""
    out: list[Task] = []
    for c, gaps in found:
        for g in gaps:
            kind, key = TARGET_PROOF[g.measure], target_key(g.measure, c)
            if not g.over or told.get(kind, {}).get(c.id) == key:
                continue
            text = f"La carte {c.id} « {c.title} » (type {c.type}) est hors cible : {_gap_said(g)}. Relis-la : `debussy card show --id {c.id}`."
            out.append(Task(c, text, kind, key, tell=steward))
    return out


def _gap_said(g: Gap) -> str:
    """A figure beside its target, in words: dollars for a cost, a span for the others."""
    if g.measure == "cost":
        return f"coût {g.value:.2f} $ pour {g.target:g} $ visés".replace(".", ",")
    what = f"délai {_span(g.value)}" if g.measure == "lead" else f"séjour de {_span(g.value)} à l'état `{g.state}`"
    return f"{what} pour une cible de {_span(g.target)}"


def _span(seconds: float) -> str:
    """A span in the words a person reads, to the minute: `20 min`, `2 h`, `1 h 5 min`, `3 j 4 h`."""
    minutes = round(seconds / 60)
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    parts = [f"{n} {unit}" for n, unit in ((days, "j"), (hours, "h"), (minutes, "min")) if n]
    return " ".join(parts[:2]) or "0 min"


def _stopped(c: SignalCard, since: str, now: str, silent: bool = False) -> str:
    """The question the core asks the Director of a card stalled for good: that it stopped, and what he may do."""
    ago = round(seconds(since, now) / 60)
    what = "travaille sans un mot" if silent else "est arrêtée"
    return (
        f"La carte {c.id} « {c.title} » {what} depuis {since} (il y a {ago} min) et le task steward n'a pas pu la relancer. "
        "Que faire : la relancer, la déplacer, ou la fermer ?"
    )
