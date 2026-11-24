"""routes: times the GET routes of the gateway on a copy of the ledger: median and floor (min) over N repetitions.

    DEBUSSY_RUNTIME=<runtime of a copy> python routes.py [--routes routes.txt] [--reps 5] [--threshold 0.2] [--port 3946] [--out routes.json]

One path per line in the routes file (default `routes.txt`, ids of the instance under test: edit them to your copy). A route whose
median is over `--threshold` seconds is marked `!`. Prints a table, writes the rows as JSON. Run by hand, outside CI."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from gateway import Reader, lines, median, serve


def main() -> None:
    here = Path(__file__).parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--routes", default=str(here / "routes.txt"))
    ap.add_argument("--reps", type=int, default=5, help="repetitions per route (3 to 5)")
    ap.add_argument("--threshold", type=float, default=0.2, help="seconds; a median over it is marked !")
    ap.add_argument("--port", type=int, default=3946)
    ap.add_argument("--out", default="routes.json")
    a = ap.parse_args()
    paths = lines(a.routes)
    serve(a.port)
    reader = Reader(a.port)
    reader.warm()
    rows: list[dict[str, object]] = []
    over = 0
    for path in paths:
        ts: list[float] = []
        status = size = 0
        for _ in range(a.reps):
            status, size, t = reader.get(path)
            ts.append(t)
        med, floor = median(ts), min(ts)
        mark = "!" if med > a.threshold else " "
        over += mark == "!"
        rows.append({"path": path, "status": status, "bytes": size, "median": med, "floor": floor, "max": max(ts)})
        print(f"{mark} {med:7.3f}s {floor:7.3f}s {status} {size / 1024:9.1f}k  {path}", flush=True)
    Path(a.out).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(f"# {over}/{len(paths)} routes over {a.threshold * 1000:.0f} ms (median); columns: median, floor")


if __name__ == "__main__":
    main()
