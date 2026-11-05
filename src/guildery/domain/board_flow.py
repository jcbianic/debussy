"""board_flow: a board declared in a file (operating/board-self.yaml), read without a dependency.

Pure rules, no I/O: the caller reads the file and passes its text. `flow_of(text)` reads and checks the flow
a board file declares (columns, steps, what lets a card enter and leave each step); `read_yaml(text)` is the
reader under it. The package has no dependency, so the reader is a minimal one for the YAML subset a board
file uses, not YAML:

- block mappings and block sequences, indented by 2 spaces (a sequence item is `- ` then a scalar or the
  first `key: value` of a mapping whose other keys sit 2 columns right of the dash); a `key:` with
  nothing after it and no deeper block is None;
- inline lists `[a, b]` of scalars (no nesting);
- scalars: plain (str: a number stays text), 'single' ('' is a quote), "double" (\\" \\\\ \\n \\t);
  `true` and `false` (bool), `null` and `~` (None), only when plain;
- `#` comments (at the start of a line or after a space, outside quotes) and blank lines.

Refused with a ValueError that names the line (`line N: ...`): tabs, anchors and aliases (`&`, `*`),
block scalars (`|`, `>`), tags (`!`), flow mappings (`{}`), nested inline lists, a duplicate key, an
indentation that is odd or does not step 2 under its parent, `---` / `...`, an unclosed quote or bracket.

The flow file (`flow_of`):

    board: self                    # required
    mode: orchestrated             # the only mode a flow describes
    columns:                       # left to right
      - {id, label, steps: [step ids, top to bottom]}
    steps:                         # in the order a card goes through them
      - id, label, column (a column id), optional (true or false, default false),
        enters: [{from, when}]     # `from` is a step id, or `start` (a card is born there: no step leads to it)
        exits:  [{to, when, verdict?}]   # `verdict`: the Director's verdict that takes the card there (go, reframe, close)

`when` is a line of French the Director reads. The flow is refused (ValueError naming the step or the field) when
a column lists an unknown step, a step sits in no column or in two, a step's `column` is not its column, an exit
goes to an unknown step or lacks its `when`, an exit A->B has no enter on B from A (or the reverse), the mode is
not `orchestrated`, a key is unknown. That the flow agrees with stage.py is the business of tests/guildery/test_board_flow.py.

Public interface: read_yaml, flow_of; types Flow, Column, FlowStep, Enter, Exit; START.
"""
from __future__ import annotations

from dataclasses import dataclass

START = "start"   # an `enters` source that is no step: the card is born there

_Line = tuple[int, int, str]  # (line number, indent, content without comment and trailing blanks)
_ESCAPES = {'"': '"', "\\": "\\", "n": "\n", "t": "\t"}


def read_yaml(text: str):
    """The dict, list, str, bool or None a board file's `text` says; ValueError naming the line otherwise."""
    lines: list[_Line] = []
    for no, raw in enumerate(text.splitlines(), 1):
        if "\t" in raw:
            raise ValueError(f"line {no}: tab (indent with 2 spaces)")
        content = raw[: _comment_start(raw)].rstrip()
        if not content.strip():
            continue
        indent = len(content) - len(content.lstrip(" "))
        content = content.lstrip(" ")
        if content == "---" or content.startswith("--- ") or content == "...":
            raise ValueError(f"line {no}: '{content[:3]}' document marker not supported")
        if indent % 2:
            raise ValueError(f"line {no}: bad indentation ({indent} spaces, a multiple of 2 expected)")
        lines.append((no, indent, content))
    if not lines:
        return None
    no, indent, content = lines[0]
    if indent:
        raise ValueError(f"line {no}: bad indentation (the document starts at column 0)")
    if len(lines) == 1 and not _is_item(content) and _split_key(content, no) is None:
        return _scalar(content, no)
    value, at = _block(lines, 0, 0)
    if at < len(lines):
        raise ValueError(f"line {lines[at][0]}: bad indentation")
    return value


def _is_item(content: str) -> bool:
    return content == "-" or content.startswith("- ")


def _block(lines: list[_Line], at: int, indent: int):
    no, _, content = lines[at]
    if _is_item(content):
        return _sequence(lines, at, indent)
    if _split_key(content, no) is None:
        raise ValueError(f"line {no}: expected 'key: value' or '- item'")
    return _mapping(lines, at, indent)


