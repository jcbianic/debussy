# Debussy

Debussy runs Claude Code sessions, shows them, and lets you talk to them. This branch, **`v5`**, is the clean base the project is
rebuilt on, brick by brick.

> **All work starts from `v5`**, not from `main`: branch off `v5`, open the pull request against `v5`. `main` still holds the
> previous engine (the tick, the cards, the v2 console) and a first session module (PR #130, ADR 0011–0013); neither is carried
> over as it is.

## What is here

| | |
|---|---|
| `core/` | Debussy: one domain so far, **Session**, with three layers: the CLI (`debussy`), the gateway (HTTP) and the console (Nuxt). Start with [`core/README.md`](core/README.md). |
| `extensions/` | `voice`, `vpn`, `schedule`: kept as they were, not yet rebuilt on the new core. |
| `instance/` | One instance's configuration (`instance/<id>/`): its norms, departments, constitution. `instance/*/data/` and `clones/` are never versioned. |
| `docs/` | The glossary, the ADRs, and the design notes that rethink sessions, cards and the engine (below). |

## The session domain

A **session** is a Claude Code session: an **id**, a **name** (what callers use), an **owner** (who created it: the director,
another session, the engine), a **thread** (*fil*: the line of work it belongs to), a folder, a model, a cost. Each time it is told
something it runs once more: a **run**. `tell` is the one act that starts, resumes, queues or holds, as the session's state asks.

```bash
cd core && uv sync
uv run debussy session tell --name demo --create --cwd . --thread fil-1 "bonjour"
uv run debussy session list            # the open sessions; -a for the closed ones too
uv run python -m debussy.api.gateway.app          # the gateway, 127.0.0.1:3151
cd console && pnpm install && pnpm dev            # the console, :3150
```

The console has one page, **Sessions**: the index of every session (id, owner, thread, folder, model, cost, start; search and
filters), a form to create one, and a detail page to read the exchange, send a message, stop the run or close the session.

## Tests

Every piece has tests; run them before pushing.

```bash
cd core && uv run pytest                                       # domain, ledger, runner, service, CLI, gateway
cd core/console && pnpm test && pnpm exec nuxt typecheck       # the console's logic and types
cd core/console && pnpm build && pnpm e2e                      # the console in a browser, over the real gateway and a fake claude
```

## Reading the design

- [`docs/GLOSSARY.md`](docs/GLOSSARY.md): the words (session, run, card, thread, owner…). The source of the vocabulary.
- [`docs/adr/`](docs/adr/): decisions. **0011** the `debussy` CLI, **0012** the session ledger, **0013** the session module.
- [`docs/operating/session-module.md`](docs/operating/session-module.md) and [`architecture.md`](docs/operating/architecture.md):
  the design notes that rethink sessions, cards and the layers. They describe the former engine and what it should become; read
  them for the concepts, and check the code in `core/` for what exists.
- [`instance/guildery/departments/ops/`](instance/guildery/departments/ops/): studies on the card's life cycle and the swimlanes.
- [`AGENTS.md`](AGENTS.md): how to work on this repository (agents and people).
