"""cut: how the plan is sliced for a reading. Pure.

A cut says the columns (what the grid is divided by), the rows (what each column is divided by), the scope, and the boards it is limited to (none:
all of them; card 491). The list of cuts the plan
admits is closed, slice by slice: any other combination is INVALID, so that a page nobody has seen cannot be asked for."""

from __future__ import annotations

from pydantic import ConfigDict

from debussy.kernel.errors import invalid
from debussy.kernel.views import View

# T1: horizon by none; T2: horizon by feature, horizon by board, and the view of one feature (`feature:<id>`); T3: the same by release; later slices add theirs here, each by decision (ADR 0110, D8)
ALLOWED = {(c, r, "all") for c in ("horizon", "release") for r in ("none", "feature", "board")}


class Cut(View):
    model_config = ConfigDict(frozen=True)

    columns: str = "horizon"
    rows: str = "none"
    scope: str = "all"
    boards: tuple[str, ...] = ()  # the boards the reading is limited to, empty: every board; the rule is `Plan.read`'s alone


def checked(cut: Cut) -> Cut:
    """The cut itself when the plan admits it, else INVALID."""
    if (cut.columns, cut.rows, cut.scope) not in ALLOWED and not (
        (cut.columns, cut.rows) == ("horizon", "none") and cut.scope.removeprefix("feature:").isdigit() and cut.scope.startswith("feature:")
    ):
        raise invalid("CUT", f"coupe non admise : {cut.columns} par {cut.rows} ({cut.scope})")
    if cut.boards and cut.scope != "all":
        raise invalid("CUT", f"coupe non admise : la vue d'une feature ({cut.scope}) ne se limite pas à des boards")
    return cut
