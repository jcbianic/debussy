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
Exit: 0 all within; 1 a faulty field, one line each on stdout,
`<id> <field>: <what>`; 2 the file unreadable or not a proposals file.
Read-only.
"""
import json
import sys

LIMITS = {"problem": 300, "change": 400, "expected_effect": 200, "risk": 250}
EVIDENCE_MIN, EVIDENCE_MAX, EVIDENCE_LEN = 2, 4, 220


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
    return [f for f in out if f]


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
