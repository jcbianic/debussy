# Instances: adopting Debussy, keeping up with it

**Debussy** is the engine; the **Guildery** is Inklyne's instance of it, and
another product runs its own instance, « powered by Debussy »
(`operating/runtime.md` § Instance). This page sets up an instance and keeps it
up to date. `inklyne/.debussy/` is unrelated: the product's strategy folder.
Two slices of the series are not on `main` yet; their steps are marked
*(waits on d13)* (improve-2026-10-05-d13: `bin/doctor`) and *(waits on d14)*
(improve-2026-10-05-d14: `bin/lib/svc`, `ops/launchd/`) and do not exist
until they land.

## 1. The model
- An instance is a **fork of this repository**: Debussy has no repository of
  its own yet, so upstream is the Guildery's.
- **One way only.** The fork takes the Guildery's changes (`git fetch
  upstream`, then `git merge upstream/main`); nothing goes back: no push, no PR,
  no issue upstream. Its `origin` is its own repository (`bin/sync` pushes
  `main` there).
- **This repository never holds a file, a value or a proper name of another
  instance** (guildery#1, rule 1). An engine change an instance needs is made
  here in generic terms and reaches it at its next update.

```bash
git clone <the fork's repository> <home> && cd <home>
git remote add upstream https://github.com/jcbianic/guildery.git
git remote set-url --push upstream no-push   # one way: a push upstream fails
git config merge.ours.driver true            # § 3; per clone, git does not version it
```

## 2. `instance.conf`
At the fork's root, versioned there: `git add -f instance.conf` (this
repository's `.gitignore` names it so it never enters here; the fork leaves
that line alone, a tracked file is followed anyway). `guildery.conf` sources it
just before the secrets, so every script and the console read it;
`GUILDERY_INSTANCE_CONF` names another path. A key left out keeps the
Guildery's value in `guildery.conf`.

| Key | Sets |
|---|---|
| `INKLYNE_DIR`, `INKLYNE_REPO` | the product's checkout and its GitHub `owner/name` (names kept for now) |
| `PRODUCT_NAME`, `PRODUCT_PITCH` | how the console's prompts name the product: « le Director de <name> (<pitch>) » |
| `RELEASE_NOTES_URL` | the page whose `data-version` crosses a release's `live` gate |
| `INSTANCE_NAME`, `INSTANCE_TAGLINE` | the console's brand and tab title; the tagline defaults to « powered by Debussy », empty: none |
| `CONSOLE_SKIN` | the console's skin by default (`atelier`, `signal`); Réglages › Apparence sets the instance's own (`operating/skin.json`, git-ignored), which wins. A skin more = one file `bridge/console/skin-<id>.css`, first line `/* Skin: <Name> — <one line> */` |
| `CONSOLE_IMAGERY` | the folder (relative to the home, default `operating/imagery`, git-ignored: a fork that versions it does `git add -f`) of the instance's logo and emblems, `logo.png` and `departments/<id>.png` (each department of `roster.json`, plus `director`); Réglages › Apparence writes them. Square PNG advised: logo 512, emblems 256 RGBA. A missing image is the engine's, `bridge/console/<slot>.png` |
| `MODULES_OFF` | space-separated modules the tick skips: `verify`, `release-watch`, `stacks`, `discord` (§ 6) |

No secret in it (it is versioned): they stay in
`~/.config/guildery/secrets.env`. It cannot override what `guildery.conf` sets
after it, among which `DISCORD_CHANNEL_ID` and `DISCORD_DIRECTOR_ID` (the
Guildery's channel): an instance without that channel puts `discord` in
`MODULES_OFF` and does not install the responder.

## 3. What belongs to the instance
`constitution.md`, `norms/`, `departments/` (`roster.json` included) and
`operating/prompts/`: the fork rewrites them for its product, departments and
voice. So does any other tracked file it edits for the same reason:
`operating/workflows.json` as soon as its departments differ
(`tests/test_workflows.py` wants every department it names in `roster.json`),
`operating/pipeline.json` when its release circuit differs (§ 6).

Before the first update, the fork declares them in a `.gitattributes` at its
root (this repository has none, so the file is the fork's alone) and enables
the driver in each clone (§ 1):

```
constitution.md        merge=ours
norms/**               merge=ours
departments/**         merge=ours
operating/prompts/**   merge=ours
```

A file both sides changed since the last update keeps the fork's version, with
no conflict. Limits:
- **A file the fork never modified takes the Guildery's version**: the driver
  only runs when both sides changed it. A file the Guildery adds there (a
  prompt, a department) arrives too.
- **It hides the Guildery's improvements** to a file the fork modified. Before
  each merge the Director reads them (`git diff HEAD...upstream/main --
  constitution.md norms departments operating/prompts`, plus the other
  declared files) and carries over by hand what applies.
- A file one side deleted and the other changed is still a conflict (the
  driver does not run): `git rm` it again, or `git add` the fork's.

## 4. The Mac
On `main` the engine runs on Linux, under the systemd user units of
`ops/systemd/` (`operating/runtime.md` § Pieces). On macOS:
1. *(waits on d13)* `bin/doctor`: one line per tool the engine needs (bash 5,
   GNU date and stat, nproc, flock, jq, git, gh logged in, python3 ≥ 3.12,
   node, omp, setsid or perl), `ok` or `missing` with the command that brings
   it, mostly `brew install …`. Run them, then `bin/doctor` again until it
   exits 0.
2. `PATH`: Homebrew's `bin` and the GNU `gnubin` directories ahead of the
   system's (macOS ships bash 3.2 and BSD date and stat), e.g.
   `$(brew --prefix)/opt/coreutils/libexec/gnubin:$(brew --prefix)/bin:$PATH`,
   in the shell profile and in the launchd agents (launchd reads no profile).
3. *(waits on d14)* The launchd agents `ops/launchd/app.guildery.{tick,console,responder,sync}.plist`
   (tick every 60 s, console and responder kept alive, sync every 6 h): each
   plist's first line is its install command (home and `PATH` substituted, copy
   into `~/Library/LaunchAgents/`, `launchctl bootstrap gui/$(id -u) …`).
   Install those the instance runs. Services are then started and checked with
   `bin/lib/svc start|restart|is-active <unit>` (systemctl on Linux, launchctl
   on macOS); a templated unit (`guildery-compact@…`, `guildery-stack@…`) has
   no plist.

Then the console's login: `operating/runtime.md` § Console.

## 5. Updating
In the fork's home, on a clean `main`:

```bash
touch operating/PAUSE              # no tick on half-merged files
git fetch upstream
git diff HEAD...upstream/main -- constitution.md norms departments operating/prompts   # § 3
git merge upstream/main
bin/doctor                         # (waits on d13) a tool the update needs
bin/test
systemctl --user restart guildery-console guildery-responder
rm operating/PAUSE
```

- Restart: on `main`, `systemctl --user` (plus `systemctl --user
  daemon-reload` when `ops/systemd/` changed); *(waits on d14)*
  `bin/lib/svc restart guildery-console` and `bin/lib/svc restart
  guildery-responder`, which is also the Mac's. The tick and the other `bin/`
  scripts take the update at their next run.
- A merge, not `bin/land`: `bin/land` rebases, which would rewrite the
  Guildery's commits in the fork and lose the merge base the next update starts
  from. The fork's own changes still go through `bin/land` (`AGENTS.md`).
- A conflict on another file: the fork edited it without declaring it. Resolve
  it, then add it to `.gitattributes`.
- `bin/test` red: no restart; fix in a worktree, or go back with `git reset
  --merge ORIG_HEAD`.

## 6. What is still Inklyne's
Parts of the engine still assume Inklyne's shape (a monorepo with `make ci`,
`release/*` branches, live stacks, a release-notes page). The instance cuts
them or brings its own:
- **verify** (`bin/verify`: the single-slot `make ci-fast` queue, the product's
  CI ledgers imported): `MODULES_OFF` `verify`.
- **stacks** (`bin/stack`: a live backend and frontend per `release/*` branch,
  its portal): `MODULES_OFF` `stacks`; `guildery-stack@` and
  `guildery-stack-portal` not installed.
- **release-watch** (`bin/release-watch`: wakes a release's Release Manager
  while its PR to `main` is open): `MODULES_OFF` `release-watch`. With no
  release circuit at all, `operating/pipeline.json` `release_steps: []` (no
  grill, release-review, straighten, release-watch, postmortem nor release
  sync in the tick) and `gates` without `live` when there is no release-notes
  page; the file is then the instance's (§ 3).
- **build** (`bin/build`: a worktree under the product's `.claude/worktrees/`
  on a `release/*` branch whose grill passed, the product's specialists
  `.claude/agents/<specialist>.md`): no switch on `main`. The instance either
  matches that shape (its own specialists, its `builder.md`) or keeps chantiers
  stopped with `operating/NO_BUILD` (console *Chantiers*).
- **Labo** (console, Orchestre › Releases): the verification queue and the
  product's `make ci` runs, fed by `verify`; with the module off it has nothing
  to show, and no switch hides it on `main`.
