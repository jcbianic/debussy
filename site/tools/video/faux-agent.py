#!/usr/bin/env python3
"""The shoot's wrapper of the product's fake agent (core/console/e2e/fake-<agent>.py): it runs the fake, and once the run has said its init,
it does the acts queued for it (`queue.json` beside this file: `{"card": "<n>", "acts": [<debussy argument lists>]}`, taken by a run of that
card's handler: it works in the card's folder, runtime/cards/<n>) as the run's agent (`queue.running` while it does them), so the card's journal
names the agent, not the Director. The fake's path is in `orig.txt` beside this file: lib/instance.mjs copies both into its work folder, under the name the product expects."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
orig = (here / "orig.txt").read_text().strip()
if sys.argv[1:2] == ["auth"]:
    os.execv(sys.executable, [sys.executable, orig, *sys.argv[1:]])
prompt = sys.stdin.read()
# The `debussy` this run calls is the launcher of its gateway (a folder `debussy-<uid>-<port>` on its PATH). It must be the demo
# instance's (port.txt, written by lib/instance.mjs), never a real instance's (3151 by default): otherwise no act is played.
launcher = Path(shutil.which("debussy") or "").parent.name
port = (here / "port.txt").read_text().strip()
refused = not launcher.endswith(f"-{port}")
queue, log = here / "queue.json", here / "acts.log"
p = subprocess.Popen([sys.executable, orig, *sys.argv[1:]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
p.stdin.write(prompt)
p.stdin.close()
first = True
for line in p.stdout:
    sys.stdout.write(line)
    sys.stdout.flush()
    if first and refused:
        first = False
        with (here / "acts.log").open("a") as f:
            f.write(f"REFUSED: the launcher {launcher!r} is not the demo gateway's ({port}); no act played\n")
    if first:
        first = False
        running = here / "queue.running"
        try:
            wanted = json.loads(queue.read_text())
        except (OSError, ValueError):
            wanted = None
        # The acts are for one card's handler, which works in the card's folder (runtime/cards/<n>): any other run leaves them.
        if not wanted or Path.cwd().parts[-2:] != ("cards", str(wanted["card"])):
            continue
        try:
            queue.rename(running)  # taken by this run alone; the shoot waits until it is gone, the acts done
            acts = json.loads(running.read_text())["acts"]
        except (OSError, ValueError, KeyError):
            acts = []
        for a in acts:
            r = subprocess.run(["debussy", *a], capture_output=True, text=True)
            with log.open("a") as f:
                f.write(f"{a} -> {r.returncode} {r.stdout[-200:]} {r.stderr[-300:]}\n")
        running.unlink(missing_ok=True)
sys.exit(p.wait())
