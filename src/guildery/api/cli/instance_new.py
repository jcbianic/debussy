"""bin/instance-new's entry point: a new instance of the engine in one command, and its check (the work is
`guildery.service.instance_new.InstanceNew`; the arguments, texts and exit codes are the bash script's).

  bin/instance-new <dir> --name <Name> [--repo owner/name] [--product-dir <path>] [--depts governor,ops,product]
  bin/instance-new --here --name <Name> [--repo owner/name] [--product-dir <path>] [--depts governor,ops,product]
  bin/instance-new --check <dir>

Exit 0 done (--check: every step passed, no call names inklyne); 1 a step failed or a call names inklyne (--check), or git failed;
2 usage. The fork model it serves is declared superseded by Roots (operating/instances.md); it stays while the Installation page and
its tests use it.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional, Sequence

from guildery.service.instance_new import InstanceNew, Result, Spec

USAGE = """usage: bin/instance-new <dir> --name <Name> [--repo owner/name] [--product-dir <path>] [--depts governor,ops,product]
       bin/instance-new --here --name <Name> [--repo owner/name] [--product-dir <path>] [--depts governor,ops,product]
       bin/instance-new --check <dir>"""


def _options(args: "list[str]") -> "Optional[tuple[Spec, list[str]]]":
    """The options of `create` and `--here`: the spec and the other arguments; None (usage) when one is malformed."""
    got = {"--name": "", "--repo": "", "--product-dir": "", "--depts": ""}
    pos: "list[str]" = []
    i = 0
    while i < len(args):
        a = args[i]
        if a in got:
            if i + 1 >= len(args):
                return None
            got[a] = args[i + 1]
            i += 2
        elif a.startswith("-"):
            return None
        else:
            pos.append(a)
            i += 1
    if not got["--name"]:
        return None
    return Spec(got["--name"], got["--repo"], got["--product-dir"], got["--depts"]), pos


def _say(r: Result) -> int:
    sys.stdout.write(r.out)
    sys.stderr.write(r.err)
    return r.code


def main(argv: Sequence[str], *, home: Path | str, instance: Optional[InstanceNew] = None) -> int:
    args = list(argv)
    mode = args[0] if args else ""
    if mode in ("", "-h", "--help"):
        print(USAGE, file=sys.stderr)
        return 2
    instance = instance or InstanceNew(home)
    if mode == "--check":
        if len(args) != 2:
            print(USAGE, file=sys.stderr)
            return 2
        return _say(instance.check(args[1]))
    if mode == "--here":
        parsed = _options(args[1:])
        if parsed is None or parsed[1]:
            print(USAGE, file=sys.stderr)
            return 2
        return _say(instance.adopt(parsed[0]))
    parsed = _options(args)
    if parsed is None or len(parsed[1]) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    return _say(instance.create(parsed[1][0], parsed[0]))