def _mapping(lines: list[_Line], at: int, indent: int):
    out: dict = {}
    while at < len(lines) and lines[at][1] == indent:
        no, _, content = lines[at]
        if _is_item(content):
            raise ValueError(f"line {no}: a '- ' item among keys (indent the sequence 2 under its key)")
        split = _split_key(content, no)
        if split is None:
            raise ValueError(f"line {no}: expected 'key: value'")
        key, rest = split
        if key in out:
            raise ValueError(f"line {no}: duplicate key {key!r}")
        at += 1
        if rest:
            out[key] = _scalar(rest, no)
        elif at < len(lines) and lines[at][1] > indent:
            if lines[at][1] != indent + 2:
                raise ValueError(f"line {lines[at][0]}: bad indentation (2 spaces under {key!r})")
            out[key], at = _block(lines, at, indent + 2)
        else:
            out[key] = None
    if at < len(lines) and lines[at][1] > indent:
        raise ValueError(f"line {lines[at][0]}: bad indentation")
    return out, at


def _sequence(lines: list[_Line], at: int, indent: int):
    out: list = []
    while at < len(lines) and lines[at][1] == indent and _is_item(lines[at][2]):
        no, _, content = lines[at]
        rest = content[1:].strip()
        if not rest:
            raise ValueError(f"line {no}: an empty '-' item is not supported")
        if _is_item(rest):
            raise ValueError(f"line {no}: nested '- -' sequence not supported")
        if content[1:2] != " " or content[2:3] == " ":
            raise ValueError(f"line {no}: one space expected after '-'")
        if _split_key(rest, no) is None:
            out.append(_scalar(rest, no))
            at += 1
        else:  # the item is a mapping whose keys sit 2 columns right of the dash
            lines[at] = (no, indent + 2, rest)
            item, at = _mapping(lines, at, indent + 2)
            out.append(item)
    if at < len(lines) and lines[at][1] > indent:
        raise ValueError(f"line {lines[at][0]}: bad indentation")
    return out, at


def _opens_quote(s: str, i: int) -> bool:
    """A quote at s[i] starts a quoted scalar only where a scalar can start: after `:`, `-`, `[`, `,` or at the start."""
    if s[i] not in "'\"":
        return False
    before = s[:i].rstrip()
    if not before or before[-1] in "[,":
        return True
    return before[-1] in ":-" and s[i - 1] == " "  # glued to a word, it is an apostrophe


def _quoted_end(s: str, i: int, no: int) -> int:
    """Index just after the quoted scalar opening at s[i]."""
    q = s[i]
    j = i + 1
    while j < len(s):
        if q == "'" and s[j] == "'":
            if s[j + 1 : j + 2] == "'":
                j += 2
                continue
            return j + 1
        if q == '"' and s[j] == "\\":
            j += 2
            continue
        if q == '"' and s[j] == '"':
            return j + 1
        j += 1
    raise ValueError(f"line {no}: unclosed quote")


def _comment_start(s: str) -> int:
    i = 0
    while i < len(s):
        if _opens_quote(s, i):
            try:
                i = _quoted_end(s, i, 0)
            except ValueError:
                return len(s)  # the unclosed quote is reported with its line by the scalar reader
            continue
        if s[i] == "#" and (i == 0 or s[i - 1] == " "):
            return i
        i += 1
    return len(s)


def _split_key(content: str, no: int):
    """(key, rest of the line) of a `key: rest` line, None when it is not one."""
    if _opens_quote(content, 0):
        end = _quoted_end(content, 0, no)
        after = content[end:]
        if after[:1] == ":" and (len(after) == 1 or after[1] == " "):
            return _unquote(content[:end], no), after[1:].strip()
        return None
    if content[:1] in "[{":
        return None
    i = 0
    while i < len(content):
        if content[i] == ":" and (i + 1 == len(content) or content[i + 1] == " "):
            key = content[:i].rstrip()
            if not key:
                raise ValueError(f"line {no}: empty key")
            _refuse_special(key, no)
            return key, content[i + 1 :].strip()
        i += 1
    return None


def _refuse_special(s: str, no: int) -> None:
    lead = s[:1]
    if lead == "&":
        raise ValueError(f"line {no}: anchor '&' not supported")
    if lead == "*":
        raise ValueError(f"line {no}: alias '*' not supported")
    if lead in "|>":
        raise ValueError(f"line {no}: block scalar {lead!r} not supported")
    if lead == "{":
        raise ValueError(f"line {no}: flow mapping '{{' not supported")
    if lead == "!":
        raise ValueError(f"line {no}: tag '!' not supported")


