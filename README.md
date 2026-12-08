<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="site/brand/logo/debussy-lockup-dark.svg">
    <img alt="Debussy" src="site/brand/logo/debussy-lockup.svg" height="64">
  </picture>
</p>

**Debussy lets you direct a team of code agents and answer only the questions that need you.**

The agents work on their own, in small steps you can review one by one. You are the **Director**: you set where a decision is
required, and an agent can ask for it, never take it. Debussy runs on your machine; its console opens in your browser.

**See it in action: [debussy.sh](https://debussy.sh/)**

<!-- SCREENSHOT (card 288): a real capture of the console, taken on a demo instance with no private data. Not produced yet.
     Do not put the page's simulated preview here: out of its player it would pass for a real capture. -->

## What it does

- **Questions that arrive ready to answer.** When an agent needs you, it asks, with the options and the one it recommends. Answer
  several at once: the answers go back as a batch.
- **You choose where you decide.** Decision points are written in the board's file, in your instance's repository.
- **Agents learn only when you ask.** An agent rereads its past missions and proposes a change to its own file, as a pull request you
  merge, or don't.
- **You set the pace of your quota.** Follow a target or burn through, on the 5-hour window or the 7-day one.

## Requirements

macOS or Linux · Node 22 with pnpm (`corepack enable`) · git · [Claude Code](https://docs.claude.com/en/docs/claude-code)
installed (`claude` runs from your terminal) and signed in.

Your agents are sessions under your own Claude Code account: they spend your quota.

## Status

Debussy is in development. It ships as nightly builds.

## Install

On macOS or Linux, once:

```bash
curl -fsSL https://raw.githubusercontent.com/jcbianic/debussy/main/install.sh | sh
```

It installs the `debussy` command, and says what is still missing from the requirements above. It installs the latest published
release; `DEBUSSY_VERSION=<tag>` before `sh` picks another tag, a nightly for instance.

## Start a new instance

Debussy runs for an **instance**: a repository of its own that holds its definition (`debussy.toml`), its boards and its agents,
and the version of Debussy it runs.

```bash
debussy init --name "My instance" --product owner/repo --folder my-instance
cd my-instance && debussy start
```

On a terminal, `debussy init` asks the name, the Product and the language, then one confirmation: plug the default library
(`jcbianic/debussy-templates`) and pull its instance steward (yes by default; `--no-library` says no). Its last line gives the
console's address and `debussy instance setup`, which says what is left to set up.

The **Product** is the repository the instance moves forward. The first `start` builds the console, then prints its link: open it.
The console is on http://127.0.0.1:3150. The link `start` prints carries the hub's key: the console asks you to create the first login
there (a login and a password you choose); `debussy director invite <login>` invites another Director.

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

says whether a newer version is published (the console shows it too). `debussy update apply` takes it: it moves the instance's pin and
syncs its packages, then `debussy start` runs the new version.

## License

[Apache-2.0](LICENSE). Debussy is the name of this project; the license does not grant it.
