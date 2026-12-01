"""definition: the plan's horizons, in the order the plan lists them. Pure.

Until the plan's file is read (`plans/plan.toml`), the horizons are the three the plan starts with; the console names them from its
catalogue, the core gives only their keys."""

from __future__ import annotations

HORIZONS = ("now", "next", "later")
