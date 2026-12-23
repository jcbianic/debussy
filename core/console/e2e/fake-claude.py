#!/usr/bin/env python3
"""A stand-in for `claude -p` that speaks the stream-json Claude Code does: its init (permission mode, tools, MCP servers), a turn that
reads a file, uses a skill, edits a file, writes one and runs a command that fails (with their tool results and the context usage),
then the result with the context window. `claude auth …` plays Claude Code's account (the page Compte); every run reports the quota (`rate_limit_event`), the probe's too.
A prompt with a line `DELEGATE name=<n> title=<t> role=<r> brief=<text>` also delegates, as an agent would: it runs `debussy session tell
--create --name <n> --title <t> --role <r> "<text>"`, the `debussy` first on its PATH, the instance's launcher, since its environment has no
context of the instance (ADR 0075); the gateway knows its run by its token (DEBUSSY_TOKEN, the only one of its variables the launcher sends), so the new session's owner is the one it runs in. Session refuses it (FREE_SESSION) to a run that serves a brick above (a card's handler): only the Director's sessions use it. A line `PROGRESS card=<n> text=<t>` writes progress on the card: `debussy card progress --id <n> <t>`, the actor of the line being its run, by its token. A line `RUN <cmd>` runs a command of the work (a shell line, its output kept in `run.out` beside the fake) and waits for it: the video shoot of the site (site/tools/video) keeps a session at work that way. A line `WHOAMI` runs `debussy whoami` and keeps its answer in `whoami.out`; `FILED name=<n>` tells a new session by `--file` and keeps the answer in `filed.out` (the runner e2e). A line `FRAME` deposits a framing on its card (the one the first message names by `card show --id`): `debussy card artifact --id … --type framing --file framing.md`, the file written beside the fake, so at a runner it crosses the door with the command (the runner e2e). A line `ADVANCE card=<n> to=<state>` moves the card: `debussy card state --id … --to …`, its answer kept in `advance.out`. A line `ASSIGN to=<agent> name=<n> brief=<text>` delegates: `debussy agent delegate --to … --name … --brief …`. A line `ASSIGN_OR_ASK to=<agent> name=<n> ask=<text>` delegates, and when it is refused (exit 3) writes `ask` to the card's journal as a question. A prompt with "[lent]" keeps the run going for 6 seconds, long enough to look at it live. A prompt with "[tenu:<path>]" holds the run, once its first tool has been called, until the file `<path>` exists (a run whose prompt has an `ASSIGN` line, the handler that delegates, waits for `<path>.handler`): the test frees them one after the other, so that a delegation can be looked at at work, then having given back, whatever the clock says."""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

