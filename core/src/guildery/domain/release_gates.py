"""release_gates: the rule of a release's grill and shape gates, whether a release may be built (Director 2026-10-02, shape
2026-10-06). Pure: the grill and its answers, the shaper's verdicts, the milestone's open issues, the Director's waiver and the
instant he validated the scope are all inputs; reading them (GitHub, the box, the files) is the caller's.

Public interface: grill_gate, shape_gate, shape_applies, grid_verdicts, cites.
The constants (UNSETTLED, SHAPE_GATE_SINCE, GRID_LINE) are exported for the callers that still name them.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Callable

UNSETTLED = ("later", "dig")   # an answer that leaves a question open
# Releases whose scope the Director first validated after this instant need a shaper's verdict on each open issue
# before anything is built; those validated before, already in flight, are not concerned.
SHAPE_GATE_SINCE = datetime(2026, 10, 6, 22, 50, tzinfo=timezone.utc)
# A shaper's verdict on one issue, alone on its line: `GRID #<N>: PASS` or `GRID #<N>: BLOCKED (<reason>)`, a list dash,
# quote, bold or backticks around it tolerated.
GRID_LINE = re.compile(r"^[\s*`>-]*GRID #(\d+):\s*(PASS|BLOCKED)\b", re.M)


def shape_applies(validated: datetime | None) -> bool:
    """Whether the shape gate concerns a release: its scope was first validated (`validated`, timezone-aware) after SHAPE_GATE_SINCE."""
    return bool(validated and validated > SHAPE_GATE_SINCE)


def grid_verdicts(text: str, into: dict[int, str] | None = None) -> dict[int, str]:
    """{issue: "PASS" | "BLOCKED"}: the `GRID #N: …` lines of one shape's text, a later line winning; `into` carries the earlier shapes' verdicts."""
    out = {} if into is None else into
    for m in GRID_LINE.finditer(text):
        out[int(m[1])] = m[2]
    return out


def cites(q: dict, n: int) -> bool:
    """Whether a grill question is about issue n: in its refs, or #n in its text."""
    refs = {int(r) for r in q.get("refs") or [] if str(r).isdigit()}
    text = f"{q.get('question') or ''} {q.get('context') or ''}"
    return n in refs or re.search(rf"#{n}(?!\d)", text) is not None


def grill_gate(doc: Any, ans: dict, waived: str, shape: Callable[[], dict]) -> dict:
    """Whether a release may be built: the Director waived its grill, or a grill exists, each high-stakes question has a settling
    answer Product has handled, and the shapes pass (`shape`: the shape gate's result, asked only here)."""
    if waived:
        return {"open": True, "reason": "", "waived": waived, "unanswered": [], "pending": []}
    if not doc:
        return {"open": False, "reason": "pas encore de grill", "unanswered": [], "pending": []}
    unanswered, pending = [], []
    for q in doc["questions"]:
        if not isinstance(q, dict) or q.get("stakes") != "high" or not q.get("id"):
            continue
        a = ans.get(q["id"])
        if not a or a["answer"] in UNSETTLED:
            unanswered.append(q["id"])
        elif not a["handled"]:
            pending.append(q["id"])
    parts = ([f"sans réponse tranchée : {', '.join(unanswered)}"] if unanswered else []) \
        + ([f"réponse pas encore appliquée par Product : {', '.join(pending)}"] if pending else [])
    shaped = shape()
    reason = " ; ".join((["questions à enjeu fort " + " ; ".join(parts)] if parts else []) + ([shaped["reason"]] if shaped["reason"] else []))
    return {"open": not reason, "reason": reason, "unanswered": unanswered, "pending": pending,
            "unshaped": shaped["unshaped"], "blocked": shaped["blocked"]}


def shape_gate(validated: datetime | None, issues: list[int] | None, verdicts: dict, doc: Any, ans: dict) -> dict:
    """Whether each open issue of the milestone has been shaped: a `GRID #N: PASS`, or a `GRID #N: BLOCKED` that a grill question
    citing #N settled (an answer that settles it, handled by Product). Only when `shape_applies(validated)`; open otherwise.
    `issues` None: GitHub could not say."""
    out = {"applies": shape_applies(validated), "validated": validated.isoformat() if validated else "",
           "open": True, "reason": "", "unshaped": [], "blocked": []}
    if not out["applies"]:
        return out
    if issues is None:
        return out | {"open": False, "reason": "issues ouvertes du milestone illisibles (GitHub)"}
    unshaped = [n for n in issues if n not in verdicts]
    blocked = [n for n in issues if verdicts.get(n) == "BLOCKED"]
    if blocked:
        qs = [q for q in (doc or {}).get("questions", []) if isinstance(q, dict) and q.get("id")]

        def settled(n):
            return any(cites(q, n) and (a := ans.get(q["id"])) and a["answer"] not in UNSETTLED and a["handled"] for q in qs)
        blocked = [n for n in blocked if not settled(n)]
    parts = ([f"sans shape : {', '.join(f'#{n}' for n in unshaped)}"] if unshaped else []) \
        + ([f"bloquées hors grill : {', '.join(f'#{n}' for n in blocked)}"] if blocked else [])
    return out | {"open": not parts, "reason": " ; ".join(parts), "unshaped": unshaped, "blocked": blocked}
