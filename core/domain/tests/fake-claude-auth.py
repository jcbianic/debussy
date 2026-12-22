#!/usr/bin/env python3
"""A stand-in for Claude Code's `claude auth status|login|logout` and for the quota's probe (`claude -p …`), its account kept in a JSON file (the first argument; the tests write
it through `World.claude`). `login` prints its address and its prompt as Claude Code does, then waits for a code on its input: "bon"
logs in (as `next`, the account the test prepared), anything else fails. Keys of the file that play a broken Claude Code:
`broken` (status prints no JSON), `no_url` (login ends without an address), `by_itself` (login ends on its own, as when the browser
of the machine finishes the sign-in), `logout_fails`. `auth status` run without CLAUDE_CONFIG_DIR (the machine's own Claude Code, card 463) answers `machine` (none: logged out). The probe reports `quota` (a `rate_limit_info`; none: it reports nothing) and
counts itself in `probes` (and `auth status` in `status_calls`); `probe_fails` makes it fail.

`mcp add|remove|login|list` play Claude Code's MCP commands (ADR 0098, M2), as measured by card 352's T1 (claude 2.1.337). The servers are
kept by the folder the command runs in (`scopes[cwd]`, Claude Code's local scope: a project's): what is added from one folder is not seen
from another. Every call is logged in `mcp_calls` as [cwd, argv]. `login` prints the lines the ADR copies: for a server added here, its
address and « Or paste the redirect URL here: », then waits for the URL (one that starts with `http://localhost` is taken); for any other name, « No MCP server named »."""

import fcntl
import json
import os
import sys
import time
from pathlib import Path

state_file, args = Path(sys.argv[1]), sys.argv[2:]
state = json.loads(state_file.read_text())


def write(content):
    """The file replaced whole: a `status` that starts meanwhile reads the old state or the new, never a file being written."""
    tmp = state_file.with_name(f"{state_file.name}.{os.getpid()}")
    tmp.write_text(json.dumps(content))
    os.replace(tmp, state_file)


def update(change):
    """`change` made to the file as it is now, one process at a time: a `status` and a `login` running together lose neither's write."""
    with state_file.with_name(f"{state_file.name}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state.clear()
        state.update(json.loads(state_file.read_text()))
        change(state)
        write(state)


def save(account):
    update(lambda now: now.update(account=account))


if args[:2] == ["auth", "status"]:
    update(lambda now: now.update(status_calls=now.get("status_calls", 0) + 1))
    if state.get("broken"):
        print("Error: something went wrong", file=sys.stderr)
        sys.exit(1)
    shown = state["account"] if "CLAUDE_CONFIG_DIR" in os.environ else state.get("machine", {"loggedIn": False})
    print(json.dumps(shown))
    sys.exit(0 if shown.get("loggedIn") else 1)
elif args[:2] == ["auth", "logout"]:
    if state.get("logout_fails"):
        print("Error: could not log out", file=sys.stderr)
        sys.exit(1)
    save({"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty"})
    print("Successfully logged out from your Anthropic account.")
elif args[:2] == ["auth", "login"]:
    if state.get("no_url"):
        print("Error: network unreachable")
        sys.exit(1)
    print("Opening browser to sign in…")
    print("If the browser didn't open, visit: https://claude.example/oauth/authorize?state=x")
    print("Paste code here if prompted > ", end="", flush=True)
    if state.get("by_itself"):
        time.sleep(0.1)
        save(state["next"])
        sys.exit(0)
    code = sys.stdin.readline().strip()
    if code != "bon":
        print("OAuth error: Invalid code")
        sys.exit(1)
    save(state["next"])
    print("Login successful.")
elif args[:1] == ["mcp"]:
    here = os.getcwd()
    state.setdefault("mcp_calls", []).append([here, args])
    servers = state.setdefault("scopes", {}).setdefault(here, {})
    verb = args[1]
    if verb == "add":
        given = list(args)
        if "--scope" in given:  # local is the default: any other scope is not what the tests play
            at = given.index("--scope")
            assert given[at + 1] == "local", given
            del given[at : at + 2]
        _, _, flag, transport, name, url, *rest = given
        if state.get("add_fails"):
            print(f"error: could not add {name}: {' '.join(args)}; bad token {' '.join(rest).split('Bearer ')[-1]}", file=sys.stderr)
            sys.exit(1)
        if name in servers:
            print(f"MCP server {name} already exists in local config", file=sys.stderr)
            write(state)
            sys.exit(1)
        servers[name] = {"transport": transport, "url": url, "headers": rest}
        write(state)
        print(f"Added HTTP MCP server {name} with URL: {url} to local config")
    elif verb == "remove":
        gone = servers.pop(args[2], None)
        write(state)
        if gone is None:
            print(f'No MCP server found with name: "{args[2]}"', file=sys.stderr)
            sys.exit(1)
        print(f"Removed MCP server {args[2]} from local config")
    elif verb == "list":
        write(state)
        print("\n".join(servers))
    elif verb == "login":
        name = args[2]
        write(state)
        if name in servers:
            print(f'Starting authentication for "{name}"…')
            print("Visit this URL to authorize: https://mcp.example/authorize?state=x")
            print("Waiting for authorization… (^C to cancel)")
            print("Or paste the redirect URL here: ", end="", flush=True)
            if not sys.stdin.readline().strip().startswith("http://localhost"):
                print("Error: that is not the redirect URL")
                sys.exit(1)
            print(f'Authenticated with "{name}". Its tools are now available in Claude Code.')
        else:
            print(f'No MCP server named "{name}". Configured servers: {", ".join(servers)}', file=sys.stderr)
            sys.exit(1)
    else:
        sys.exit(2)
elif args[:1] == ["-p"]:
    update(lambda now: now.update(probes=now.get("probes", 0) + 1))
    if state.get("probe_fails"):
        print("Error: not logged in", file=sys.stderr)
        sys.exit(1)
    print(json.dumps({"type": "system", "subtype": "init", "model": "claude-haiku"}))
    if state.get("quota"):
        print(json.dumps({"type": "rate_limit_event", "rate_limit_info": state["quota"]}))
    print(json.dumps({"type": "result", "result": "ok", "total_cost_usd": 0.0007}))
else:
    sys.exit(2)
