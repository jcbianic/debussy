#!/usr/bin/env python3
"""A stand-in for the `vibe -p …` that the Mistral account's check runs (the first argument: a JSON state file the tests write through
`World.vibe`). It reads the key where Vibe reads it, `MISTRAL_API_KEY` in `$VIBE_HOME/.env`; a key listed in the state's `good` makes
it answer, any other (or none) is refused as Vibe refuses a bad key (exit 1, the error on stderr). Keys of the state: `good`
(the keys it accepts), `echo_key` (its error repeats the key it was given: a Vibe that leaks), `slow` (it does not answer in time).
Every call is counted in `calls`, with whether the shell's own key reached it and the folder it ran in, and the `VIBE_*` variables it got.
`--setup` plays the full-terminal sign-in: it writes `setup_key` (a state key; none: it writes nothing, as a browser left unfinished) as
`MISTRAL_API_KEY` in `$VIBE_HOME/.env` in mode 0644 (python-dotenv does not keep 0600), and ends with `setup_code` (default 0)."""

import json
import os
import sys
import time

state_file, args = sys.argv[1], sys.argv[2:]
with open(state_file) as f:
    state = json.load(f)
home = os.environ["VIBE_HOME"]
key = ""
env_file = os.path.join(home, ".env")
if os.path.exists(env_file):
    with open(env_file) as f:
        for line in f:
            if line.startswith("MISTRAL_API_KEY="):
                key = line.split("=", 1)[1].strip().strip("\"'")
state.setdefault("calls", []).append(
    {
        "args": args,
        "shell_key": "MISTRAL_API_KEY" in os.environ,
        "cwd": os.getcwd(),
        "key": bool(key),
        "vibe_env": {k: v for k, v in os.environ.items() if k.startswith("VIBE_")},
    }
)
with open(state_file, "w") as f:
    json.dump(state, f)
if state.get("slow"):
    time.sleep(30)
if args == ["--setup"]:
    if state.get("setup_key"):
        os.makedirs(home, exist_ok=True)
        with open(env_file, "w") as f:
            f.write(f"MISTRAL_API_KEY={state['setup_key']}\n")
        os.chmod(env_file, 0o644)
    sys.exit(state.get("setup_code", 0))
if args[:1] == ["-p"]:
    if key and key in state.get("good", []):
        print(json.dumps({"outcome": "success"}))
        sys.exit(0)
    print("Error: Invalid API key (from env var MISTRAL_API_KEY)" + (f" {key}" if state.get("echo_key") else ""), file=sys.stderr)
    sys.exit(1)
sys.exit(2)
