# core (v5): the session domain

Debussy's v5 base starts again from one domain, **Session**, served by a CLI and a gateway and shown in a console. Everything else
returns brick by brick. Design taken from PR 130 (ADR 0011–0013), session code only, with the roles, boards, pace and
cloud left out; the CLI's grammar follows the one that landed on `main` (`--name`/`--id`, `whoami`, `-a`, `--wait`).

    src/debussy/domain/       session.py (words, roll-up), session_gates.py (admit: Go | Held | Refused)
    src/debussy/repository/   session_store.py (SQLite ledger), agent_runner.py (ClaudeLocal), agent_fake.py, settings.py
    src/debussy/service/      sessions.py (tell, get, list, stop, sweep), session_ops.py (pydantic), build.py (wiring, init_ledger), stack.py (start)
    src/debussy/api/cli/      `debussy session tell|show|list|stop|sweep`, `debussy whoami` (identifiers are options: --name/--id)
    src/debussy/api/gateway/  FastAPI app, 127.0.0.1:3151, with a background pass every 2 s
    console/                  Nuxt 4 + Nuxt UI, the V2's skins, sidebar and header; one page, Sessions
    tests/                    pytest (FakeAgent, SQLite on :memory:); console/app/utils/*.test.ts; console/e2e/ (browser)

Three layers: the CLI, the gateway, the console. A session has an **id**, a **name**, an **owner** (who created it: the director,
another session, the engine), a **thread** (fil, free text), a folder, a model, a cost, and its runs.

## Run

```bash
cd core && uv sync
uv run debussy start                                     # ledger + migrations, gateway :3151, console :3150; Ctrl-C stops all
uv run debussy session tell --name demo --create --cwd . --thread fil-1 "bonjour"
uv run debussy session show --name demo --wait 60 --steps 5
uv run debussy session list [--thread fil-1] [-a]
uv run debussy session stop --name demo [--reason "fin"]
```

`debussy start [--dev] [--build] [--no-console] [--init-only] [--gateway-port P] [--console-port P]`: creates the ledger and applies the
migrations it lacks, installs the console's dependencies and builds it when needed (a build is made for one gateway address and redone
for another), starts the gateway then the console in their own process groups, waits until each answers, runs until Ctrl-C and stops
both; if one dies, it stops the other and exits 1. Their logs are in `runtime/logs/`. The gateway or the console alone:
`uv run python -m debussy.api.gateway.app`, `cd console && pnpm dev`.

`tell` is one act: **started** (new name, needs `--create`, `--cwd`, `--model` or `--thread`), **resumed**, **queued** (a run is going:
read by the next run, in one batch), **held** (capacity: kept, the pass delivers it). A hard gate (PAUSE = `operating/PAUSE`, closed
session) exits 3; a rejected request exits 2. `stop` kills the live run and leaves the session resumable; with `--reason` it also
closes it and frees its name. Text is the words after the options, or `--prompt-file`. State lives in `runtime/` (`sessions.sqlite`,
`logs/`); see `src/debussy/repository/settings.py` for the `DEBUSSY_*` environment. The console reads `CONSOLE_CORE_URL` at build time.

## Tests

```bash
cd core && uv run pytest                                          # domain, store, runner, service, CLI, gateway
cd core/console && pnpm test && pnpm exec nuxt typecheck           # the console's logic, its types
cd core/console && pnpm e2e                                       # `debussy start`, then the console in a browser, with a fake claude
```
