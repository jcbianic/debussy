#!/usr/bin/env python3
"""brief — the Director's reader on every open ask (Director 2026-10-01).

  brief scan        each tick: start a reader on open asks without a card
  brief <key>       start one now (also after the Director asked for a re-read)

A reader session (operating/prompts/director-reader.md) reads one ask from
bridge/asks.md as the Director would, gathers what it points to, and writes
the decision card bridge/briefs/<key>.json: enough to decide, short enough to
read. The console shows that card in place of the raw ask; a card it can't
make decidable goes back to the governor (verdict "bounced").

The Director's "pas assez clair" from the console writes
bridge/briefs/<key>.redo (his note): the next scan re-reads with it.
An edited ask gets a new key (bin/lib/asks.py), hence a new card.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOME / "bin/lib"))
sys.path.insert(0, str(HOME / "src"))   # the guildery package (src/)
from guildery.repository.settings import Settings   # noqa: E402
from roster import prompt_path   # noqa: E402
from asks import BRIEFS, parse_asks, read_brief   # noqa: E402

SESSIONS = HOME / "runtime/sessions"
MARKS = HOME / "runtime/briefs"   # <key>.tries: spawn attempts, so a failing reader isn't relaunched forever
PER_SCAN = 2
MAX_TRIES = 2
REPO = Settings.load(HOME).get("INKLYNE_REPO")


def running_roles() -> set[str]:
    out = set()
    for f in SESSIONS.glob("*.json"):
        try:
            s = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if s.get("status") == "running":
            out.add(s.get("role", ""))
    return out


def tries(key: str) -> int:
    try:
        return int((MARKS / f"{key}.tries").read_text())
    except (OSError, ValueError):
        return 0


def spawn(ask: dict) -> str:
    key = ask["key"]
    redo = BRIEFS / f"{key}.redo"
    note = redo.read_text().strip() if redo.exists() else ""
    prev = read_brief(key)
    lines = [prompt_path(HOME, "director-reader").read_text(), "\n## This run",
             f"- GUILDERY_HOME: {HOME} (your working directory)", f"- Product repo: {REPO}",
             f"- Ask key: `{key}` → write `bridge/briefs/{key}.json`",
             "\n## The ask, as the governor wrote it\n", ask["raw"]]
    if note:
        lines += ["\n## Re-read asked by the Director", "He read your previous card and wrote:\n",
                  f"> {note}", "\nYour previous card (fix what he points at; don't grow it past the budget "
                  "unless his note asks for more):\n", "```json", json.dumps(prev, ensure_ascii=False, indent=1), "```"]
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
        f.write("\n".join(lines) + "\n")
    cmd = [str(HOME / "bin/guildery"), "spawn", f"brief-{key}", "--item", f"ask-{key}", "--dept", "governor", "--model", "default", "--effort", "high",
           "--budget", "1", "--prompt-file", f.name]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True)
    finally:
        Path(f.name).unlink(missing_ok=True)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip() or f"spawn rc={out.returncode}")
    MARKS.mkdir(parents=True, exist_ok=True)
    (MARKS / f"{key}.tries").write_text(str(0 if note else tries(key) + 1))
    redo.unlink(missing_ok=True)
    return out.stdout.strip().splitlines()[-1]


def due(ask: dict, busy: set[str]) -> bool:
    key = ask["key"]
    if f"brief-{key}" in busy:
        return False
    if (BRIEFS / f"{key}.redo").exists():
        return True
    return read_brief(key) is None and tries(key) < MAX_TRIES


def main(argv: list[str]) -> int:
    BRIEFS.mkdir(parents=True, exist_ok=True)
    opens = parse_asks()["open"]
    if argv[:1] == ["scan"]:
        busy, n = running_roles(), 0
        for a in opens:
            if n >= PER_SCAN or not due(a, busy):
                continue
            try:
                print(f"brief {a['key']} → {spawn(a)}")
                n += 1
            except RuntimeError as e:   # ahead of pace, quota: the next tick retries
                print(f"brief {a['key']}: {e}", file=sys.stderr)
                return 0
        return 0
    if len(argv) == 1:
        a = next((x for x in opens if x["key"] == argv[0]), None)
        if not a:
            print(f"no open ask {argv[0]}", file=sys.stderr)
            return 1
        print(spawn(a))
        return 0
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
