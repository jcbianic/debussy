#!/usr/bin/env python3
"""A stand-in for `claude -p`: reads the prompt, says something, waits a moment, answers with a result event."""
import json
import sys
import time

prompt = sys.stdin.read()
print(json.dumps({"type": "assistant", "message": {"content": [
    {"type": "text", "text": "Je lis : " + prompt[:40]},
    {"type": "tool_use", "name": "Read", "input": {"file_path": "/work/notes.md"}},
    {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}},
]}}), flush=True)
time.sleep(1.5)
print(json.dumps({"type": "result", "total_cost_usd": 0.03, "num_turns": 1, "is_error": False, "result": "Réponse à : " + prompt[:60]}), flush=True)
