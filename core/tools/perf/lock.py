"""lock: does a slow read hold the others? Times short routes alone, then while a slow route runs (the ledger's single lock).

    DEBUSSY_RUNTIME=<runtime of a copy> python lock.py --slow /agents/e3vfdd [--short /cards/counts ...] [--port 3947]

Run by hand, outside CI."""

from __future__ import annotations

import argparse
import threading
import time

from gateway import Reader, serve


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--slow", required=True, help="the slow route started first")
    ap.add_argument("--short", nargs="*", default=["/health", "/cards/counts", "/sessions/ceilings"])
    ap.add_argument("--head-start", type=float, default=0.3, help="seconds the slow route runs before the short ones")
    ap.add_argument("--port", type=int, default=3947)
    a = ap.parse_args()
    serve(a.port)
    reader = Reader(a.port)
    reader.warm()
    for p in a.short:
        reader.get(p)
    for p in a.short:
        print(f"alone     {reader.get(p)[2]:7.3f}s {p}")
    slow = threading.Thread(target=lambda: print(f"slow      {reader.get(a.slow)[2]:7.3f}s {a.slow}"))
    slow.start()
    time.sleep(a.head_start)
    for p in a.short:
        print(f"during    {reader.get(p)[2]:7.3f}s {p}")
    slow.join()


if __name__ == "__main__":
    main()
