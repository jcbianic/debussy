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

## Run it

Debussy needs Python 3.14 with [uv](https://docs.astral.sh/uv/), Node 22 with pnpm, and Claude Code (`claude`) on the machine. Every
command runs from `core/`:

```bash
cd core && uv sync          # once: the three Python packages and the `debussy` command
```

```bash
uv run debussy start        # everything, for an instance: the ledger and its migrations, the gateway :3151, the console :3150 (an instance moves them in its `debussy.toml`, `[ports]`)
```

```bash
uv run debussy stop         # from another terminal: stops what `start` started, as Ctrl-C does
```

```bash
uv run debussy update check # the versions of Debussy published above the one that runs (the gateway checks on its own: a pill in the console's header)
```

```bash
uv run debussy update       # = update apply: git pull, uv sync, then the console; while Debussy runs, its start does it and restarts on the new code
```

```bash
uv run debussy test         # every check to pass before pushing: lint, imports, types, tests, the console's, end to end
```

`debussy start` runs until Ctrl-C or `debussy stop`. It installs and builds the console the first time, and again when the gateway's
address changes. A second `start` is refused while one is up. If the gateway or the console dies, `start` stops the other and exits 1.
Their logs are in `runtime/logs/`. Options: `--dev` (the console with hot reload), `--build` (rebuild the console), `--no-console`
(the gateway alone), `--init-only` (the ledger, then stop), `--gateway-port`, `--console-port`.

### The console's door

The gateway answers the Director alone (ADR 0027): the console asks who you are, and opens for a day; then it asks again, and takes
you back to the page you were on. Run the commands below where you run `debussy start` (the instance's folder), on a terminal.

- **The first time**, `debussy start` prints the console's link with the Director's key in it
  (`the console asks the Director's key for a day: http://127.0.0.1:3150/login#…`): open it, and the console opens.
- **Set your login**, a name and a password, which the console asks from then on in place of the key (your browser may remember
  them). The password is asked twice, hidden; it is kept hashed. It takes effect at once, with no restart:

```bash
uv run debussy director password --name <your name>
```

- **Reset it**, when you forgot the password or want another one: run the same command again. It replaces the login without asking
  the former one; the browsers already open stay open until their day ends.
- **Go back to the key**, with no login: delete `<runtime>/director.login`. The key opens the door again, and the next `debussy start`
  prints its link.
- **Close every open console**, a browser you no longer trust for instance: delete `<runtime>/director.key` and restart Debussy
  (`debussy stop`, then `debussy start`). A new key is made, and every session the former one signed is over.

`<runtime>` is the instance's state, `~/.local/state/debussy/<id>/`: `debussy start` names it on its `ledger …/debussy.sqlite` line.
The command is refused off a terminal (exit 3), so a session cannot set the password by mistake. The key and the login make it harder
for an agent to speak to the gateway as you, never impossible: a session runs as your user, and can read the files above.

### For an instance

`debussy start` runs for an instance, found by `DEBUSSY_INSTANCE` or a `debussy.toml` from the working folder up. Where there is
none, it offers on a terminal to create one in that folder: its name and its **Product**, the repository it moves forward
(`owner/name`). In a folder that already holds files the answer it assumes is no, and a git repository is made only in a new or
empty folder, or when you say yes. Its first line says which Debussy runs, for which instance. The same, without starting: `debussy instance init [--name N] [--product OWNER/NAME] [--folder D]`. Debussy's
checkout holds no instance. To work on Debussy, give it a **dev instance**: an instance that runs Debussy from your checkout, so a
`git pull` there updates it, with no tag (its Product is Debussy itself, or whatever you work on):

```bash
mkdir ../debussy-dev && cd ../debussy-dev && uv run --project ../debussy/core debussy instance init --dev --name "Debussy dev" --product jcbianic/debussy
```

```bash
uv sync && uv run debussy start      # in ../debussy-dev: the checkout's code, its console rebuilt whenever its sources change
```

An instance is a repository of its own (ADR 0015): its `debussy.toml`, and Debussy as a dependency pinned to a version, which
`instance init` writes in its `pyproject.toml`. Debussy is
then installed, not checked out: `debussy start` lays the console's sources (they come in the `debussy-cli` wheel) out in the
instance's state, `~/.local/state/debussy/<id>/console`, and installs and builds them there, once per version of Debussy.

```toml
# <the instance's repository>/pyproject.toml
[project]
name = "mauricio"
version = "0.1.0"
requires-python = ">=3.14"
dependencies = ["debussy-cli"]

[tool.uv]
package = false

[tool.uv.sources]
debussy-cli = { git = "https://github.com/jcbianic/debussy", tag = "v0.1.0", subdirectory = "core/cli" }
```

```bash
cd mauricio && uv sync && uv run debussy start
```

`--dev`, `debussy update apply` and `debussy test` need Debussy's checkout and refuse elsewhere.

`debussy update` stops at the first step that fails, for example a pull that is not a fast-forward. While Debussy runs, it asks the
running `debussy start` (as the console's « Mettre à jour Debussy » does): while everything runs, it pulls, syncs and builds the next
console beside the one that serves; then it stops the gateway and the console a second or so, switches to the new console and runs
again on the new code. A failed step stops nothing. The next `start` applies the
ledger's new migrations. `debussy test` runs the checks in order and stops at the first one that fails. Its last check, `pnpm e2e`,
runs `debussy start` (which builds the console when its sources changed) with a fake `claude` and drives the console in a real browser
(Chromium, through Playwright).

## Sessions

A **session** is a Claude Code session. It has an **id**, a **name** (what callers use), an **owner** (who it works for, fixed at
creation: the director, a session, *external*, or something of another brick, kept as an opaque `<kind>:<ref>`), a **requester** (who asked for it), a **role**, a **thread** (*fil*:
the line of work it belongs to), a folder, a model, an effort and a cost. Each time it is told something it runs once more: that is
a **run**.

```bash
uv run debussy session tell --name demo --create --cwd . --thread fil-1 [--role reviewer] [--owner session:lead] "bonjour"
```

```bash
uv run debussy session show --name demo --wait 60 --steps 5
```

```bash
uv run debussy session trace --name demo
```

```bash
uv run debussy session list [--owner session:lead] [--role reviewer] [--thread fil-1] [-a]
```

```bash
uv run debussy session stop --name demo [--reason "wrong track"]
```

```bash
uv run debussy session archive --name demo [--reason "done"]
```

`tell` is the one act. It **starts** a session (a new name needs `--create` or a start option), **resumes** it, **queues** the
message (a run is going: the next run reads it), or **holds** it (no free capacity: the engine delivers it later). `stop` interrupts
the live run and keeps its reason; the session stays, and a message wakes it. `archive` takes it out of the default lists and frees
its name; a message to its id still wakes it. Inside a session (`DEBUSSY_SESSION_ID`), `debussy whoami` says which one it is. Exit
codes: 0 done (a held message too), 1 not found or not allowed to start, 2 invalid, 3 refused by a hard gate (`<runtime>/PAUSE`).

The console shows the same thing in one page, **Sessions**: every session (id, owner, role, thread, folder, model, cost, start) with
search and filters, a form to create one, and a page per session to read the exchange, send a message, stop the run or archive the
session.

## What is here

| | |
|---|---|
| `core/` | Debussy: a domain made of **bricks** (one today, Session; Card and Board next) and the three edges that serve it: the CLI (`debussy`), the gateway (HTTP) and the console (Nuxt). See [`core/README.md`](core/README.md). |
| `extensions/` | The intent of the three planned extensions (voice, vpn, schedule) and the template for a new one. No extension code yet. |
| `instance/` | One folder per instance (`guildery` for Inklyne, `mauricio` for Libon Tempo), a README each: what an instance is, and what it holds, is being redefined. `instance/*/data/` and `clones/` are never versioned. |
| `docs/` | The glossary, the decisions (ADRs) and the design notes. |

## Contributing

**`v5`** is the clean base the project is rebuilt on, brick by brick: first the session, then the card, then the board. Branch off
`v5` and open the pull request against `v5`. `main` holds the previous engine and is not carried over. Run `debussy test` before you
push. [`AGENTS.md`](AGENTS.md) says how to work on the repository, for agents and people.

## Reading the design

- [`docs/GLOSSARY.md`](docs/GLOSSARY.md): the words (brick, ledger, edge, session, run, owner, thread…). The source of the vocabulary.
- [`docs/adr/`](docs/adr/): the decisions. **0011** the `debussy` CLI, **0012** the ledger, **0013** the session module, **0014** the
  layout of `core/` (bricks and edges, and how to add a brick).
- [`docs/operating/session-module.md`](docs/operating/session-module.md) and [`architecture.md`](docs/operating/architecture.md):
  the design notes that rethink sessions, cards and the layers. They describe the former engine and what it should become: read
  them for the concepts, and the code in `core/` for what exists.
- [`docs/research/`](docs/research/): the research notes the Session, Card and Board work rests on.
- `instance/guildery/departments/ops/` on `main`: studies of the card's life cycle and the swimlanes.
