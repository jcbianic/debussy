"""contract: the grid of a card's contract (card 308, ADR 0072), pure. The type of artifact its board says carries the contract
(`contract` set) gives the criteria its last deposit kept; the grid is a row per criterion, its promised cells only, and the count.
Nothing here names a type of card or of artifact: the board declares which one carries it."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from debussy.artifact import Artifact
from debussy.card.views import ContractCell, ContractRow, ContractView
from debussy.cycle import ArtifactTypeView


def grid(held: Mapping[int, Artifact], types: Sequence[ArtifactTypeView]) -> ContractView | None:
    """The grid of a card's contract: from the last deposit (by place) of the type that declares one among `types`. None when no type
    declares one, when it has no deposit, or when its last deposit holds no criterion (it came before the key, or under a type without it)."""
    carrier = next((t for t in types if t.contract), None)
    if carrier is None:
        return None
    mine = [a for a in held.values() if a.deposit.type == carrier.id]
    if not mine or not (criteria := max(mine, key=lambda a: a.place).deposit.criteria):
        return None
    rows = [ContractRow(id=c.id, text=c.text, cells=[ContractCell.model_validate({"proof": p}) for p in c.proofs]) for c in criteria]
    return ContractView(type=carrier.id, criteria=len(rows), promised=sum(len(r.cells) for r in rows), rows=rows)
