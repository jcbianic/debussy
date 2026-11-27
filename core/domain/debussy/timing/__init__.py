"""timing: the relevé, the time the instance spends, counted and read by an agent that optimises (card 162, ADR 0100).

Neither a brick nor a module of the domain: the standard library alone, imported by the edges alone (`gateway/app.py`,
`cli/app.py`, `cli/timing.py`: a contract of `lint-imports`, and `test_timing_imports_the_standard_library_alone`). Removing it is
removing this folder and the few lines that wire it. What a scope took (`LedgerTime`) is counted by the kernel; it is handed here as
numbers, never as a type.

    recorder = wire(directory, version="0.4.0@abc1234")     # nothing opened until the first write
    recorder.record("route", "GET /cards/{card_id}", took.elapsed, took, slow="/cards/12")
    recorder.flush()                                         # a line per (minute, kind, name, version), appended
    report = top(directory, start=…, end=…)                  # the JSON document of `debussy timing top --json`
    print(render(report))                                    # the same, as a table

The files (`<runtime>/timings/YYYY-MM-DD.jsonl`, `where.json`) are internal: nobody reads them but this package.

`record.py`: the relevé's writing side.
`report.py`: the relevé's reading side.
`store.py`: the relevé's files.
"""

from __future__ import annotations

from debussy.timing.record import Recorder, Took, wire
from debussy.timing.report import compare, render, top

__all__ = ["Recorder", "Took", "compare", "render", "top", "wire"]
