# Debussy

Debussy lets one person get a lot of work done by Claude Code agents without losing control of it. The agents work on their own, in
small steps that can be reviewed one by one; the person, the **Director**, is asked only the questions that need them, and every
decision stays theirs.

Debussy runs for an **instance**: a repository of its own that holds its definition (`debussy.toml`), its boards and its agents, and
pins the version of Debussy it runs. The instance's state (the ledger, the logs) lives outside it, in `~/.local/state/debussy/<id>/`.

## Install

macOS or Linux. The repository is private: give git read access to it over HTTPS first, with the [GitHub CLI](https://cli.github.com/).

```bash
gh auth login && gh auth setup-git
curl -fsSL -H "Authorization: Bearer $(gh auth token)" https://raw.githubusercontent.com/jcbianic/debussy/main/install.sh | sh
```

[`install.sh`](install.sh) installs [uv](https://docs.astral.sh/uv/) if it is missing (uv fetches Python 3.14 itself), then the
`debussy` command at the highest version published (`DEBUSSY_VERSION=v0.1.0` for another). It also says what `debussy start` will
need and is not there yet: Node 22 with pnpm (`corepack enable`) and Claude Code (`claude`). Run it again to upgrade.

This `debussy` only creates instances: each instance then runs the version it pins.

## Start a new instance

```bash
debussy instance init --name "My instance" --product owner/repo --folder my-instance
cd my-instance && uv sync
uv run debussy start
```

`instance init` writes `debussy.toml`, a `boards/meta.toml`, a `pyproject.toml` that pins this version of Debussy, and a git
repository; the **Product** is the repository the instance moves forward. Push it where you keep your repositories.

The first `start` builds the console, then prints its link with the Director's key in it: open it. The console is on
http://127.0.0.1:3150, the gateway on :3151 (`[ports]` in `debussy.toml` moves them). To log in with a name and a password from then on:

```bash
uv run debussy director password --name <your name>
```

## Run an existing instance

```bash
git clone <the instance's repository> && cd <it>
uv sync
uv run debussy start
```

`start` applies the ledger's migrations, then runs the gateway and the console until Ctrl-C. A second `start` is refused while one is
up. The logs are in `~/.local/state/debussy/<id>/logs/`.

## Stop it

Ctrl-C in its terminal, or from another terminal in the instance's folder:

```bash
uv run debussy stop
```

## Update it

```bash
uv run debussy update check      # the versions published above the one that runs (the console shows it too)
```

Each version is a tag `vX.Y.Z`. To move to one, change the tag in the instance's `pyproject.toml`, then:

```bash
uv sync
uv run debussy stop && uv run debussy start      # the new code, and the ledger's new migrations
```

Commit the new pin in the instance's repository.

## Work on Debussy

Clone this repository and give it a **dev instance**, which runs Debussy from your checkout: a `git pull` there updates it, and
`debussy update` (or the console's « Mettre à jour ») pulls and restarts it.

```bash
git clone https://github.com/jcbianic/debussy && cd debussy/core && uv sync
mkdir ../../debussy-dev && cd ../../debussy-dev
uv run --project ../debussy/core debussy instance init --dev --name "Debussy dev"
uv sync && uv run debussy start
```

Branch off `main`, run `uv run debussy test` in `core/` before you push, and open the pull request against `main`.
[`AGENTS.md`](AGENTS.md) says how to work on the repository, for agents and people.

## What is here

| | |
|---|---|
| `core/` | Debussy: a domain made of bricks, and the three edges that serve it: the CLI (`debussy`), the gateway (HTTP) and the console (Nuxt). See [`core/README.md`](core/README.md). |
| `extensions/` | The extensions an instance can turn on, and the template for a new one. |
| `instance/` | A README per instance, until each has its own repository. |
| `docs/` | The [glossary](docs/GLOSSARY.md), the decisions ([ADRs](docs/adr/)) and the design notes. |
