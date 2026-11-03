"""The checks of a landing: syntax of the touched files, the suite's count (service.land steps 3 and 3b)."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from guildery.repository.state_store import EVENTS_DIR
from guildery.service._land_ctx import flat


def _first_line(path: Path) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.readline().rstrip("\n")
    except OSError:
        return ""


def tool_of(rel: str, first: str) -> str:
    """Which check a touched file gets: json, node, python, bash, or "" (none)."""
    if rel.endswith(".json"):
        return "json"
    if (rel.startswith("bridge/console/") and rel.endswith(".js")) or (rel.startswith("bin/lib/") and rel.endswith(".mjs")):
        return "node"
    if rel.endswith(".py"):
        return "python"
    if rel.endswith(".sh") or rel == "guildery.conf":
        return "bash"
    if first.startswith("#!"):
        if "python" in first:
            return "python"
        if "bash" in first or first.endswith("/sh") or "/sh " in first or first.endswith(" sh") or " sh " in first:
            return "bash"
    return ""


def _json_stream(text: str) -> None:
    """`jq empty`: every value of the stream parses (an empty file is fine)."""
    dec, i, n = json.JSONDecoder(), 0, len(text)
    while True:
        while i < n and text[i] in " \t\r\n":
            i += 1
        if i >= n:
            return
        _, i = dec.raw_decode(text, i)


def _check_one(tool: str, path: Path) -> str:
    """"" when the file passes its check, else the message."""
    if tool == "json":
        try:
            _json_stream(path.read_text(encoding="utf-8"))
        except (ValueError, OSError) as e:
            return str(e)
    elif tool == "python":
        try:
            compile(path.read_bytes(), str(path), "exec", dont_inherit=True)
        except (SyntaxError, ValueError, OSError) as e:
            return str(e)
    else:
        argv = ["node", "--check", str(path)] if tool == "node" else ["bash", "-n", str(path)]
        try:
            p = subprocess.run(argv, capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL)
        except OSError as e:
            return str(e)
        if p.returncode:
            return (p.stderr or p.stdout).strip() or f"exit {p.returncode}"
    return ""


def check_files(wt: Path, files: "list[str]") -> "tuple[list[str], list[str]]":
    """(the checks that passed, as event lines; the failures, as `tool file: message`) for the files of the branch as they land."""
    done, failed = [], []
    for f in files:
        p = wt / f
        if not p.is_file():
            continue   # deleted by the branch
        tool = tool_of(f, _first_line(p))
        if not tool:
            continue
        msg = _check_one(tool, p)
        if msg:
            failed.append(f"{tool} {f}: {msg[:400]}")
        else:
            done.append({"json": f"jq empty {f}", "node": f"node --check {f}", "python": f"py_compile {f}",
                         "bash": f"bash -n {f}"}[tool])
    return done, failed


_SUITE = re.compile(r"^Suite (\d+) tests?$", re.M)
_RAN = re.compile(r"^Ran (\d+) tests? in ", re.M)
_NODE = re.compile(r"^(?:ℹ|#) tests (\d+)$", re.M)


def tests_counted(output: str) -> int:
    """The suite's count in a bin/test output: its `Suite N tests` (a fast run too), else the tests run (Python's and Node's)."""
    suite = _SUITE.findall(output)
    if suite:
        return int(suite[-1])
    return sum(int(x) for x in _RAN.findall(output)) + sum(int(x) for x in _NODE.findall(output))


def last_landed_count(home: Path) -> "int | None":
    """The tests count of the last land.ok event (its `tests: N` check), None when there is none."""
    last = None
    root = home / EVENTS_DIR
    for day in sorted(root.glob("*.jsonl")):
        try:
            lines = day.read_text(errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            if '"land.ok"' not in line:
                continue
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if not isinstance(ev, dict) or ev.get("kind") != "land.ok":
                continue
            for c in ev.get("checks") or []:
                if (m := re.match(r"tests: (\d+)", str(c))):
                    last = int(m[1])
    return last


def failure_lines(output: str, full: bool = False) -> str:
    """The first lines that say what failed in a bin/test output (`FAIL:`, `ERROR:`, `not ok`, `✖`; a whole run also its own
    `bin/test:` lines but the progress ones), else its last 3 lines."""
    pattern = re.compile(r"^(FAIL|ERROR): |^not ok |^✖ " + (r"|^bin/test: " if full else ""))
    found = [ln for ln in output.splitlines() if pattern.search(ln)][:5]
    if full:
        found = [ln for ln in found if not re.match(r"^bin/test: [0-9]* of ", ln)]
    return "\n".join(found) if found else "\n".join(output.splitlines()[-3:])


def one_line(text: str, limit: int) -> str:
    return flat(text[:limit])
