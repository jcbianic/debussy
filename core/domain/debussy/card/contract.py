"""contract: the grid of a card's contract (card 308, ADR 0072), pure. The type of artifact its board says carries the contract
(`contract` set) gives the criteria its last deposit kept; the grid is a row per criterion, its promised cells only, and the count.
The plan's tickets are crossed with those criteria at the deposit (`crossed`, card 311). Nothing here names a type of card or of
artifact: the board declares which one carries the contract, and which the plan."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any, Literal

from debussy.artifact import FORMS, Artifact
from debussy.card import measure as ms
from debussy.card.views import (
    ArtifactGroup,
    ContractCell,
    ContractFinding,
    ContractOutside,
    ContractPromise,
    ContractRow,
    ContractShot,
    ContractView,
)
from debussy.cycle import ArtifactTypeView
from debussy.kernel.errors import invalid


def promised(held: Mapping[int, Artifact], types: Sequence[ArtifactTypeView]) -> tuple[ArtifactTypeView, tuple[Any, ...]] | None:
    """The type that declares a contract among `types` with the criteria its last deposit (by place) kept; None when no type declares one,
    when it has no deposit, or when its last deposit holds no criterion (it came before the key, or under a type without it)."""
    carrier = next((t for t in types if t.contract), None)
    if carrier is None:
        return None
    mine = [a for a in held.values() if a.deposit.type == carrier.id]
    if not mine or not (criteria := max(mine, key=lambda a: a.place).deposit.criteria):
        return None
    return carrier, criteria


def planned(held: Mapping[int, Artifact], types: Sequence[ArtifactTypeView]) -> tuple[Any, ...]:
    """The tickets of the last deposit (by place) of the type that declares the plan among `types`; empty when there is none."""
    carrier = next((t for t in types if t.plan), None)
    mine = [a for a in held.values() if carrier and a.deposit.type == carrier.id]
    return max(mine, key=lambda a: a.place).deposit.tickets if mine else ()


def _edge(text: str) -> tuple[str, ms.Pair]:
    sign, a, b = text[0], *text[1:].split("→")
    return sign, (a, b)


def _name(text: str) -> tuple[str, ms.Pair]:
    brick, _, name = text[1:].partition(":")
    return text[0], (brick, name)


def _moved(moved: ms.Moved, sign: str, pair: ms.Pair) -> bool:
    return pair in (moved.added if sign == "+" else moved.removed)


def _promised_elements(tickets: Sequence[Any]) -> list[str]:
    """What the tickets promise, once each, in the plan's order: bricks, then edges, then interfaces."""
    return list(
        dict.fromkeys(
            [*(b for t in tickets for b in t.bricks), *(e for t in tickets for e in t.edges), *(i for t in tickets for i in t.interfaces)]
        )
    )


def _read(element: str, s: ms.Structure) -> bool | str:
    """Whether the measure `s` found a promised `element` (True, False), or why it cannot say (the family's or the brick's reason)."""
    found: bool | None
    if element[0] in "+-" and "→" in element:
        sign, (a, b) = _edge(element)
        bricks: tuple[str, ...] = (a, b)
        key = "edges"
        found = None if s.edges is None else _moved(s.edges, sign, (a, b))
    elif element[0] in "+-":
        sign, (brick, name) = _name(element)
        bricks = (brick,)
        key = "names"
        found = None if s.names is None else _moved(s.names, sign, (brick, name))
    else:
        bricks = (element,)
        key = "bricks"
        found = None if s.bricks is None else bool(s.bricks.get(element))
    if why := next((s.unmeasured[x] for x in bricks if x in s.unmeasured), None):
        return why
    return s.unmeasured.get(key, "tool") if found is None else found


