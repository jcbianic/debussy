"""tomlids: the ids a TOML file cites, translated in its text and nothing else touched (ADR 0076: the one migration that gives the boards
and the agents their emitted ids rewrites the files that cite them). Pure, and word for word: a comment, a blank line, a free text (a
`brief`) stays as it was, byte for byte; only the place named, at a key of a table, is read.

    retranslate(text, [Place("[board]", "steward", "post", {"ravel": "k7m2qx"})])    # `steward = { ravel = 2 }`: the key is translated
    Place(table, key, kind, ids, prefix="")

A place is a `key` of the table written `table` ("" for the top of the file; `[board]`, `[[states]]`: the header as the file spells it,
spaces apart), and what it holds: a `word` (a string, or a list of strings), or a `post` (an agent, a list of them, a table of weights
`{ ravel = 2 }`, or the long form `{ agents = …, threshold = 60, brief = "…" }`, whose own keys and `brief` are not ids). With a `prefix`
only the strings that start with it are read, after it: `for = "steward:<board>"`. A text that does not read as TOML is returned as it is."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

HEADER = re.compile(r"\s*(\[\[?[^\]\n]*\]\]?)")
KEY = re.compile(r"\s*(?:[A-Za-z0-9_-]+|\"[^\"\n]*\"|'[^'\n]*')\s*=")
WORD = re.compile(r"[A-Za-z0-9_-]+")


@dataclass(frozen=True)
class Place:
    table: str
    key: str
    kind: Literal["word", "post"]
    ids: Mapping[str, str]
    prefix: str = ""


def retranslate(text: str, places: Sequence[Place]) -> str:
    lines = text.splitlines(keepends=True)
    table, i, out = "", 0, []
    while i < len(lines):
        if (head := HEADER.match(lines[i])) and not KEY.match(lines[i]):
            table = re.sub(r"\s+", "", head[1])
        if not KEY.match(lines[i]):
            out.append(lines[i])
            i += 1
            continue
        end, parsed = _statement(lines, i)
        key = _name(lines[i])
        place = next((p for p in places if p.table == table and p.key == key), None)
        if place is None or end is None:
            out.extend(lines[i : (end or i) + 1])
        else:
            eq = lines[i].index("=") + 1
            rest = lines[i][eq:] + "".join(lines[i + 1 : end + 1])
            out.append(lines[i][:eq] + _value(rest, parsed, place))
        i = (end or i) + 1
    return "".join(out)


def _name(line: str) -> str:
    return line.split("=", 1)[0].strip().strip("\"'")


def _statement(lines: list[str], start: int) -> tuple[int | None, Any]:
    """Where the `key = value` that begins at `start` ends (the last of its lines), and what it says; None when it never reads."""
    for end in range(start, len(lines)):
        try:
            [parsed] = tomllib.loads("".join(lines[start : end + 1])).values()
        except tomllib.TOMLDecodeError, ValueError:
            continue
        return end, parsed
    return None, None


def _string(s: str, at: int) -> int:
    """Where the string that opens at `at` closes (exclusive)."""
    mark = s[at] * 3 if s.startswith(s[at] * 3, at) else s[at]
    i = at + len(mark)
    while i < len(s):
        if s[i] == "\\" and mark[0] == '"':
            i += 2
        elif s.startswith(mark, i):
            return i + len(mark)
        else:
            i += 1
    return len(s)


def _value(s: str, parsed: Any, place: Place) -> str:
    """The value `s` (a key's text after its `=`) with the ids of `place` translated."""
    long_form = place.kind == "post" and isinstance(parsed, dict) and "agents" in parsed
    out, i, depth, last = [], 0, 0, ""
    while i < len(s):
        c = s[i]
        if c == "#":
            j = s.find("\n", i)
            j = len(s) if j < 0 else j
            out.append(s[i:j])
            i = j
        elif c in "\"'":
            j = _string(s, i)
            mark = 3 if s.startswith(c * 3, i) else 1
            raw, inner = s[i:j], s[i + mark : j - mark]
            is_key = depth > 0 and s[j:].lstrip(" \t").startswith("=")
            if is_key:
                last = inner
            keep = (is_key and (place.kind != "post" or (long_form and depth == 1))) or (not is_key and last == "brief")
            out.append(raw if keep else raw[:mark] + _id(inner, place) + raw[len(raw) - mark :])
            i = j
        elif m := WORD.match(s, i):
            word, j = m[0], m.end()
            if depth > 0 and s[j:].lstrip(" \t").startswith("="):
                last = word
                translated = place.kind == "post" and not (long_form and depth == 1)
                out.append(_id(word, place) if translated else word)
            else:
                out.append(word)
            i = j
        else:
            depth += (c == "{") - (c == "}")
            out.append(c)
            i += 1
    return "".join(out)


def _id(word: str, place: Place) -> str:
    if place.prefix:
        return place.prefix + place.ids.get(word[len(place.prefix) :], word[len(place.prefix) :]) if word.startswith(place.prefix) else word
    return place.ids.get(word, word)
