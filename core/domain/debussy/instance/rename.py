"""rename: the instance's name, as `debussy.toml` writes it (`debussy instance rename`). Only `name`, the label the console shows: the
`id` is the instance's identity (its state's folder, its master) and stays as it is. The rest of the file is kept as it was, the
comment after the value too."""

from __future__ import annotations

import json
import re

from debussy.instance.icon import HEADER, TABLE
from debussy.kernel.errors import invalid

NAME_KEY = re.compile(r"(\s*name\s*=\s*)(\"(?:[^\"\\]|\\.)*\"|'[^']*')(.*)", re.DOTALL)


def with_name(text: str, name: str) -> str:
    """Its `name` line given the new value, the line's own comment kept; INVALID when the file has no [instance] table with a `name` line."""
    lines = text.splitlines(keepends=True)
    start = next((n for n, line in enumerate(lines) if TABLE.fullmatch(line.rstrip("\r\n"))), None)
    if start is None:
        raise invalid("BAD_INSTANCE", "pas de table [instance] où écrire le nom")
    end = next((n for n in range(start + 1, len(lines)) if HEADER.match(lines[n])), len(lines))
    for n in range(start + 1, end):
        if m := NAME_KEY.fullmatch(lines[n]):
            lines[n] = f"{m[1]}{json.dumps(name, ensure_ascii=False)}{m[3]}"  # a TOML basic string
            return "".join(lines)
    raise invalid("BAD_INSTANCE", "pas de ligne `name = \"…\"` dans la table [instance] : éditez le fichier à la main")