# `claude auth status|login|logout`: the account, kept in the runtime folder; logged in at first, and `login` takes any code.
if sys.argv[1:2] == ["auth"]:
    kept = Path(os.environ["DEBUSSY_RUNTIME"]) / "fake-claude-account.json"
    first = {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty", "email": "jean@example.org", "subscriptionType": "max"}
    account = json.loads(kept.read_text()) if kept.exists() else first
    verb = sys.argv[2]
    if verb == "status":
        print(json.dumps(account))
    elif verb == "logout":
        kept.write_text(json.dumps({"loggedIn": False, "authMethod": "none"}))
    elif verb == "login":
        print("If the browser didn't open, visit: https://claude.example/oauth/authorize?e2e=1")
        print("Paste code here if prompted > ", end="", flush=True)
        sys.stdin.readline()
        kept.write_text(json.dumps({**first, "email": "marie@example.org", "subscriptionType": "pro"}))
    sys.exit(0 if account.get("loggedIn") or verb != "status" else 1)

prompt = sys.stdin.read()


def emit(event):
    print(json.dumps(event), flush=True)


def usage(used):
    return {"input_tokens": 1000, "cache_read_input_tokens": used - 1000 - 500, "cache_creation_input_tokens": 0, "output_tokens": 500}


def tools_of(argv):
    """What Claude Code lists in `init.tools` for the command line it was given: the definition's `tools` less its `disallowedTools` (all
    the tools when it names none), `Agent` as `Task`, no `Grep` nor `Glob` (this Claude Code gives them through Bash); `--disallowedTools=<name>`
    removes a tool whole, a pattern (`Bash(rm *)`) none."""
    every = ["Read", "Edit", "Write", "Bash", "Skill", "Task", "Grep", "Glob", "ToolSearch", "WebFetch", "WebSearch"]
    named, banned = None, set()
    if "--agents" in argv:
        defined = next(iter(json.loads(argv[argv.index("--agents") + 1]).values()))
        named, banned = defined.get("tools"), set(defined.get("disallowedTools") or [])
    banned |= {a.split("=", 1)[1] for a in argv if a.startswith("--disallowedTools=") and "(" not in a}
    chosen = [t.split("(")[0] for t in named] if named is not None else ["Read", "Edit", "Write", "Bash", "Skill"]
    listed = ["Task" if t == "Agent" else t for t in chosen if t not in banned and t not in ("Grep", "Glob")]
    return [t for t in dict.fromkeys(listed) if t in every or t.startswith("mcp__")]


emit({"type": "system", "subtype": "init", "cwd": "/work", "model": "claude-opus-5-5", "permissionMode": "bypassPermissions",
      "tools": tools_of(sys.argv), "mcp_servers": [{"name": "github", "status": "connected"}, {"name": "gmail", "status": "connected"}]})
for m in re.finditer(r"^DELEGATE name=(\S+) title=(.+?) role=(\S+) brief=(.*)$", prompt, re.M):
    name, title, role, brief = m.groups()
    cmd = ["debussy", "session", "tell", "--create", "--name", name, "--title", title, "--role", role, brief]
    subprocess.run(cmd, check=False, capture_output=True, text=True)
for m in re.finditer(r"^PROGRESS card=(\d+) text=(.*)$", prompt, re.M):
    card, text = m.groups()
    subprocess.run(["debussy", "card", "progress", "--id", card, text], check=False, capture_output=True, text=True)
for m in re.finditer(r"^RUN (.+)$", prompt, re.M):
    done = subprocess.run(m.group(1), shell=True, check=False, capture_output=True, text=True)
    Path("run.out").write_text(done.stdout + done.stderr)
if re.search(r"^WHOAMI$", prompt, re.M):  # what the run's own CLI says of it (`debussy whoami`), kept in `whoami.out` beside the fake: at a runner, through the Hub's door
    done = subprocess.run(["debussy", "whoami"], check=False, capture_output=True, text=True)
    Path("whoami.out").write_text(f"{done.returncode}\n{done.stdout}{done.stderr}")
for m in re.finditer(r"^FILED name=(\S+)$", prompt, re.M):  # writes `note.txt` here and tells a new session of it by --file: at a runner, the file crosses the door with the command
    Path("note.txt").write_text("une note de l'atelier\n")
    done = subprocess.run(["debussy", "session", "tell", "--create", "--name", m.group(1), "--file", "note.txt", "lis la note"], check=False, capture_output=True, text=True)
    Path("filed.out").write_text(f"{done.returncode}\n{done.stdout}{done.stderr}")
if re.search(r"^FRAME$", prompt, re.M):  # a framing on its card, from a file of its own folder: at a runner, the file crosses the door with the command
    card = re.search(r"card show --id (\d+)", prompt)
    Path("framing.md").write_text("# Cadrage\n\nFaire la chose, simplement.\n")
    done = subprocess.run(["debussy", "card", "artifact", "--id", card.group(1) if card else "", "--type", "framing", "--file", "framing.md"], check=False, capture_output=True, text=True)
    Path("frame.out").write_text(f"{done.returncode}\n{done.stdout}{done.stderr}")
for m in re.finditer(r"^ADVANCE card=(\d+) to=(\S+)$", prompt, re.M):
    done = subprocess.run(["debussy", "card", "state", "--id", m.group(1), "--to", m.group(2)], check=False, capture_output=True, text=True)
    Path("advance.out").write_text(f"{done.returncode}\n{done.stdout}{done.stderr}")
for m in re.finditer(r"^ASSIGN to=(\S+) name=(\S+) brief=(.*)$", prompt, re.M):
    to, name, brief = m.groups()
    subprocess.run(["debussy", "agent", "delegate", "--to", to, "--name", name, "--brief", brief], check=False, capture_output=True, text=True)
for m in re.finditer(r"^ASSIGN_OR_ASK to=(\S+) name=(\S+) ask=(.*)$", prompt, re.M):  # delegates; refused (exit 3), asks the Director on its card instead
    to, name, ask = m.groups()
    r = subprocess.run(["debussy", "agent", "delegate", "--to", to, "--name", name, "--brief", "Fais-le."], check=False, capture_output=True, text=True)
    if r.returncode == 3:
        card = re.search(r"card show --id (\d+)", prompt)
        subprocess.run(["debussy", "card", "write", "--id", card.group(1) if card else "", "--kind", "question", ask], check=False, capture_output=True, text=True)
emit({"type": "assistant", "message": {"usage": usage(60_000), "content": [
    {"type": "text", "text": "Je lis : " + prompt[:40]},
    {"type": "tool_use", "id": "t1", "name": "Read", "input": {"file_path": "/work/notes.md"}},
    {"type": "tool_use", "id": "t2", "name": "Skill", "input": {"skill": "tdd", "args": ""}},
]}})
emit({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "contenu de notes.md"}]}})
hold = re.search(r"\[tenu:(\S+?)\]", prompt)
if hold:  # held until the test puts the file; at most two minutes, so that a test that forgot to does not hang the instance
    gate = Path(hold.group(1) + (".handler" if re.search(r"^ASSIGN ", prompt, re.M) else ""))
    for _ in range(600):
        if gate.exists():
            break
        time.sleep(0.2)
