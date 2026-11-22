#!/usr/bin/env python3
"""A stand-in for the `vibe -p …` that the page Compte's check runs (the Mistral account, ADR 0020 D12): it reads the key where Vibe reads
it, `MISTRAL_API_KEY` in `$VIBE_HOME/.env`; a key that starts with `sk-e2e` is accepted, any other is refused as Vibe refuses a bad key."""

import os
import sys
from pathlib import Path

key = ""
env = Path(os.environ["VIBE_HOME"]) / ".env"
if env.exists():
    for line in env.read_text().splitlines():
        if line.startswith("MISTRAL_API_KEY="):
            key = line.split("=", 1)[1].strip()
if sys.argv[1:2] == ["-p"] and key.startswith("sk-e2e"):
    print('{"outcome": "success"}')
    sys.exit(0)
print("Error: Invalid API key (from env var MISTRAL_API_KEY)", file=sys.stderr)
sys.exit(1)
