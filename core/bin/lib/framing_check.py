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
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))   # the guildery package (src/)
from guildery.domain.framing import (   # noqa: E402,F401  (the rules moved to guildery.domain.framing; re-exported for importers by this name)
    EVIDENCE_LEN, EVIDENCE_MAX, EVIDENCE_MIN, ITEM_ID, LIMITS, OPTIONS_MAX, OPTIONS_MIN, Q_LIMITS, QUESTIONS_MAX,
    _ids, faults, question_faults, text_fault)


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
