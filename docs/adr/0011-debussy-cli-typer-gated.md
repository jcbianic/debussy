# ADR 0011 — `debussy`: one typer CLI, noun-verb grammar, permissions per role and context

Date: 2026-11-07
Status: Proposed
Deciders: Director
Amends: ADR 0009 (the control plane's `bin/guildery`, D26) — the command is renamed and regrammared; its exit codes stay.

## Context
- `bin/guildery` is the session control plane and the agents' door to a card's journal
  (`guildery card <id> frame|ask|say|…`). It is ~730 lines of hand-dispatched argparse
  (`core/src/guildery/api/cli/guildery.py`) and its name collides with the **instance**
  (`instance/guildery/`, `GUILDERY_HOME`): the tool and the thing it serves share a word.
- What an agent may do is decided in three unrelated places: the agent's `tools:` line
  (`.claude/agents/*.md`), guards inside `CardJournal` / `Sessions` (`CardRefused`, `NO_IMPROVE`), and
  the caller's role (`switches.caller_role`). Nothing says, in one place, « the card-po may read a
  card's state and nothing else ».
- The « no dependency » rule (`core/pyproject.toml`, `bin/lib/pyrun` running without a venv) was a
  start-up optimisation, not a principle. The Director lifts it for this CLI.
- A CLI only restricts an agent if the agent cannot go around it. An agent holding free `Bash` can edit
  the journal files directly, whatever the CLI refuses.

## Decision
**D1. The CLI is named `debussy`.** `guildery` remains the name of the instance only (`instance/guildery/`, `GUILDERY_HOME`, the
collective); it is neither a command nor a Python package any more. `guildery` is no longer a command: `bin/guildery` is removed, with no forwarding shim.
`bin/debussy` is the entry point, and the prompts, skills, agents and docs that name the old command are
rewritten in the same landing, so no agent is left calling a command that does not exist.

**D1b. The Python package is renamed `debussy`**: `core/src/guildery/` → `core/src/debussy/`
(`debussy.domain`, `debussy.service`, `debussy.api.cli`), `[project] name = "debussy"`, every import,
`bin/lib/pyrun`, the tests and the docs that cite module paths. A `git mv` keeps the history. No alias
package stays behind: a leftover `guildery` import fails the grep test of D1.

**D2. It is built with typer.** First runtime dependency of the engine, pinned and locked in
`core/pyproject.toml`. `bin/lib/pyrun` moves to a locked environment (`uv run`, or a venv under
`runtime/`). Imports stay lazy per sub-app so a command pays only for its own domain; `typer-slim`
(no rich) unless rich output is wanted.

**D3. Grammar: `debussy <noun> <verb> [--option value]`**, one `typer.Typer()` per noun mounted on the
root app: `debussy card state read --id X`, `debussy card say --id X …`, `debussy session ps`,
`debussy supervise scan`. Identifiers are options (`--id`), not positionals, so verbs compose and
policy patterns stay prefix-matchable. The old `card <id> <verb>` form is dropped with the old command.

**D4. Exit codes are unchanged** (0 done, 1 not found, 2 invalid, 3 refused, 4 unavailable/busy). Typer's
usage errors already exit 2; domain refusals (`CardRefused`, `FlowRefused`, `SessionError`) are mapped to
3/1/4 in one place at the root, not per command.

**D5. Every command is gated, declared on the command.** A decorator states what the command is:
`@gated(access="read"|"write", scope="card"|"none"|…)`. A root callback, before any handler runs,
resolves the caller (D6) and asks the policy (D7). No decorator, no registration: an ungated command
fails the test suite.

**D6. The caller's identity is declared, not proven (ADR 0012 D5).** The spawner sets `GUILDERY_SESSION_ID` for every session
it starts; `debussy` reads it, finds the session in the ledger and passes the resulting caller (session, role, kind) to the
service. It is not an argument of a verb. The engine declares itself by name; a call with no declaration is the principal
`unknown`, which the policy treats like any role. **The Director does not use this CLI** (he works through the console), so
no role is unrestricted. Identity serves traceability and the policy's lookup; the confinement of tools (D10) is what bounds an agent.

**D7. The policy is data**, `core/etc/permissions.json` (overridable per instance in
`instance/<id>/operating/`), beside `model-policy.json`:
`role → [{ "allow": "card state read", "when": { "card": "own" } }, …]`, deny by default. `when`
narrows by context (e.g. `card: own`: only the card the session was spawned for; `phase: [...]`). The
policy answers `permit | refuse(reason)`; a refusal is exit 3 with the reason on stderr.

**D8. `--help` shows only what the caller may do.** The command tree is filtered by the policy for the
caller, so an agent sees a short, accurate surface. `debussy permissions [--role R]` prints the effective
policy (read-only).

**D9. The tool allowlists are generated from the same policy.** A command (`debussy permissions
allowlist --role R`) emits the `Bash(debussy …:*)` patterns for an agent's `tools:` / `--tools`, and a
test fails when an agent file drifts from it. The CLI is the enforcement point; the allowlist keeps
the two from disagreeing.

**D10. Agents' Bash is limited to `debussy …`** (plus read-only file tools). This is what makes D5–D9
real. Roles that need other shell commands (builders, the implementer in its worktree) keep them, and
the policy is then a guard rail for the journal and control-plane verbs, not a sandbox; the ADR does not
claim more for them.

**D11. Layout: one core, two thin entry points.** After the rename, `core/src/debussy/` holds
`domain/` (pure rules and frozen dataclasses: `Session`, cards, limits), `service/` (the use cases:
`Sessions`, `CardJournal`…), `repository/` (the ports and their adapters: files, git, `gh`, `claude`), and
two **entry layers**: `cli/` (typer: `app.py` is the root, one module per noun: `agent.py`, `card.py`…) and
`gateway/` (FastAPI: `app.py`, one router per resource, `access.py`, the HTTP admission now in `api/`).
`api/` disappears: the name said « entry point » and now collides with the HTTP API.
- `cli` and `gateway` import `service` and `domain`, never `repository` (the gateway's existing ratchet
  stays), never a private `_` module of a service, and never each other.
- What both need is already shared where it belongs: the rules and the types in `domain`, the behaviour in
  `service`. Each entry maps them at its own edge (typer options in, text or JSON out; FastAPI
  request and response models). No third « schemas » layer until a mapping is really written twice.
- `gateway/` brings fastapi and uvicorn: they become an optional group of the one `core/pyproject.toml`
  (`uv sync --group gateway`) and one lock, in place of `core/console2/gateway/pyproject.toml`. The Nuxt
  front stays in `core/console2/`. Moving the gateway into the package is its own landing, after the rename.
- `test_architecture` learns the two entry layers (today it names `api` and treats the gateway as a caller of
  the package from outside); `layers.json` is unchanged (`core/` is engine).

**D12. Operations are typed once, in `service`, with pydantic.** Each verb takes a request model
(`service/agent_ops.py`: `Tell`, frozen, `extra="forbid"`), written once and validated once; the response is
the service's own result. `domain` stays stdlib-only. Typer does not take a pydantic model as a parameter
(`Type not yet supported`, checked on 0.28) and does not depend on pydantic: each verb declares its options and
builds the request (`Tell(id=id, message=...)`); the `ValidationError` becomes exit 2 and one line per fault, in
one place (`main()`). A JSON body, for the gateway or a `--json` escape hatch for complex payloads, is the same
model (`Tell.model_validate_json`). The verbs stay options, not JSON: simple verbs are less error-prone for an
agent that way, and each option can be allowed on its own.
Today's gateway is read-only and its pydantic models (`models.py`) are the front's contract views; its writes go
through `bin/guildery <verb>` as a subprocess (e.g. `commands._tell`), which keeps a supervisor's guards. So the
sharing starts at the CLI and the service; letting the gateway call the operations in-process is a separate
decision, taken with those guards in mind.

**Naming note (ADR 0012).** The first group built, `debussy agent …`, is renamed `debussy session …`: « session »
is a Claude Code session, « agent » names no group. The verbs, requests and tests carry over unchanged.

## Consequences
- One place states what each role may do in each context; adding a verb forces a policy decision.
- Help, completion and option validation come from typer; ~730 lines of manual dispatch go away
  (migrated noun by noun, not at once).
- The package rename is mechanical but wide (~400 Python files import `guildery.*`); it lands in the same
  change as the command rename, so `main` never holds two names.
- The rename touches ~90 references in ~28 files (prompts, `card-journal` skill, agents, `docs/`) and
  lands at once, a grep test failing on any remaining `guildery <verb>` invocation. Cards in flight
  when it lands are resumed with the new prompts; the Director picks a quiet moment.
- A dependency and a locked environment enter the engine: `bin/land`'s checks and `bin/test` must run
  inside it, and a fresh host needs `uv sync` (`bin/doctor` checks it).
- Start-up rises by typer/click's import (to be measured in the spike; budget stated before migrating).
- Agent files change: `Bash(debussy card state read:*)`-style patterns replace both « no Bash » and
  free `Bash` where only the journal is needed.

## Open questions (for the Director)
(Settled: the Director is not a caller of `debussy`, so no `--yes` and no unrestricted role.)
1. Do per-instance overrides of the policy add rules only, or may they loosen the engine's? (Proposed: add only.)

## Plan
1. **Foundation (done in the spike; first typed operation `agent.tell`, D12):** typer as a locked dependency (`uv sync` → `core/.venv`, which
   `bin/lib/python312` prefers), `bin/debussy`, and the first group, `debussy agent spawn|ps|tell|logs|stop|wait`
   over `Sessions`. **No permission yet**: D5–D9 (the gate, the policy, the generated allowlists) are a later
   step, once the grammar has settled. Identity is still read as today (`caller_role`) and unused by `debussy`.
2. Migrate the other nouns (`card`, `supervise`, `incidents`, `postmortems`); the replay words of a queued spawn
   are still `bin/guildery spawn`'s until `bin/spawn-drain` speaks debussy.
3. Rename in one landing: `bin/guildery` → removed, package `guildery` → `debussy`, prompts / skills / agents / docs,
   the grep test. Verbs not yet ported to typer are mounted as-is under their noun until migrated.
4. Move the gateway into the package (D11), one lock, `api/` removed.
5. The gate and the policy (D5–D9).
