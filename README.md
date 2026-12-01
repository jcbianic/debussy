# Debussy

Debussy lets one person get a lot of work done by Claude Code agents without losing control of it. The agents work on their own, in
small steps that can be reviewed one by one; you, the **Director**, are asked only the questions that need you.

Debussy runs for an **instance**: a repository of its own that holds its definition (`debussy.toml`), its boards and its agents, and
the version of Debussy it runs.

## Install

On macOS or Linux, once. The repository is private: you log in to GitHub with the [GitHub CLI](https://cli.github.com/), unless
you already are.

```bash
gh auth status >/dev/null 2>&1 || gh auth login
curl -fsSL -H "Authorization: Bearer $(gh auth token)" https://raw.githubusercontent.com/jcbianic/debussy/main/install.sh | sh
```

It installs the `debussy` command, and says what is still missing: Node 22 with pnpm (`corepack enable`) and Claude Code (`claude`).

## Start a new instance

```bash
debussy init --name "My instance" --product owner/repo --folder my-instance
cd my-instance && debussy start
```

The **Product** is the repository the instance moves forward. The first `start` builds the console, then prints its link: open it.
The console is on http://127.0.0.1:3150. To log in with a name and a password from then on: `debussy director password --login <you>`.

## Run an existing instance

```bash
git clone <the instance's repository> && cd <it>
debussy start
```

Stop it with Ctrl-C, or `debussy stop` from another terminal in the same folder.

## Update

```bash
debussy update check
```

says whether a newer version is published (the console shows it too). To take it, change the tag `vX.Y.Z` in the instance's
`pyproject.toml`, then `debussy stop` and `debussy start`, and commit the change. To update the `debussy` command itself, run the
install again.
