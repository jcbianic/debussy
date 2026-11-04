"""framing_check — a card reads in under a minute (proposal 2026-10-31-d8).

A card's text had grown to 4.7 k characters (median, weeks 43-44): the change a
numbered spec, seven evidence lines. Debussy's template (docs/cadrage.md) holds
one line per field and 2 to 3 facts; this checks a proposals file against it.

    python3 bin/lib/framing_check.py <file>

<file>: a proposals JSON (memory/log/proposals/*.json, any source), every
proposal of its `proposals` list checked. Limits, in characters:
  problem ≤ 300, evidence 2 to 4 lines of ≤ 220 each, change ≤ 400,
  expected_effect ≤ 200, risk ≤ 250.
A field missing or not text counts as faulty. An empty `proposals` list passes.
`questions` (optional, proposal 2026-11-03-d11): the questions AIOps asks the
Director on the card, each answered in one click from the console. 1 to 3, each
{id, text, context?, options, recommendation}: id `[a-z0-9][a-z0-9_-]{0,31}`,
unique in the card; text ≤ 300, context ≤ 300; 2 to 4 options {id, label,
hint?}, option ids unique, label ≤ 120, hint ≤ 200; recommendation
{option, why}, option one of the ids, why ≤ 220.
Exit: 0 all within; 1 a faulty field, one line each on stdout,
`<id> <field>: <what>`; 2 the file unreadable or not a proposals file.
Read-only.
"""
import json
import re
import sys

LIMITS = {"problem": 300, "change": 400, "expected_effect": 200, "risk": 250}
EVIDENCE_MIN, EVIDENCE_MAX, EVIDENCE_LEN = 2, 4, 220
QUESTIONS_MAX, OPTIONS_MIN, OPTIONS_MAX = 3, 2, 4
Q_LIMITS = {"text": 300, "context": 300, "label": 120, "hint": 200, "why": 220}
ITEM_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")


def text_fault(field: str, v, limit: int) -> str | None:
    if not isinstance(v, str) or not v.strip():
        return f"{field}: missing"
    if len(v) > limit:
        return f"{field}: {len(v)} > {limit}"
    return None


def faults(proposal: dict) -> list[str]:
    """The faulty fields of one proposal, `<field>: <what>`, in card order."""
    out = []
    for field in ("problem", "evidence", "change", "expected_effect", "risk"):
        v = proposal.get(field)
        if field != "evidence":
            out.append(text_fault(field, v, LIMITS[field]))
        elif not isinstance(v, list):
            out.append("evidence: missing")
        else:
            if not EVIDENCE_MIN <= len(v) <= EVIDENCE_MAX:
                out.append(f"evidence: {len(v)} lines, {EVIDENCE_MIN} to {EVIDENCE_MAX}")
            out += [text_fault(f"evidence[{i}]", line, EVIDENCE_LEN) for i, line in enumerate(v, 1)]
    if "questions" in proposal:
        out += question_faults(proposal["questions"])
    return [f for f in out if f]


def _ids(items: list, field: str) -> list[str]:
    """The faults of the `id`s of `items` (dicts): missing, malformed, repeated."""
    out, seen = [], set()
    for i, x in enumerate(items, 1):
        v = x.get("id")
        if not isinstance(v, str) or not ITEM_ID.fullmatch(v):
            out.append(f"{field}[{i}].id: missing or not [a-z0-9][a-z0-9_-]{{0,31}}")
        elif v in seen:
            out.append(f"{field}[{i}].id: {v} twice")
        seen.add(v)
    return out


def question_faults(qs) -> list[str]:
    """The faults of a card's `questions` (see the module's doc); [] when well formed. The gateway serves only a well-formed list."""
    if not isinstance(qs, list) or not 1 <= len(qs) <= QUESTIONS_MAX or not all(isinstance(q, dict) for q in qs):
        return [f"questions: a list of 1 to {QUESTIONS_MAX} objects"]
    out = _ids(qs, "questions")
    for i, q in enumerate(qs, 1):
        f = f"questions[{i}]"
        out.append(text_fault(f"{f}.text", q.get("text"), Q_LIMITS["text"]))
        if q.get("context") is not None:
            out.append(text_fault(f"{f}.context", q["context"], Q_LIMITS["context"]))
        opts = q.get("options")
        if not isinstance(opts, list) or not OPTIONS_MIN <= len(opts) <= OPTIONS_MAX or not all(isinstance(o, dict) for o in opts):
            out.append(f"{f}.options: a list of {OPTIONS_MIN} to {OPTIONS_MAX} objects")
            opts = []
        out += _ids(opts, f"{f}.options")
        for j, o in enumerate(opts, 1):
            out.append(text_fault(f"{f}.options[{j}].label", o.get("label"), Q_LIMITS["label"]))
            if o.get("hint") is not None:
                out.append(text_fault(f"{f}.options[{j}].hint", o["hint"], Q_LIMITS["hint"]))
        rec = q.get("recommendation")
        if not isinstance(rec, dict):
            out.append(f"{f}.recommendation: missing")
            continue
        if rec.get("option") not in {o.get("id") for o in opts}:
            out.append(f"{f}.recommendation.option: not one of the options")
        out.append(text_fault(f"{f}.recommendation.why", rec.get("why"), Q_LIMITS["why"]))
    return [x for x in out if x]


def check(path: str) -> tuple[int, list[str]]:
    """(exit code, lines to print) for a proposals file."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        return 2, [f"{path}: unreadable ({e})"]
    props = data.get("proposals") if isinstance(data, dict) else None
    if not isinstance(props, list):
        return 2, [f"{path}: no `proposals` list"]
    lines = []
    for n, p in enumerate(props, 1):
        if not isinstance(p, dict):
            lines.append(f"#{n}: not an object")
            continue
        pid = p.get("id") or f"#{n}"
        lines += [f"{pid} {fault}" for fault in faults(p)]
    return (1 if lines else 0), lines


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: framing_check.py <file>", file=sys.stderr)
        return 2
    code, lines = check(argv[0])
    for line in lines:
        print(line, file=sys.stderr if code == 2 else sys.stdout)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