def _unquote(token: str, no: int) -> str:
    body = token[1:-1]
    if token[0] == "'":
        return body.replace("''", "'")
    out, i = [], 0
    while i < len(body):
        if body[i] == "\\":
            c = body[i + 1 : i + 2]
            if c not in _ESCAPES:
                raise ValueError(f"line {no}: unknown escape '\\{c}'")
            out.append(_ESCAPES[c])
            i += 2
        else:
            out.append(body[i])
            i += 1
    return "".join(out)


def _scalar(s: str, no: int):
    s = s.strip()
    if _opens_quote(s, 0):
        if _quoted_end(s, 0, no) != len(s):
            raise ValueError(f"line {no}: text after the closing quote")
        return _unquote(s, no)
    if s.startswith("["):
        return _inline_list(s, no)
    _refuse_special(s, no)
    for i, c in enumerate(s):
        if c == ":" and (i + 1 == len(s) or s[i + 1] == " "):
            raise ValueError(f"line {no}: ':' not allowed in a plain scalar (quote it)")
    if s[:1] in "'\"":
        raise ValueError(f"line {no}: unclosed quote")
    if s == "true":
        return True
    if s == "false":
        return False
    if s in ("null", "~"):
        return None
    return s


def _inline_list(s: str, no: int) -> list:
    if not s.endswith("]"):
        raise ValueError(f"line {no}: inline list not closed with ']'")
    inner = s[1:-1].strip()
    if not inner:
        return []
    items, start, i = [], 0, 0
    while i <= len(inner):
        if i < len(inner) and _opens_quote(inner, i):
            i = _quoted_end(inner, i, no)
            continue
        if i == len(inner) or inner[i] == ",":
            token = inner[start:i].strip()
            if not token:
                raise ValueError(f"line {no}: empty item in an inline list")
            if token[0] in "[{":
                raise ValueError(
                    f"line {no}: " + ("flow mapping '{' not supported" if token[0] == "{" else "nested inline list not supported")
                )
            items.append(_scalar(token, no))
            start = i + 1
        i += 1
    return items


@dataclass(frozen=True)
class Enter:
    source: str   # a step id, or START
    when: str


@dataclass(frozen=True)
class Exit:
    target: str   # a step id
    when: str
    verdict: str | None = None   # the Director's verdict that takes the card there


@dataclass(frozen=True)
class Column:
    id: str
    label: str
    steps: tuple[str, ...]


@dataclass(frozen=True)
class FlowStep:
    id: str
    label: str
    column: str
    optional: bool
    enters: tuple[Enter, ...]
    exits: tuple[Exit, ...]


@dataclass(frozen=True)
class Flow:
    columns: tuple[Column, ...]
    steps: tuple[FlowStep, ...]


def flow_of(text: str) -> Flow:
    """The Flow a board file declares; ValueError naming the line, the step or the field when it is malformed or incoherent."""
    doc = read_yaml(text)
    if not isinstance(doc, dict):
        raise ValueError("flow: a mapping (board, mode, columns, steps) expected")
    _keys(doc, "flow", {"board", "mode", "columns", "steps"})
    if not isinstance(doc.get("board"), str) or not doc["board"]:
        raise ValueError("board: missing (the board's name, e.g. self)")
    mode = doc.get("mode")
    if mode != "orchestrated":
        raise ValueError(f"mode: {mode!r} is not supported (only 'orchestrated')" if mode else "mode: missing ('orchestrated' expected)")
    columns = tuple(_column(c, i) for i, c in enumerate(_items(doc, "columns")))
    steps = tuple(_step(s, i) for i, s in enumerate(_items(doc, "steps")))
    _agree(columns, steps)
    return Flow(columns, steps)


def _items(doc: dict, key: str) -> list:
    items = doc.get(key)
    if not isinstance(items, list) or not items:
        raise ValueError(f"{key}: a non-empty list expected")
    return items


def _keys(item: dict, where: str, allowed: set[str]) -> None:
    for key in item:
        if key not in allowed:
            raise ValueError(f"{where}: unknown key {key!r}")


def _text(item: dict, key: str, where: str) -> str:
    value = item.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"{where}: missing {key!r}")
    return value