def _structure_cell(promised: Sequence[str], measure: ms.Measure | None, validating: bool) -> ContractCell:
    """The Structure cell of a criterion whose tickets promise `promised`, against the last `measure`'s structure: `promised` before any
    measure, or before validation while something is missing; `unproven` at validation; `unmeasured` when the measure could not say
    (and nothing certain is missing); `verified` when all is found."""
    if measure is None or not promised:
        return ContractCell(proof="structure")
    if (s := measure.structure) is None:  # a line written before the structure, or from a report without it, or with no base
        return ContractCell(proof="structure", state="unmeasured")
    found: list[str] = []
    missing: list[str] = []
    why = ""
    for element in promised:
        got = _read(element, s)
        if isinstance(got, str):
            why = why or got
        else:
            (found if got else missing).append(element)
    state = ("unproven" if validating else "promised") if missing else "unmeasured" if why else "verified"
    return ContractCell.model_validate({"proof": "structure", "state": state, "found": found, "missing": missing, "why": why})


def _open(validating: bool) -> Literal["promised", "unproven"]:
    """What a promised box nothing has judged reads: `promised`, or `unproven` once the card is at its validation (the relevé)."""
    return "unproven" if validating else "promised"


# The state of a row is its worst box, then contested (a finding) first of all (card 309, D7): a hole never hides behind a green box.
WORST = ("contested", "unproven", "unmeasured", "promised", "to_see", "verified")


def _row_state(
    cells: Sequence[ContractCell], contested: bool
) -> Literal["verified", "to_see", "promised", "unmeasured", "unproven", "contested"]:
    """The state of a row: `contested` when a finding names it, else its worst box in the order of `WORST`."""
    states = {c.state for c in cells}
    return "contested" if contested else next((s for s in WORST if s in states), "promised")


def _tally(rows: Sequence[ContractRow], off: Sequence[ContractFinding]) -> dict[str, int]:
    """The rows by state, the best first, then the findings off contract; a zero is left out."""
    counted = {s: sum(r.state == s for r in rows) for s in ("verified", "to_see", "contested", "unproven", "unmeasured", "promised")}
    return {k: n for k, n in {**counted, "off": len(off)}.items() if n}


def _test_cell(card: int, criterion: str, measure: ms.Measure | None, promised: bool, validating: bool = False) -> ContractCell | None:
    """The Test cell of `criterion` from the last `measure`'s proof names (`proof:<card>:<Cn>:<suite>:<test>`, ADR 0072; those of another
    card never count): `verified` with the tests that ran, else `unmeasured` (`fast` on the fast track) when they exist only in the sources,
    else `promised`, or `unproven` once the card is at its validation (None when the criterion promised no test and none declares it). A claim
    anywhere else is no proof."""
    ran: list[str] = []
    sources: list[str] = []
    for name, value in (measure.report if measure else {}).items():
        head, _, rest = name.partition(f"{ms.PROOF}{card}:")
        if head or not rest.startswith(f"{criterion}:"):
            continue
        (ran if value else sources).append(rest.partition(":")[2])
    if ran:
        return ContractCell(proof="test", state="verified", tests=ran)
    if sources and measure:
        return ContractCell(proof="test", state="unmeasured", why="fast" if measure.suite == "fast" else "")
    return ContractCell(proof="test", state=_open(validating)) if promised else None


def _cites(expect: str, card: int, criterion: str) -> bool:
    """Whether a capture's `expect` names `criterion` of this card: `Cn` as a whole word, or `<card>:Cn`; `<other card>:Cn` never."""
    return any(c == criterion and n in ("", str(card)) for n, c in re.findall(r"(?<![\w:])(?:(\d+):)?(C\d+)\b", expect))


def _capture_cell(
    card: int, criterion: str, groups: Sequence[ArtifactGroup], promised: bool, validating: bool = False
) -> ContractCell | None:
    """The Capture cell of `criterion`: `to_see` with the proofs of the last version of each captures type whose `after` capture exists
    and whose `expect` cites it (the rule of the Captures tab, `artifact.proofs`), else `promised` (None when nothing was promised and
    none cites it). Never `verified`: only the Director's eye proves a capture."""
    shots = [
        ContractShot(type=t.type, version=t.versions[-1].n, key=p.key, config=p.config, label=p.label)
        for g in groups
        for t in g.types
        if FORMS[t.form].shots and t.versions
        for p in t.versions[-1].proofs
        if p.after and _cites(p.expect or p.after.expect, card, criterion)
    ]
    if shots:
        return ContractCell(proof="capture", state="to_see", shots=shots)
    return ContractCell(proof="capture", state=_open(validating)) if promised else None


