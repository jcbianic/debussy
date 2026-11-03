"""bin/instance-request's entry point: an instance asks the engine for a change, as one labelled issue on the engine's repository (the
work is `guildery.service.instance_link.InstanceLink.request`; the arguments, texts and exit codes are the bash script's). Run from an
instance's home; the only way anything goes back upstream: no push, no PR.

  bin/instance-request --title "<t>" [--body-file <f>] [--scope core|module:<id>] [--card <id>]

Prints the issue's URL. Exit 0 filed; 1 gh failed (labels or issue: nothing logged); 2 usage or refused.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional, Sequence

from guildery.service.instance_link import InstanceLink

USAGE = 'usage: bin/instance-request --title "<t>" [--body-file <f>] [--scope core|module:<id>] [--card <id>]'


def main(argv: Sequence[str], *, home: Path | str, link: Optional[InstanceLink] = None) -> int:
    got = {"--title": "", "--body-file": "", "--scope": "core", "--card": ""}
    args = list(argv)
    i = 0
    while i < len(args):
        if args[i] not in got or i + 1 >= len(args):
            print(USAGE, file=sys.stderr)
            return 2
        got[args[i]] = args[i + 1]
        i += 2
    if not got["--title"]:
        print(USAGE, file=sys.stderr)
        return 2
    r = (link or InstanceLink.open(home)).request(got["--title"], body_file=got["--body-file"], scope=got["--scope"], card=got["--card"])
    sys.stdout.write(r.out)
    sys.stderr.write(r.err)
    return r.code
