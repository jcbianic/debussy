"""contract: the grid of a card's contract (card 308, ADR 0072), pure. The type of artifact its board says carries the contract
(`contract` set) gives the criteria its last deposit kept; the grid is a row per criterion, its promised cells only, and the count.
The plan's tickets are crossed with those criteria at the deposit (`crossed`, card 311). Nothing here names a type of card or of
artifact: the board declares which one carries the contract, and which the plan."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from debussy.artifact import Artifact
from debussy.card.views import ContractCell, ContractPromise, ContractRow, ContractView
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


def grid(held: Mapping[int, Artifact], types: Sequence[ArtifactTypeView]) -> ContractView | None:
    """The grid of a card's contract: from the last deposit of the type that declares one among `types`, a row per criterion, its promised
    cells only, and the tickets of the plan that carry it. None when `promised` finds none."""
    if (found := promised(held, types)) is None:
        return None
    carrier, criteria = found
    tickets = planned(held, types)
    rows = [
        ContractRow(
            id=c.id,
            text=c.text,
            cells=[ContractCell.model_validate({"proof": p}) for p in c.proofs],
            tickets=[t.id for t in tickets if c.id in t.criteria],
        )
        for c in criteria
    ]
    promise = (
        ContractPromise(
            bricks=len({b for t in tickets for b in t.bricks}),
            edges=len({e for t in tickets for e in t.edges}),
            interfaces=len({i for t in tickets for i in t.interfaces}),
        )
        if tickets
        else None
    )
    return ContractView(
        type=carrier.id, criteria=len(rows), promised=sum(len(r.cells) for r in rows), rows=rows, tickets=len(tickets), promise=promise
    )


def crossed(criteria: Sequence[Any], tickets: Sequence[Any]) -> None:
    """The plan's `tickets` (`Ticket`s) against the `criteria` (`Criterion`s) the framing promises, refused `CONTRACT` in the first of four cases: no ticket at all, a
    ticket that cites a criterion the framing does not promise, a criterion no ticket carries, a criterion promised `structure` whose
    tickets promise no brick, edge nor interface. The plan lists no proof: it can only drop `structure`, or add it. The form of the promise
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
