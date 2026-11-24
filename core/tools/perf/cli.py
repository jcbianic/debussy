"""cli: times the CLI commands of a data file on a copy of the ledger, one process each, and prints time, exit code and output size.

    DEBUSSY_RUNTIME=<runtime of a copy> python cli.py [--commands cli.txt] [--threshold 0.2]

One command per line (without `debussy`). The commands run WITHOUT `DEBUSSY_SESSION_ID` and `DEBUSSY_RUN_ID` and only on a copy.
A CLI call cannot go under its floor, Python and `debussy_cli` starting (about 0.31 to 0.34 s, `-h` included): `--floor` is measured
first on `-h` and the threshold applies beyond it. Run by hand, outside CI."""

from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

from gateway import lines

MAIN = "from debussy_cli.app import main; main()"


def run(args: list[str], env: dict[str, str]) -> tuple[float, int, int]:
    """(seconds, exit code, output bytes) of one CLI call."""
    t = time.perf_counter()
    done = subprocess.run([sys.executable, "-c", MAIN, *args], env=env, capture_output=True, check=False)
    return time.perf_counter() - t, done.returncode, len(done.stdout) + len(done.stderr)


def main() -> None:
    here = Path(__file__).parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--commands", default=str(here / "cli.txt"))
    ap.add_argument("--threshold", type=float, default=0.2, help="seconds beyond the floor")
    a = ap.parse_args()
    if not os.environ.get("DEBUSSY_RUNTIME"):
        raise SystemExit("DEBUSSY_RUNTIME must name the runtime of a copy of the ledger (see README.md)")
    env = {k: v for k, v in os.environ.items() if k not in ("DEBUSSY_SESSION_ID", "DEBUSSY_RUN_ID")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    floor = min(run(["-h"], env)[0] for _ in range(3))
    print(f"# floor (-h): {floor:.2f}s")
    for command in lines(a.commands):
        t, rc, size = run(shlex.split(command), env)
        mark = "!" if t - floor > a.threshold else " "
        print(f"{mark} {t:6.2f}s +{t - floor:5.2f}s rc={rc} {size // 1024:6}k  debussy {command}", flush=True)


if __name__ == "__main__":
    main()
