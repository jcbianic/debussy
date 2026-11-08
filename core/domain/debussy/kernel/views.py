"""views: what every brick's views share. A view is what a brick answers: every field is always in its JSON, defaults included, and
its OpenAPI schema says so, so the console's generated types (ADR 0016) never make a field optional that is always there. A view is
read from any object whose attributes have its fields' names (`RunView.model_validate(run)`), so a brick writes no mapper for it."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class View(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True, from_attributes=True)