emit({"type": "assistant", "message": {"usage": usage(100_000), "content": [
    {"type": "tool_use", "id": "t3", "name": "Edit", "input": {"file_path": "/work/notes.md", "old_string": "ancien\n", "new_string": "nouveau\nplus\n"}},
    {"type": "tool_use", "id": "t4", "name": "Write", "input": {"file_path": "/work/new.txt", "content": "un\ndeux\n"}},
    {"type": "tool_use", "id": "t5", "name": "Bash", "input": {"command": "false"}},
]}})
emit({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t5", "content": "boom", "is_error": True}]}})
if "[lent]" in prompt:  # its pid, for whoever proves a stop reached it (the runner e2e)
    Path("pid.out").write_text(str(os.getpid()))
time.sleep(6 if "[lent]" in prompt else 1.5)
emit({"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "rateLimitType": "seven_day", "utilization": 0.42,
      "resetsAt": time.time() + 3 * 86400, "unifiedWindows": {"five_hour": {"utilization": 0.12, "resetsAt": time.time() + 3600, "status": "allowed"},
      "seven_day": {"utilization": 0.42, "resetsAt": time.time() + 3 * 86400, "status": "allowed"}}}})
if "[échec]" in prompt:  # the model's service refuses: the run ends on its error
    emit({"type": "result", "total_cost_usd": 0.01, "num_turns": 1, "is_error": True, "result": "API Error: 529 overloaded_error"})
    sys.exit(1)
emit({"type": "result", "total_cost_usd": 0.03, "num_turns": 1, "is_error": False, "result": "Réponse à : " + prompt.split("---\n\n")[-1][:60],
      "modelUsage": {"claude-opus-5-5": {"contextWindow": 200000}}})
