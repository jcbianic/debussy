# Debussy

Debussy lets one person get a lot of work done by Claude Code agents without losing control of it.

## Why

One person has a few hours a day to review and a limited budget of tokens, but a lot to build. Agents can do the work alone; what
they cannot do is decide what matters. Left to run freely they drift, spend, and bury the person in output; held on a short leash
they save no time.

Debussy is the layer in between. The agents work on their own, in small steps that can be reviewed one by one. The person is asked
only the questions that need them, and every decision stays theirs. The measure of success is attention spared: more work done and
reviewed, in the hours and the budget there are.

That is why the engine stays small and knows no workflow: what a step means, who may do what, when the person must decide, belongs to
the people who use it, written as data they can change. The engine provides what that needs: sessions that agents run in, and
a way to see them, talk to them and stop them.

## This branch

**`v5`** is the clean base the project is rebuilt on, brick by brick: first the session, then the card, then the board.

> **All work starts from `v5`**, not from `main`: branch off `v5`, open the pull request against `v5`. `main` still holds the
> previous engine (the tick, the cards, the v2 console) and a first session module (PR #130, ADR 0011–0013); neither is carried
> over as it is.

## What is here

| | |
|---|---|
| `core/` | Debussy: one domain so far, **Session**, with three layers: the CLI (`debussy`), the gateway (HTTP) and the console (Nuxt). Start with [`core/README.md`](core/README.md). |
| `extensions/` | The intent of the three extensions (voice, vpn, schedule) and the template for a new one (intent sheet and code skeleton). No extension code yet. |
| `instance/` | One folder per instance (`guildery` for Inklyne, `mauricio` for Libon Tempo), a README each: what an instance is, and what it holds, is being redefined. `instance/*/data/` and `clones/` are never versioned. |
| `docs/` | The glossary, the ADRs, and the design notes that rethink sessions, cards and the engine (below). |

## The session domain

A **session** is a Claude Code session: an **id**, a **name** (what callers use), an **owner** (who created it: the director,
another session, the engine), a **thread** (*fil*: the line of work it belongs to), a folder, a model, a cost. Each time it is told
something it runs once more: a **run**. `tell` is the one act that starts, resumes, queues or holds, as the session's state asks.

```bash
cd core && uv sync
uv run debussy start                   # everything: ledger and migrations, gateway :3151, console :3150 (Ctrl-C stops it)
uv run debussy session tell --name demo --create --cwd . --thread fil-1 "bonjour"
uv run debussy session list            # the open sessions; -a for the closed ones too
```

`debussy start` creates the ledger and applies its migrations, installs and builds the console when needed, starts the gateway and
the console, waits until both answer, and stops them together. `--dev` runs the console with hot reload, `--init-only` stops after the
ledger, `--no-console` runs the gateway alone.

The console has one page, **Sessions**: the index of every session (id, owner, thread, folder, model, cost, start; search and
filters), a form to create one, and a detail page to read the exchange, send a message, stop the run or close the session.

## Tests

Every piece has tests; run them before pushing.

```bash
cd core && uv run pytest                                       # domain, ledger, runner, service, CLI, gateway
cd core/console && pnpm test && pnpm exec nuxt typecheck       # the console's logic and types
cd core/console && pnpm e2e                                   # `debussy start`, then the console in a browser, with a fake claude
```

## Reading the design

- [`docs/GLOSSARY.md`](docs/GLOSSARY.md): the words (session, run, card, thread, owner…). The source of the vocabulary.
- [`docs/adr/`](docs/adr/): decisions. **0011** the `debussy` CLI, **0012** the session ledger, **0013** the session module.
- [`docs/operating/session-module.md`](docs/operating/session-module.md) and [`architecture.md`](docs/operating/architecture.md):
  the design notes that rethink sessions, cards and the layers. They describe the former engine and what it should become; read
  them for the concepts, and check the code in `core/` for what exists.
- `instance/guildery/departments/ops/` on `main`: studies on the card's life cycle and the swimlanes.
- [`AGENTS.md`](AGENTS.md): how to work on this repository (agents and people).
