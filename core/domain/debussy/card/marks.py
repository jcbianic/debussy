"""marks: where each deposit of a card falls in the thread of its handler, in one place. It touches no file, no process, no ledger: it is
handed the card's artifact groups (`groups`) and the runs of its current handler, and returns the marks (`CardMark`) the conversation tab draws.

    place      a deposit made during a run (from its start to its end, or to now while it goes) is `during` that run; one made between two
               runs is under the `reply` of the last run that ended; one made before the first run, or with no handler, is `lead`. A run
               with no end that does not go (lost) lasts until the next begins
    grouping   the deposits of one type and one version, by one author, at one anchor, are one mark; its files follow the journal
    state      `replaced` when a later version of the type exists, else `current`
    order      the journal's: the place of the mark's first file

and where the text of the thread (`Bubble`: a message a run read, or the reply of a run) names a type of the card, a `cite` mark:
    words      a type is named by its id, its label without the article, or its address (`/cards/{card}/artifacts/{type}/{n}`, any host,
               any `/boards/{b}` before it, `?f=` ignored; a type that declares `cite = false` is named by its address only); the words whole (not inside a name: `cadrage-12`, `cadrage.md`, a path) and whatever the case, the longest first, one type per passage
    once       one mark per bubble and type, the address beating the word; two versions given by address are two marks
    version    the address's (`missing` when the type has no such version); else the last deposited before the bubble, else the first after
               it, else `absent`. A type the same run deposited is not cited in its bubbles: the deposit says it"""

from __future__ import annotations

import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Literal

from debussy.card.relations import Run
from debussy.card.views import ArtifactGroup, CardMark, CardMarkFile
from debussy.kernel.clock import instant

LIVE = ("starting", "running")


def _place(at: str, runs: Sequence[Run], now: str) -> tuple[Literal["lead", "during", "reply"], int]:
    when = instant(at)
    last = 0
    for i, r in enumerate(runs):
        start = instant(r.started_at)
        if when < start:
            break
        end = (
            instant(r.ended_at)
            if r.ended_at
            else instant(now)
            if r.status in LIVE
            else instant(runs[i + 1].started_at)
            if i + 1 < len(runs)
            else instant(now)
        )
        if when <= end:
            return "during", r.n
        last = r.n
    return ("reply", last) if last else ("lead", 0)


@dataclass(frozen=True)
class Bubble:
    """What the thread says: a message a run read (`message`: its place), or, with `message` 0, the reply of that run (`run`: its number)."""

    run: int
    message: int
    at: str
    text: str


# The address of a version, as the console builds it (`cardArtifactPath`); `cards.test.ts` reads this very line and matches it against that function.
ADDRESS = r"/cards/{card}/artifacts/([^/\s?#]+)/(\d+)"
ARTICLE = re.compile(r"^(?:l['\u2019]|le |la |les |the )", re.IGNORECASE)


def _cites(text: str, card: int, words: dict[str, str], types: Collection[str]) -> list[tuple[str, int]]:
    """The (type, version) a text names; version 0 for a word. An address wins over the word of its type; a passage names one type."""
    out: list[tuple[str, int]] = []
    seen = set()
    for m in re.finditer(ADDRESS.replace("{card}", str(card)), text):
        if m[1] in types and (m[1], int(m[2])) not in seen:
            seen.add((m[1], int(m[2])))
            out.append((m[1], int(m[2])))
    rest = re.sub(r"\S*/cards/\d+/artifacts/\S*", " ", text)
    if words:
        pattern = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
        for m in re.finditer(rf"(?<![\w/-])(?:{pattern})(?![\w/-]|\.\w)", rest, re.IGNORECASE):
            t = words[m[0].lower()]
            if all(t != o[0] for o in out):
                out.append((t, 0))
    return out


def marks(groups: Sequence[ArtifactGroup], runs: Sequence[Run], now: str, card: int = 0, bubbles: Sequence[Bubble] = ()) -> list[CardMark]:
    deposits = _deposits(groups, runs, now)
    return deposits + _citations(groups, deposits, runs, now, card, bubbles)


def _citations(
    groups: Sequence[ArtifactGroup], deposits: Sequence[CardMark], runs: Sequence[Run], now: str, card: int, bubbles: Sequence[Bubble]
) -> list[CardMark]:
    types = {t.type: t for g in groups for t in g.types}
    words: dict[str, str] = {}
    named = {k: t for k, t in types.items() if t.cite}  # a type may ask not to be looked for by its words
    for t in named.values():
        words[ARTICLE.sub("", t.label).lower()] = t.type
    words.update({t: t for t in named})  # an id wins over a label that spells like it
    deposited = {(m.run, m.type) for m in deposits if m.where == "during"}
    out: list[CardMark] = []
    for b in sorted(bubbles, key=lambda b: (b.run, b.message == 0, b.message)):
        if not b.run or not b.text:
            continue
        for type_, asked in _cites(b.text, card, words, types):
            if (b.run, type_) in deposited:
                continue
            t = types[type_]
            when = instant(b.at if b.message else next((r.ended_at for r in runs if r.n == b.run and r.ended_at), now))
            # when each version was first deposited
            born = {v.n: min(d.at for d in v.deposits) for v in t.versions if v.deposits}
            latest = max((v.n for v in t.versions), default=0)
            state: Literal["current", "replaced", "absent", "missing"]
            if asked:
                n = asked
                state = "missing" if asked not in {v.n for v in t.versions} else "replaced" if asked < latest else "current"
            else:
                before = [n for n, at in born.items() if instant(at) <= when]
                after = [n for n, at in sorted(born.items()) if instant(at) > when]
                n = max(before) if before else after[0] if after else 0
                state = "absent" if not n else "replaced" if n < latest else "current"
            out.append(
                CardMark(
                    kind="cite",
                    where="message" if b.message else "reply",
                    run=b.run,
                    message=b.message,
                    type=t.type,
                    label=t.label,
                    form=t.form,
                    version=n,
                    latest=latest,
                    state=state,
                    at=born.get(n, ""),
                )
            )
    return out


def _deposits(groups: Sequence[ArtifactGroup], runs: Sequence[Run], now: str) -> list[CardMark]:
    ordered = sorted(runs, key=lambda r: r.started_at)
    found: dict[tuple[str, int, str, str, int], CardMark] = {}
    for g in groups:
        for t in g.types:
            latest = max((v.n for v in t.versions), default=0)
            for v in t.versions:
                for d in v.deposits:
                    where, n = _place(d.at, ordered, now)
                    key = (t.type, v.n, d.actor, where, n)
                    file = CardMarkFile(id=d.id, name=d.name, pruned=d.pruned)
                    if key in found:
                        found[key].files.append(file)
                        continue
                    found[key] = CardMark(
                        kind="deposit",
                        where=where,
                        run=n,
                        type=t.type,
                        label=t.label,
                        form=t.form,
                        version=v.n,
                        latest=latest,
                        state="replaced" if v.n < latest else "current",
                        at=d.at,
                        actor=d.actor,
                        actor_name=d.actor_name,
                        files=[file],
                    )
    return sorted(found.values(), key=lambda m: m.files[0].id)
