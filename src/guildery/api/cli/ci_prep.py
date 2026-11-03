"""bin/ci-prep's entry point: get an inklyne worktree ready for `make ci`.

Progress goes to stderr; stdout gets one JSON line {"prep": {step: ok|réparé|échec}, "failed": step|null,
"detail": text|null}. Exit 0 ready, 1 a step failed, 2 usage.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from guildery.service.pull_requests import PullRequests, Refused

USAGE = """  ci-prep <worktree>"""


def say(tag: str, text: str) -> None:
    print(text if tag == "echo" else f"[{tag}] {text}", file=sys.stderr, flush=True)


def main(argv: list[str], *, prs: PullRequests | None = None, home: Path | str | None = None) -> int:
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        print(USAGE, file=sys.stderr)
        return 2
    try:
        r = (prs or PullRequests.open(home, say=say)).verify("prep", argv[0])
    except Refused as e:
        print(f"ci-prep: {e.reason}", file=sys.stderr)
        return 2
    print(json.dumps(r.answers[0], ensure_ascii=False))
    return r.exit_code