def _findings(held: Mapping[int, Artifact], types: Sequence[ArtifactTypeView], groups: Sequence[ArtifactGroup]) -> list[ContractFinding]:
    """The findings of the last deposit of the type that marks the review among `types`, all its files read (a deposit is the artifacts
    that share the token of the last by place; one from before the tokens is itself alone), each with where it opens (its version is
    read from `groups`); none when there is no such type, no deposit or no finding. Only a `[Rn]` marker is a finding: what an agent
    claims in the text of a review or anywhere else is read by no one."""
    carrier = next((t for t in types if t.findings), None)
    mine = [a for a in held.values() if carrier and a.deposit.type == carrier.id]
    if not mine:
        return []
    last = max(mine, key=lambda a: a.place)
    deposit = [a for a in mine if a.deposit.set == last.deposit.set] if last.deposit.set else [last]
    return [
        ContractFinding(
            id=f.id,
            line=f.line,
            text=f.text,
            criteria=list(f.criteria),
            type=a.deposit.type,
            version=next(
                (
                    v.n
                    for g in groups
                    for t in g.types
                    if t.type == a.deposit.type
                    for v in t.versions
                    if any(d.id == a.place for d in v.deposits)
                ),
                0,
            ),
            artifact=a.place,
        )
        for a in sorted(deposit, key=lambda a: a.place)
        for f in a.deposit.findings
    ]


def _outside(tickets: Sequence[Any], s: ms.Structure) -> list[ContractOutside]:
    """The structure `s` moved that no ticket promises, by brick (its files counted, never named; the interface names moved under it) and
    by edge. A family the measure did not give adds nothing. A brick counts as promised when any ticket names it, in `bricks`, an edge or an interface."""
    promised = _promised_elements(tickets)
    edges = {_edge(e) for e in promised if e[0] in "+-" and "→" in e}
    names = {_name(i) for i in promised if i[0] in "+-" and "→" not in i}
    named = {b for b in promised if b[0] not in "+-"} | {x for _, (a, b) in edges for x in (a, b)} | {b for _, (b, _n) in names}
    by_brick: dict[str, ContractOutside] = {}
    for brick, files in sorted((s.bricks or {}).items()):
        if brick not in named and brick not in s.unmeasured:
            by_brick[brick] = ContractOutside(kind="brick", name=brick, files=len(files))
    for sign, moved in (("+", s.names.added if s.names else ()), ("-", s.names.removed if s.names else ())):
        for brick, name in moved:
            if (sign, (brick, name)) not in names and brick not in s.unmeasured:
                out = by_brick.setdefault(brick, ContractOutside(kind="brick", name=brick))
                out.names.append(f"{sign}{brick}:{name}")
    found = [
        ContractOutside(kind="edge", name=f"{sign}{a}→{b}")
        for sign, moved in (("-", s.edges.removed if s.edges else ()), ("+", s.edges.added if s.edges else ()))
        for a, b in moved
        if (sign, (a, b)) not in edges and a not in s.unmeasured and b not in s.unmeasured
    ]
    return [*sorted(by_brick.values(), key=lambda o: o.name), *found]


