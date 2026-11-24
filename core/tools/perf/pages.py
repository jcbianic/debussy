"""pages: times a console page as the SUM of the reads it launches at each refresh, which the gateway serves one after the other.

    DEBUSSY_RUNTIME=<runtime of a copy> python pages.py [--pages pages.txt] [--reps 5] [--threshold 0.2] [--port 3946] [--out pages.json]

The pages file is data: `[page]` opens a page, a path is one of its reads, `@other` includes the reads of page `other` (the shell,
a board). Each repetition reads all of a page's reads in turn; the page's median and floor are those of the sums. Run by hand."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from gateway import Reader, lines, median, serve


def parse(raw: list[str]) -> dict[str, list[str]]:
    """The pages file: page name -> its reads, includes resolved."""
    own: dict[str, list[str]] = {}
    current = ""
    for line in raw:
        if line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]
            own[current] = []
        elif current:
            own[current].append(line)
        else:
            raise SystemExit(f"a read before any [page]: {line}")

    def reads(page: str, seen: tuple[str, ...] = ()) -> list[str]:
        out: list[str] = []
        for line in own[page]:
            if line.startswith("@"):
                if line[1:] in seen or line[1:] not in own:
                    raise SystemExit(f"unknown or circular include: {line}")
                out += reads(line[1:], (*seen, page))
            else:
                out.append(line)
        return out

    return {page: reads(page) for page in own}


def main() -> None:
    here = Path(__file__).parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pages", default=str(here / "pages.txt"))
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--threshold", type=float, default=0.2)
    ap.add_argument("--port", type=int, default=3946)
    ap.add_argument("--out", default="pages.json")
    a = ap.parse_args()
    pages = parse(lines(a.pages))
    serve(a.port)
    reader = Reader(a.port)
    reader.warm()
    rows: list[dict[str, object]] = []
    for page, reads in pages.items():
        sums = [sum(reader.get(p)[2] for p in reads) for _ in range(a.reps)]
        med, floor = median(sums), min(sums)
        mark = "!" if med > a.threshold else " "
        rows.append({"page": page, "reads": len(reads), "median": med, "floor": floor})
        print(f"{mark} {med:7.3f}s {floor:7.3f}s  {page} ({len(reads)} reads)", flush=True)
    Path(a.out).write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
