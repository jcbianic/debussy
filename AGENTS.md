# Working on Debussy

**Work starts from the `v5` branch.** `v5` is the clean base the project is rebuilt on, brick by brick; `main` holds the previous
engine and is not the starting point. Branch off `v5` for each task, commit there, open the pull request against `v5`.

## What the repository is

`core/` is Debussy; `extensions/` holds only the intent of each extension and the template for a new one, with its code skeleton (no extension code yet; the core's `pytest` also runs `extensions/*/tests`); `instance/` is kept as it was; `docs/` is the glossary, the ADRs and the design notes.
`core/` has **three layers and nothing else**: the CLI, the gateway, the console. Today it serves one domain, **Session**.

    core/src/debussy/domain/       pure rules: session.py (words, roll-up), session_gates.py (admit: Go | Held | Refused)
    core/src/debussy/repository/   session_store.py (SQLite ledger), agent_runner.py (Claude Code), agent_fake.py, settings.py
    core/src/debussy/service/      sessions.py (tell, get, list, stop, sweep), session_ops.py (pydantic), build.py
    core/src/debussy/service/stack.py  what `debussy start` runs together: gateway and console, prepared, supervised, stopped as one
    core/src/debussy/api/cli/      `debussy`, a typer CLI: noun-verb, identifiers are options (`--name`); `debussy start` runs everything
    core/src/debussy/api/gateway/  the FastAPI gateway the console relays
    core/console/                  the Nuxt console: the v2's skins (chosen in the header), sidebar and header; one page, Sessions; components/{app,base,session}/
    core/tests/                    pytest; console tests in core/console/app/**/*.test.ts and core/console/e2e/

The CLI and the gateway are thin: they parse and print; the acts and the reads are `Sessions`'s (`service/sessions.py`). The console
holds no rule: it relays the gateway.

## Rules

- **Debussy only.** The package, the commands, the environment variables (`DEBUSSY_*`), the UI and the docs of `core/` name Debussy and
  nothing else. `guildery` survives only as an *instance* name (`instance/guildery/`), never in `core/`.
- **Tests for everything.** A change to the domain, the ledger, the runner, the service, the CLI, the gateway or the console comes with
  its tests, in the layer where it lives. Write the test first when you can (`/tdd`).
- **No CSS in the console's components.** No `<style>` block and no utility class in a `.vue` file: the look lives in `core/console/app/assets/css/` (`theme/` for the skins, `components/` for the classes the components use). A skin is one file in `theme/skins/` plus its entry in `app/utils/skins.ts`; a session is shown only through the `components/session/` components.
- **Exit codes** of the CLI: 0 done (a held message too), 1 not found or not allowed to start, 2 invalid, 3 refused by a hard gate.
- **The ledger changes by migration**: a new schema version is a new entry in `MIGRATIONS` (`repository/session_store.py`), never an edit of
  an old one. `debussy start` applies what is missing.
- **A session's sender is derived, never claimed**: the console is the director; inside a session (`DEBUSSY_SESSION_ID`) it is that
  session. A message to a running session is queued and read by its next run.
- **One commit message line per change**: what changed and why.

## Check before you push

```bash
cd core && uv run pytest
cd core/console && pnpm test && pnpm exec nuxt typecheck && pnpm e2e
```

`pnpm e2e` needs `uv sync` and `pnpm install`; it runs `debussy start` (so the start command is tested too, build included) with a fake
`claude` (`console/e2e/fake-claude.py`) and a real browser. To run Debussy by hand: `cd core && uv run debussy start`. To stop a test run, kill its PID; never `pkill -f` on a pattern other runs share.

## Where the design is

`docs/GLOSSARY.md` (the words), `docs/adr/` (0011 the CLI, 0012 the ledger, 0013 the session module), `docs/operating/session-module.md`
and `docs/operating/architecture.md` (the notes that rethink sessions, cards and the layers: they describe the former engine and its
intended shape; the code in `core/` is what exists). The card's life cycle and the swimlanes are in `instance/guildery/departments/ops/`.

## Agent skills

### Issue tracker

Issues are tracked in GitHub Issues of `jcbianic/guildery`, via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default triage labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `docs/GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
