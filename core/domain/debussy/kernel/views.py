"""views: what every brick's views share. A view is what a brick answers: every field is always in its JSON, defaults included, and
its OpenAPI schema says so, so the console's generated types (ADR 0016) never make a field optional that is always there. A view is
read from any object whose attributes have its fields' names (`RunView.model_validate(run)`), so a brick writes no mapper for it.

A view builds its validator and serializer on its first use (`defer_build`), not at import: a command of the CLI imports every view
of the domain and uses a handful. Other models (the requests) build at import: deferred, FastAPI would build their nested schemas again
for each route, and the gateway would start slower and larger."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from debussy.kernel.usual import USUAL_MIN


class View(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True, from_attributes=True, defer_build=True)


class UsualRangeView(View):
    """The usual range of a figure frozen in a measure (ADR 0078, card 261): `low` and `high`, None while the history held fewer than eight
    values, and `n` the values it was learned from. A range says what is usual and judges nothing."""

    low: float | None = None
    high: float | None = None
    n: int = 0
    need: int = USUAL_MIN  # the values a figure needs for a range: the readers do not copy the rule
