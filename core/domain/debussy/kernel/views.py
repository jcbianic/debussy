"""views: what every brick's views share. A view is what a brick answers: every field is always in its JSON, defaults included, and
its OpenAPI schema says so, so the console's generated types (ADR 0016) never make a field optional that is always there. A view is
read from any object whose attributes have its fields' names (`RunView.model_validate(run)`), so a brick writes no mapper for it."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from debussy.kernel.usual import USUAL_MIN


class View(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True, from_attributes=True)


class Former(View):
    """Where a file still says a form that is read for one more version, and what it says now (ADR 0073): `place` is where it is
    (`types[0].orchestrator`), `now` the key or the word that replaces it (`handler`); empty, the form is only to remove. One mechanism for
    every renamed key of a board's file and of the instance's: a definition carries a list of them, the one channel that says them."""

    model_config = ConfigDict(frozen=True)

    place: str
    now: str = ""

    def __init__(self, place: str, now: str = "") -> None:
        super().__init__(**{"place": place, "now": now})

    @property
    def text(self) -> str:
        """In a line, for a person: what to write in place of it, or that it is to be removed."""
        return f"{self.place} is now `{self.now}`" if self.now else f"remove {self.place}"


class UsualRangeView(View):
    """The usual range of a figure frozen in a measure (ADR 0078, card 261): `low` and `high`, None while the history held fewer than eight
    values, and `n` the values it was learned from. A range says what is usual and judges nothing."""

    low: float | None = None
    high: float | None = None
    n: int = 0
    need: int = USUAL_MIN  # the values a figure needs for a range: the readers do not copy the rule
