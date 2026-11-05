"""board_flow: a board declared in a file (operating/board-self.yaml), read without a dependency.

Pure rules, no I/O: the caller reads the file and passes its text. The package has no dependency, so
this is a minimal reader for the YAML subset a board file uses, not YAML:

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

Public interface: read_yaml.
"""
from __future__ import annotations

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
