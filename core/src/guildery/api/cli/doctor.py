"""bin/doctor's entry point: the tools the engine needs on this machine, one `ok` / `missing` line each (the work is
`guildery.service.doctor.Doctor`). Exit 0 nothing missing; 1 something is (after a last line, `<n> missing`)."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional, Sequence

from guildery.service.doctor import Doctor


def main(argv: Sequence[str], *, home: Path | str, doctor: Optional[Doctor] = None) -> int:
    doctor = doctor or Doctor(home, os.environ)
    findings = doctor.check()
    for f in findings:
        print(f.line)
    missing = sum(1 for f in findings if not f.ok)
    if missing:
        print(f"{missing} missing")
        return 1
    return 0
