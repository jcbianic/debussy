# core (v5): the session domain

Debussy's v5 base starts again from one domain, **Session**, served by a CLI and a gateway and shown in a console. Everything else
returns brick by brick. Design taken from PR 130 (ADR 0011–0013), session code only, with the roles, boards, pace and
cloud left out.

    src/debussy/domain/       session.py (words, roll-up), session_gates.py (admit: Go | Held | Refused)
    src/debussy/repository/   session_store.py (SQLite ledger), agent_runner.py (ClaudeLocal), agent_fake.py, settings.py
    src/debussy/service/      sessions.py (tell, get, list, stop, sweep), session_ops.py (pydantic), build.py
    src/debussy/api/cli/      `debussy session tell|show|list|stop|sweep`
    src/debussy/api/gateway/  FastAPI app, 127.0.0.1:3151, with a background pass every 2 s
    console/                  Nuxt 4 + Nuxt UI, the V2's skins, sidebar and header; one page, Sessions
    tests/                    pytest (FakeAgent, SQLite on :memory:); console/app/utils/*.test.ts; console/e2e/ (browser)

Three layers: the CLI, the gateway, the console. A session has an **id**, a **name**, an **owner** (who created it: the director,
another session, the engine), a **thread** (fil, free text), a folder, a model, a cost, and its runs.

## Run

```bash
cd core && uv sync && uv run pytest                      # tests of the CLI, the gateway and everything under them
uv run debussy session tell demo "bonjour" --cwd . --create --thread fil-1
uv run debussy session list [--thread fil-1] [--all]
uv run python -m debussy.api.gateway.app                 # gateway on :3151
cd console && pnpm install && pnpm dev                   # console on :3150, /api/** relayed to the gateway
```

`tell` is one act: **started** (new name, needs `--create`/`--cwd`/`--model`), **resumed**, **queued** (a run is going: read by the
next run, in one batch), **held** (capacity: kept, the pass delivers it). A hard gate (PAUSE = `operating/PAUSE`, closed session)
exits 3. State lives in `runtime/` (`sessions.sqlite`, `logs/`). See `src/debussy/repository/settings.py` for the environment.
The console reads `CONSOLE_CORE_URL` at build time for the gateway's address.

## Tests

```bash
cd core && uv run pytest                                          # domain, store, runner, service, CLI, gateway
cd core/console && pnpm test && pnpm exec nuxt typecheck           # the console's logic, its types
cd core/console && pnpm build && pnpm e2e                          # the console in a browser, over the real gateway and a fake claude
```
