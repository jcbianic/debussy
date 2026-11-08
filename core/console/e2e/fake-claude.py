#!/usr/bin/env python3
"""A stand-in for `claude -p`: reads the prompt, says something, waits a moment, answers with a result event.

A prompt with a line `DELEGATE name=<n> title=<t> role=<r> brief=<text>` asks it to delegate, as an agent would: it runs
`debussy session tell --create --name <n> --title <t> --role <r> "<text>"`. It inherits DEBUSSY_SESSION_ID from its run's
environment, so the new session's owner is the session it runs in."""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

CORE = Path(__file__).resolve().parents[2]
prompt = sys.stdin.read()
print(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "Je lis : " + prompt[:40]}]}}), flush=True)
for m in re.finditer(r"^DELEGATE name=(\S+) title=(.+?) role=(\S+) brief=(.*)$", prompt, re.M):
    name, title, role, brief = m.groups()
    subprocess.run(
        ["uv", "run", "--project", str(CORE), "debussy", "session", "tell", "--create", "--name", name, "--title", title, "--role", role, brief],
        check=False, capture_output=True, text=True,
    )
time.sleep(1.5)
print(json.dumps({"type": "result", "total_cost_usd": 0.03, "num_turns": 1, "is_error": False, "result": "Réponse à : " + prompt[:60]}), flush=True)
