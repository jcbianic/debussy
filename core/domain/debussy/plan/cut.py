"""cut: how the plan is sliced for a reading. Pure.

A cut says the columns (what the grid is divided by), the rows (what each column is divided by) and the scope. The list of cuts the plan
admits is closed, slice by slice: any other combination is INVALID, so that a page nobody has seen cannot be asked for."""

from __future__ import annotations

from pydantic import ConfigDict

from debussy.kernel.errors import invalid
from debussy.kernel.views import View

ALLOWED = {("horizon", "none", "all")}  # T1; later slices add theirs here, each by decision (ADR 0110, D8)


class Cut(View):
    model_config = ConfigDict(frozen=True)

    columns: str = "horizon"
    rows: str = "none"
    scope: str = "all"


def checked(cut: Cut) -> Cut:
    """The cut itself when the plan admits it, else INVALID."""
    if (cut.columns, cut.rows, cut.scope) not in ALLOWED:
        raise invalid("CUT", f"coupe non admise : {cut.columns} par {cut.rows} ({cut.scope})")
    return cut
