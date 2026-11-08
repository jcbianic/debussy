# core (v5): the session domain

The v5 base starts again from one domain, **Session**, served by a CLI and a gateway and shown in a console. Everything else
returns brick by brick. Design taken from PR 130 (ADR 0011–0013), session code only, with the engine's roles, boards, pace and
cloud left out.

    src/debussy/domain/       session.py (words, roll-up), session_gates.py (admit: Go | Held | Refused)
    src/debussy/repository/   session_store.py (SQLite ledger), agent_runner.py (ClaudeLocal), agent_fake.py, settings.py
    src/debussy/service/      sessions.py (tell, get, list, stop, sweep), session_ops.py (pydantic), build.py
    src/debussy/api/cli/      `debussy session tell|show|list|stop|sweep`
    src/debussy/api/gateway/  FastAPI app, 127.0.0.1:3151, with a background pass every 2 s
    console/                  Nuxt 4 + Nuxt UI, the V2's skins, sidebar and header; one page, Sessions
    tests/                    pytest (FakeAgent, SQLite on :memory:)

## Run

```bash
cd core && uv sync && uv run pytest                      # tests
uv run debussy session tell demo "bonjour" --cwd . --create
uv run python -m debussy.api.gateway.app                 # gateway on :3151
cd console && pnpm install && pnpm dev                   # console on :3150, /api/** relayed to the gateway
```

`tell` is one act: **started** (new name, needs `--create`/`--cwd`/`--model`), **resumed**, **queued** (a run is going: read by the
next run, in one batch), **held** (capacity: kept, the pass delivers it). A hard gate (PAUSE = `operating/PAUSE`, closed session)
exits 3. State lives in `runtime/` (`sessions.sqlite`, `logs/`). See `src/debussy/repository/settings.py` for the environment.
The console reads `CONSOLE_CORE_URL` at build time for the gateway's address.
