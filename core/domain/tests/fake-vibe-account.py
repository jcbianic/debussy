#!/usr/bin/env python3
"""A stand-in for the `vibe -p …` that the Mistral account's check runs (the first argument: a JSON state file the tests write through
`World.vibe`). It reads the key where Vibe reads it, `MISTRAL_API_KEY` in `$VIBE_HOME/.env`; a key listed in the state's `good` makes
it answer, any other (or none) is refused as Vibe refuses a bad key (exit 1, the error on stderr). Keys of the state: `good`
(the keys it accepts), `echo_key` (its error repeats the key it was given: a Vibe that leaks), `slow` (it does not answer in time).
Every call is counted in `calls`, with whether the shell's own key reached it and the folder it ran in."""

import json
import os
import sys
import time
from pathlib import Path

state_file, args = Path(sys.argv[1]), sys.argv[2:]
state = json.loads(state_file.read_text())
home = Path(os.environ["VIBE_HOME"])
key = ""
env_file = home / ".env"
if env_file.exists():
    for line in env_file.read_text().splitlines():
        if line.startswith("MISTRAL_API_KEY="):
            key = line.split("=", 1)[1].strip().strip("\"'")
state.setdefault("calls", []).append({"args": args, "shell_key": "MISTRAL_API_KEY" in os.environ, "cwd": os.getcwd(), "key": bool(key)})
state_file.write_text(json.dumps(state))
if state.get("slow"):
    time.sleep(30)
if args[:1] == ["-p"]:
    if key and key in state.get("good", []):
        print(json.dumps({"outcome": "success"}))
        sys.exit(0)
    print("Error: Invalid API key (from env var MISTRAL_API_KEY)" + (f" {key}" if state.get("echo_key") else ""), file=sys.stderr)
    sys.exit(1)
sys.exit(2)