def _column(item, at: int) -> Column:
    where = f"columns[{at}]"
    if not isinstance(item, dict):
        raise ValueError(f"{where}: a mapping (id, label, steps) expected")
    cid = _text(item, "id", where)
    where = f"column {cid!r}"
    _keys(item, where, {"id", "label", "steps"})
    ids = item.get("steps")
    if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
        raise ValueError(f"{where}: 'steps' must be a non-empty list of step ids")
    return Column(cid, _text(item, "label", where), tuple(ids))


def _links(item: dict, key: str, where: str, peer: str, extra: set[str]) -> list[dict]:
    links = item.get(key) or []
    if not isinstance(links, list):
        raise ValueError(f"{where}: {key!r} must be a list")
    for link in links:
        if not isinstance(link, dict):
            raise ValueError(f"{where}: each of {key!r} is a mapping ({peer}, when)")
        _keys(link, f"{where} {key}", {peer, "when"} | extra)
        if not isinstance(link.get(peer), str) or not link[peer]:
            raise ValueError(f"{where}: an item of {key!r} lacks {peer!r}")
        if not isinstance(link.get("when"), str) or not link["when"]:
            raise ValueError(f"{where}: {key[:-1]} {peer} {link[peer]!r} has no 'when' (the condition, one line)")
    return links


def _step(item, at: int) -> FlowStep:
    where = f"steps[{at}]"
    if not isinstance(item, dict):
        raise ValueError(f"{where}: a mapping (id, label, column...) expected")
    sid = _text(item, "id", where)
    where = f"step {sid!r}"
    if sid == START:
        raise ValueError(f"{where}: {START!r} is reserved (the source of a card's birth)")
    _keys(item, where, {"id", "label", "column", "optional", "enters", "exits"})
    optional = item.get("optional", False)
    if not isinstance(optional, bool):
        raise ValueError(f"{where}: 'optional' must be true or false")
    enters = tuple(Enter(e["from"], e["when"]) for e in _links(item, "enters", where, "from", set()))
    exits = []
    for e in _links(item, "exits", where, "to", {"verdict"}):
        verdict = e.get("verdict")
        if verdict is not None and (not isinstance(verdict, str) or not verdict):
            raise ValueError(f"{where}: exit to {e['to']!r} has a bad 'verdict'")
        exits.append(Exit(e["to"], e["when"], verdict))
    return FlowStep(sid, _text(item, "label", where), _text(item, "column", where), optional, enters, tuple(exits))


def _agree(columns: tuple[Column, ...], steps: tuple[FlowStep, ...]) -> None:
    ids: set[str] = set()
    for s in steps:
        if s.id in ids:
            raise ValueError(f"step {s.id!r}: declared twice")
        ids.add(s.id)
    cols = {c.id for c in columns}
    if len(cols) != len(columns):
        raise ValueError("columns: an id is declared twice")
    homes: dict[str, list[str]] = {}
    for c in columns:
        for sid in c.steps:
            if sid not in ids:
                raise ValueError(f"column {c.id!r}: unknown step {sid!r}")
            homes.setdefault(sid, []).append(c.id)
    for s in steps:
        if s.column not in cols:
            raise ValueError(f"step {s.id!r}: column {s.column!r} is not a column")
        where = homes.get(s.id, [])
        if not where:
            raise ValueError(f"step {s.id!r}: in no column")
        if len(where) > 1:
            raise ValueError(f"step {s.id!r}: in two columns ({', '.join(map(repr, where))})")
        if where[0] != s.column:
            raise ValueError(f"step {s.id!r}: its column is {s.column!r} but column {where[0]!r} lists it")
    for s in steps:
        for e in s.exits:
            if e.target not in ids:
                raise ValueError(f"step {s.id!r}: exit to unknown step {e.target!r}")
        for n in s.enters:
            if n.source != START and n.source not in ids:
                raise ValueError(f"step {s.id!r}: enter from unknown step {n.source!r}")
    by_id = {s.id: s for s in steps}
    for s in steps:
        for e in s.exits:
            if not any(n.source == s.id for n in by_id[e.target].enters):
                raise ValueError(f"step {s.id!r}: exit to {e.target!r}, but step {e.target!r} has no enter from {s.id!r}")
        for n in s.enters:
            if n.source != START and not any(e.target == s.id for e in by_id[n.source].exits):
                raise ValueError(f"step {s.id!r}: enter from {n.source!r}, but step {n.source!r} has no exit to {s.id!r}")
