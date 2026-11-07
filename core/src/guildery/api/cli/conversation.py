"""bin/conversation's entry point: the conversations as persisted in bridge/, rendered for a prompt."""
from __future__ import annotations

import sys
from pathlib import Path

from guildery.service.converse import Converse, Spawned

HELP = """conversation — Director ⇄ Guildery conversations as persisted in bridge/, oldest first.
  conversation [N]                      last N messages (default 12) of the governor's current conversation
  conversation --thread ID [N]          last N messages of one conversation
  conversation --thread ID --since T [--agent A]
                                        what was posted in it after epoch T, handled messages included (what a resumed
                                        session missed); with --agent, A's own posts cut at 400 characters
  conversation --current SUBJECT        the current conversation of a subject (dept-<id>, pr-<n>, release-<x>, …)
  conversation --pending                agent mail waiting for the governor's ops run, in full
"""


def _usage(what: str) -> int:
    print(f"conversation: {what}", file=sys.stderr)
    return 1


def main(argv: list[str], *, converse: Converse | None = None, home: Path | str | None = None) -> int:
    if argv[:1] in (["-h"], ["--help"]):
        print(HELP)
        return 0
    cv = converse or Converse.open(home, lambda args: Spawned(1))   # reading only: nothing is spawned from here
    a = argv
    try:
        if a[:1] == ["--current"]:
            if len(a) < 2 or not a[1]:
                return _usage("subject missing")
            print(cv.current(a[1]))
        elif a[:1] == ["--thread"]:
            if len(a) < 2 or not a[1]:
                return _usage("thread id missing")
            if a[2:3] == ["--since"]:
                if len(a) < 4 or not a[3]:
                    return _usage("epoch missing")
                agent = ""
                if a[4:5] == ["--agent"]:
                    if len(a) < 6 or not a[5]:
                        return _usage("agent id missing")
                    agent = a[5]
                sys.stdout.write(cv.history(a[1], since=float(a[3]), agent=agent))
            else:
                sys.stdout.write(cv.history(a[1], last=int(a[2]) if len(a) > 2 else 12))
        elif a[:1] == ["--pending"]:
            sys.stdout.write(cv.pending())
        else:
            sys.stdout.write(cv.history(cv.current("dept-governor"), last=int(a[0]) if a else 12))
    except ValueError as e:
        return _usage(str(e))
    return 0
