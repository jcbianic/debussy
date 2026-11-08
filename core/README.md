# core (v5): Debussy, brick by brick

Debussy's v5 base starts again from one brick, **Session**, served by a CLI and a gateway and shown in a console. Everything else
returns brick by brick. Design taken from PR 130 (ADR 0011–0013), session code only, with the roles, boards, pace and
cloud left out; the CLI's grammar follows the one that landed on `main` (`--name`/`--id`, `whoami`, `-a`, `--wait`).

    domain/    `debussy`: the bricks and their kernel, no CLI and no HTTP
      src/debussy/kernel/      caller, errors (DomainError: not found | invalid | refused), clock, sqlite (Ledger), settings
      src/debussy/session/     the Session brick: model, gates (pure) · store, runner, fake (adapters) · service (`Sessions`) · views · `wire`
      src/debussy/schema.py    the one ledger (runtime/debussy.sqlite): its migrations, in order, across bricks
      src/debussy/build.py     the composition root: opens the ledger, calls each brick's `wire`; `Debussy`, `init_ledger`
    cli/       `debussy-cli`: `debussy session tell|show|list|stop|archive|sweep`, `debussy whoami`, `debussy start` (identifiers are options: --name/--id)
    gateway/   `debussy-gateway`: FastAPI, 127.0.0.1:3151, a router per brick, a background pass every 2 s
    console/   Nuxt 4 + Nuxt UI, the V2's skins, sidebar and header: the shell in app/, a layer per brick in layers/ (layers/session: Sessions)
    tests/     the architecture (every brick whole and under the import contracts), the extensions' template; each package has its own tests/ (FakeAgent, SQLite on :memory:)

A **brick** is a part of the domain with its words, rules and tables in the one ledger: Session today, Card and Board next. It lives in four places,
always the same (`domain/src/debussy/<brick>/`, `cli/…/<brick>.py`, `gateway/…/<brick>.py`, `console/layers/<brick>/`); ADR 0014
(`docs/adr/0014-core-bricks-and-edges.md`) says why and how to add one. A session has an **id**, a **name**, an **owner** (who it works
for, fixed at creation: the director, a session, a card, a board, or `external`), a **requester** (who asked for it), a **role** (free
text until the Agent brick), a **thread** (fil, free text), a folder, a model, an effort, a cost, and its runs.

## Run

```bash
cd core && uv sync
uv run debussy start                                     # ledger + migrations, gateway :3151, console :3150; Ctrl-C stops all
uv run debussy session tell --name demo --create --cwd . --thread fil-1 [--role reviewer] [--owner card:12] "bonjour"
uv run debussy session show --name demo --wait 60 --steps 5
uv run debussy session list [--owner card:12] [--role reviewer] [--thread fil-1] [-a]
uv run debussy session stop --name demo [--reason "fausse piste"]
uv run debussy session archive --name demo [--reason "fini"]
```

`debussy start [--dev] [--build] [--no-console] [--init-only] [--gateway-port P] [--console-port P]`: creates the ledger and
applies the migrations it lacks, installs the console's dependencies and builds it when needed (a build is made for one gateway address and redone
for another), starts the gateway then the console in their own process groups, waits until each answers, runs until Ctrl-C and stops
both; if one dies, it stops the other and exits 1. Their logs are in `runtime/logs/`. The gateway or the console alone:
`uv run python -m debussy_gateway.app`, `cd console && pnpm dev`.

`tell` is one act: **started** (new name, needs `--create` or a start option), **resumed**, **queued** (a run is going: read by the next
run, in one batch), **held** (capacity: kept, the pass delivers it). A hard gate (PAUSE = `operating/PAUSE`) exits 3; a rejected request
exits 2. `stop` interrupts the live run and keeps the reason on it; the session stays. `archive` takes it out of the default lists and
frees its name; a message to it still wakes it. Text is the words after the options, or `--prompt-file`. State lives in `runtime/`
(`debussy.sqlite`, `logs/`); the environment is read by `domain/src/debussy/kernel/settings.py` (home, runtime), by the brick's `wire`
(`debussy.session`: `DEBUSSY_CLAUDE`, `DEBUSSY_MODEL`, `DEBUSSY_CAP`…) and by `debussy start` (the ports). The console reads
`CONSOLE_CORE_URL` at build time.

## Tests

```bash
cd core && uv run ruff check && uv run ruff format --check        # lint and format
cd core && uv run lint-imports && uv run mypy                     # who may import whom (contracts in pyproject.toml), the types
cd core && uv run pytest --cov                                    # the bricks, the kernel, the CLI, the gateway, the architecture; lines and branches, 95 % floor
cd core/console && pnpm lint                                      # ESLint + stylelint: the console's rules (presenters, no CSS in .vue, layers, tokens)
cd core/console && pnpm test && pnpm exec nuxt typecheck           # the console's logic, its lint rules' own tests, its types
cd core/console && pnpm e2e                                       # `debussy start --build`, then the console in a browser, with a fake claude
```