def grid(
    card: int,
    held: Mapping[int, Artifact],
    types: Sequence[ArtifactTypeView],
    groups: Sequence[ArtifactGroup] = (),
    measure: ms.Measure | None = None,
    validating: bool = False,
) -> ContractView | None:
    """The grid of a card's contract: from the last deposit of the type that declares one among `types`, a row per criterion, its promised
    cells only, and the tickets of the plan that carry it. The Test and Structure cells are judged against the card's last `measure` (None: none
    taken yet), the Capture cell against the captures of `groups` (the card's artifacts by type), `validating` saying the card is at its validation (where a promise not found is `unproven`). None when `promised` finds none."""
    if (found := promised(held, types)) is None:
        return None
    carrier, criteria = found
    tickets = planned(held, types)
    said = _findings(held, types, groups)
    known = {c.id for c in criteria}
    rows = []
    promised_proofs = 0
    for c in criteria:
        carrying = [t for t in tickets if c.id in t.criteria]
        elements = _promised_elements(carrying)
        proofs = [*c.proofs, "structure"] if elements and "structure" not in c.proofs else c.proofs  # the plan may add a proof
        promised_proofs += len(proofs)
        test = _test_cell(card, c.id, measure, "test" in proofs, validating)  # a test may prove what only a capture was promised
        shot = _capture_cell(card, c.id, groups, "capture" in proofs, validating)  # and a capture what only a test was
        cells = [
            x
            for p in (p for p in ("test", "capture", "structure") if p in proofs or (p == "test" and test) or (p == "capture" and shot))
            if (x := test if p == "test" else shot if p == "capture" else _structure_cell(elements, measure, validating))
        ]
        mine = [f for f in said if c.id in f.criteria]
        rows.append(
            ContractRow(
                id=c.id,
                text=c.text,
                cells=cells,
                tickets=[t.id for t in carrying],
                state=_row_state(cells, bool(mine)),
                findings=mine,
            )
        )
    promise = (
        ContractPromise(
            bricks=len({b for t in tickets for b in t.bricks}),
            edges=len({e for t in tickets for e in t.edges}),
            interfaces=len({i for t in tickets for i in t.interfaces}),
        )
        if tickets
        else None
    )
    states = [cell.state for r in rows for cell in r.cells if cell.proof == "structure"]
    off = [f for f in said if not known.intersection(f.criteria)]
    return ContractView(
        type=carrier.id,
        criteria=len(rows),
        promised=promised_proofs,  # what the framing and the plan promise, not the boxes a test or a capture drew itself
        rows=rows,
        tickets=len(tickets),
        promise=promise,
        commit=measure.commit[:7] if measure else "",
        tally=_tally(rows, off),
        judged=validating,
        off=off,
        outside=_outside(tickets, measure.structure) if measure is not None and measure.structure is not None else [],
        structure={x: states.count(x) for x in ("verified", "promised", "unproven", "unmeasured") if x in states}
        if any(x != "promised" for x in states)  # nothing measured, nothing judged: no count
        else {},
    )


def crossed(criteria: Sequence[Any], tickets: Sequence[Any]) -> None:
    """The plan's `tickets` (`Ticket`s) against the `criteria` (`Criterion`s) the framing promises, refused `CONTRACT` in the first of four cases: no ticket at all, a
    ticket that cites a criterion the framing does not promise, a criterion no ticket carries, a criterion promised `structure` whose
    tickets promise no brick, edge nor interface. The plan lists no proof: it can add `structure` to a criterion, never drop it (a criterion promised `structure` whose tickets promise nothing is refused). The form of the promise
    is checked, never the state of a proof."""
    ids = ", ".join(c.id for c in criteria)
    if not tickets:
        raise invalid(
            "CONTRACT", f"le plan n'a pas de bloc ```toml contract : chaque critère du cadrage ({ids}) doit y être porté par un ticket"
        )
    known = {c.id for c in criteria}
    for t in tickets:
        if unknown := next((x for x in t.criteria if x not in known), None):
            raise invalid("CONTRACT", f"{t.id} cite {unknown}, que le cadrage ne promet pas (critères : {ids})")
    for c in criteria:
        carrying = [t for t in tickets if c.id in t.criteria]
        if not carrying:
            raise invalid("CONTRACT", f"{c.id} n'est porté par aucun ticket")
        if "structure" in c.proofs and not any(t.bricks or t.edges or t.interfaces for t in carrying):
            raise invalid(
                "CONTRACT",
                f"{c.id} promet `structure` au cadrage, mais ses tickets ({', '.join(t.id for t in carrying)}) ne promettent ni brique, ni arête, ni interface",
            )
