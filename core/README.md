# core: Debussy, brick by brick

Debussy is a **domain** made of **bricks**, served by three **edges**. A brick is a part of the domain with its own words, rules and
tables in the one ledger: Session, Board and Card. The edges are the CLI, the gateway and the console. They parse, call a
brick and show what it returns; they hold no rule. How to run Debussy and its checks: the [root README](../README.md).

    domain/      `debussy`: the bricks and their kernel, no CLI and no HTTP
      debussy/kernel/      caller, errors (DomainError: not found | invalid | refused), clock, sqlite (Ledger), settings (home, instance, runtime, PAUSE, env), instance (debussy.toml)
      debussy/session/     the Session brick: model, barriers, tree, trace (pure) · store, runner + local + _supervise, workspace, fake (adapters) · service (`Sessions`) · views · `wire`
      debussy/board/       the Board brick: model (pure: the grammar of boards/<id>.toml, the entry rules) · store, files · service (`Boards`) · views · `wire`
      debussy/card/        the Card brick: model (pure) · store · service (`Cards`, asking its board) · views · `wire`
      debussy/schema.py    the one ledger (runtime/debussy.sqlite): its migrations, in order, across bricks
      debussy/build.py     the composition root: opens the ledger, calls each brick's `wire`; `Debussy`, `init_ledger`
    cli/         `debussy-cli` (its wheel carries the console's sources, for an installed Debussy): `debussy start|stop|update [check|apply]|test`, `debussy instance show`, `debussy session tell|show|trace|tree|annotate|list|stop|archive|sweep`, `debussy board create|check|show|list|edit|tell|sync`, `debussy card create|show|list|state|delete`, `debussy whoami`
    gateway/     `debussy-gateway`: FastAPI on 127.0.0.1:3151, a router per brick, the engine's pass every 2 s
    console/     Nuxt 4 + Nuxt UI: the shell in app/ (layout, sidebar, header, base components, all the CSS, the gateway's types generated
                 from its OpenAPI), a layer per brick in layers/
    tests/       the architecture (every brick whole and under the import contracts) and the extensions' template

The three Python packages form one uv workspace (`pyproject.toml`). Each package keeps its tests beside it (`domain/tests`, …), run
on a fake agent and an in-memory ledger. `uv run pytest --cov` runs them all, with the extensions' tests, and fails under 95 % of
lines and branches covered. A brick wires its own adapters (`wire(ledger, settings)`, reading its `DEBUSSY_*` variables from the
environment); the ports are `debussy start`'s: an option, `DEBUSSY_GATEWAY_PORT` and `DEBUSSY_CONSOLE_PORT`, then the instance's `[ports]` (`debussy.toml`), then 3151 and 3150.

A brick lives in four places, always the same: `domain/debussy/<brick>/`, `cli/debussy_cli/<brick>.py`,
`gateway/debussy_gateway/<brick>.py` and `console/layers/<brick>/`. Its name also goes in the import contracts
(`[tool.importlinter]` in `pyproject.toml`). [ADR 0014](../docs/adr/0014-core-bricks-and-edges.md) says why, and gives the steps
to add one. `tests/test_architecture.py` checks that every brick is whole.

The gateway or the console alone, without `debussy start`: `uv run python -m debussy_gateway.app`, or `cd console && pnpm dev`. The
console reads the gateway's address (`NUXT_CORE_URL`, 3151 by default) when it runs.
