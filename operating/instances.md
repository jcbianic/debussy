# Instances: adopting Debussy, keeping up with it

> **Sur la glace (2026-11-03)** : le modèle « fork » de ce document (`bin/instance-new`, `instance-prs`, `instance-request`) est abandonné et gelé :
> voir `operating/ice.md`. Reste le modèle Roots (§ Roots) ; à terme, le cœur et les extensions seront des dépendances des instances.

**Debussy** is the engine; the **Guildery** is Inklyne's instance of it, and
another product runs its own instance, « powered by Debussy »
(`operating/runtime.md` § Instance). This page sets up an instance and keeps it
up to date. `inklyne/.debussy/` is unrelated: the product's strategy folder.
Two slices of the series are not on `main` yet; their steps are marked
*(waits on d13)* (improve-2026-10-05-d13: `bin/doctor`) and *(waits on d14)*
(improve-2026-10-05-d14: `bin/lib/svc`, `ops/launchd/`) and do not exist
until they land.

## 1. The model
> *Superseded by Roots (below): the fork model described in this section
> gives way to one repository running N instances.*

Four layers (guildery#1; `guildery.conf` § Instance): the **engine** (this
repository), its **modules** (`MODULES_OFF`, § 6), the **instance's
configuration** and the **instance's data** (`runtime/`, `bridge/`,
`memory/`: git-ignored, on each host). The configuration lives in `instance/`
at the home, a git repository of its own that the engine's `.gitignore`
leaves out, so an update of the engine never touches it (improve-2026-10-06-d41,
slice 1 of the series « Moteur adoptable »). `INSTANCE_DIR` is that folder when
`instance/instance.conf` exists, else the home itself (the Guildery, which has
no `instance/` yet). It holds today `instance.conf` (§ 2),
`operating/routines.json`, the auto objectives, and `departments/`, the
instance's definition of its departments: `roster.json` and
`<id>/charter.md`, each read over the engine's `departments/`, now the
catalogue of models (§ 3, guildery#29); the rest of what an instance owns is
still in the engine's tree, under `merge=ours` (§ 3), until the next slices.

**Roots** (lot S1). `guildery.conf` resolves four roots once: `CORE_DIR` (the
engine, `$GUILDERY_HOME`); `GUILDERY_INSTANCE` (the instance id from the
environment, `[a-z0-9][a-z0-9-]*`, else an error and exit 1); `INSTANCE_DIR`
(its configuration) and `STATE_DIR` (its data, `RUNTIME` is `$STATE_DIR/runtime`).
This is the model « one repository, N instances »: one checkout starts either
the `guildery` instance (Inklyne) or `mauricio`, chosen by `GUILDERY_INSTANCE`.
The fork model of this section (`upstream`, `merge=ours`, `bin/instance-new`,
`bin/instance-prs`, `bin/instance-request`) is superseded by Roots; it is left
as written until its scripts are retired. Chain: with `GUILDERY_INSTANCE` set
and `$CORE_DIR/instances/<id>/instance.conf` present, `INSTANCE_DIR` is that
folder. Otherwise, legacy and unchanged: `INSTANCE_DIR` is `instance/` when it
holds an `instance.conf`, else the home. `STATE_DIR` is, in every mode, the
home itself (`GUILDERY_STATE_DIR` overrides it): about 170 sites write state at
the home's root without going through `$RUNTIME`, so for now the state is the
home's root, one home per running instance, and the live Guildery's state stays
in place. `/state/` is git-ignored and classed `data` for the later migration
to `state/<id>`, which `guildery.conf` does not select. The four roots are
exported. An instance's extensions are the modules of `operating/modules.json`.

**The map of the layers** (improve-2026-10-07-d4) is `operating/layers.json`:
each tracked file is `engine`, `instance` (what the next slices move into
`instance/`) or `data` (git-ignored), by exact path, folder or fnmatch
pattern, the first that matches winning; a file of `files` in
`operating/modules.json` is `module:<id>` before any layer; a `note` marks a
mixed file. It is authoritative for what belongs to the instance (§ 3).
`bin/lib/layers.py classify <path>` gives a path's layer; `bin/lib/layers.py
report` counts the tracked files per layer and per module, lists the
unclassified ones and the **neutrality debt**: the engine's files that name
the product (`PRODUCT_NAME` and `INKLYNE_REPO`, case-insensitive), with their
number of lines (60 files, 377 lines at improve-2026-10-07-d4). Each next
slice lowers it; the engine leaves for `jcbianic/debussy` once it is zero
outside the modules. `tests/test_layers.py` (so `bin/land`) wants every
tracked file classified, no dead path outside `data` and every `data` path
ignored by git: a file outside the map's folders needs its line.

**From the console** (improve-2026-10-06-d13): clone the Guildery's
repository, run `bin/console` in the clone, open it in a browser on the same
machine or the LAN (never through the remote access). A console that is not
installed opens on **Réglages › Installation**, three steps, one at a time:
1. **Prérequis**: `bin/doctor`, one line per tool with the command that
   brings a missing one (§ 4); run them, then « Relancer doctor ».
2. **Configuration**: the name, the product's repository `owner/name`, its
   folder and the departments (governor required), then « Configurer »:
   `bin/instance-new --here` in the clone (below), then the console restarts
   to read `instance/instance.conf`.
3. **Vérification**: `bin/instance-new --check` of the clone in the
   background (up to `INSTANCE_CHECK_TIMEOUT_S` for its tick): ok, or the
   failed steps and the calls naming inklyne.

Installed means an `$INSTANCE_DIR/instance.conf`, or an event in `memory/log/events/`
other than the page's own `install.*` ones (`install.doctor`,
`install.configure`, `install.check`, with `ok` and no value typed): the
Guildery is, a fresh clone or a worktree is not. Once installed, the page stays
in Réglages › Installation: step 2 becomes the « Instance » form (§ 2),
« Relancer doctor » and « Relancer la vérification » run again; it never
reruns `bin/instance-new` on an instance.
`bin/instance-new --here --name <Name> [--repo …] [--product-dir …] [--depts …]`
is the same step 2 by hand: what the command below does after its clone
(`merge.ours`, `.gitattributes`, `instance/`, departments, pipeline, one
commit in each), on the clone it sits in; its `origin` renamed `upstream` (push
`no-push`) when it is the source and there is no `upstream`. Exit 1 on an
installed home or uncommitted changes, 2 on a bad argument.

**In one command**, by the Director, from the Guildery's home or a clone of it
(`bin/instance-new`, improve-2026-10-05-d27):

```bash
bin/instance-new <home> --name <Name> [--repo owner/name] [--product-dir <path>] [--depts governor,ops,product]
bin/doctor                                   # in <home>, until it exits 0 (§ 4; waits on d13)
bin/instance-new --check <home>
```

The first clones the tree it runs from into `<home>` (an absent or empty
folder; branch `main`), names that remote `upstream`, pointed at the source's
own upstream or origin, push `no-push`, enables `merge.ours`, writes
`.gitattributes` and the instance's files (§ 3) and makes one commit
« instance <Name> », then writes `instance/` (`instance.conf`, § 2, and
`operating/routines.json` with no objective, § 3), runs `git init` there and
makes the same commit in it. It pushes nothing and adds no `origin`:
once the instance has its repository, `git remote add origin <url>` (in
`<home>` for the engine's fork, in `<home>/instance` for its configuration). Exit 2 on
a bad argument, `<home>` left as it was.

`--check` runs `<home>`'s `bin/doctor` if it has one, its `bin/test`, then one
real `bin/tick` in a scratch copy of `<home>` and its `instance/` (its runtime and state left
alone; no secrets file, no Claude credentials) with shims `gh`, `omp`, `curl`,
`systemctl` and `notify` first in `PATH`: each logs its call and fails, so
nothing reaches the network. It lists every call, then those naming inklyne;
exit 1 if a step failed or a call names inklyne. `tests/test_instance_new.py`
makes a « Demo » instance and runs it at every landing.

- An instance is a **fork of this repository**: Debussy has no repository of
  its own yet, so upstream is the Guildery's.
- **What goes back upstream.** The fork takes the Guildery's changes (`git
  fetch upstream`, then `git merge upstream/main`). Two things go the other
  way, nothing else:
  - **Code: a PR on `ENGINE_REPO`** (`guildery.conf`; proposal 2026-10-07-d6),
    from a branch `<instance>/<slug>` (its name in lower case) into `main`,
    its content generic (rule 1, below). The fork's `upstream` keeps its push
    URL `no-push`, so `main` never goes there: the branch alone is pushed by
    URL, `git push https://github.com/<ENGINE_REPO>.git <instance>/<slug>`.
    The mother never merges it on GitHub (`bin/sync` refuses every sync once
    `origin/main` is no longer an ancestor of its `main`). It takes it up
    through its board: `bin/instance-prs` (every `INSTANCE_PRS_EVERY_MIN`
    minutes from `bin/tick`) asks AIOps for a first review, which becomes a
    card `<day>-pr<N>`; on the Director's Go an `improve-<id>` session fetches
    `pull/<N>/head`, rebases it on `main` and adapts it, `bin/land` lands it,
    and `bin/instance-prs` closes the PR with the commit (a card he closed: a
    fixed text). At its next update the instance takes upstream's version of
    the files of a PR taken up (`git checkout --theirs <file>` where the merge
    conflicts with its own commits of that PR).
  - **A need without code: an issue**, by `bin/instance-request` only
    (proposal 2026-10-06-d34), run in the instance's home:
    `bin/instance-request --title "<t>" [--body-file <f>] [--scope
    core|module:<id>] [--card <id>]` files it on `ENGINE_REPO`, titled
    « [<Name>] <t> », labelled `demande-instance` and `instance:<name in lower
    case>` (created if missing), its body the text, the scope, the card it
    comes from and the engine commit the instance runs on (`git merge-base
    HEAD upstream/main`); it prints the issue's URL and logs an
    `instance.request` event. Refused (exit 2) without an `upstream` remote
    (the mother), without `INSTANCE_NAME`, or with a scope that is neither
    `core` nor a module of `operating/modules.json`; exit 1 when gh fails (its
    account cannot write issues on `ENGINE_REPO`). The mother reads them with
    `gh issue list -R <ENGINE_REPO> --label demande-instance`.

  The fork's `origin` is its own repository (`bin/sync` pushes `main` there).
- **This repository may hold an instance's configuration definition
  (`instances/<id>/`), never a managed product's repository or data, nor its
  state** (guildery#1, rule 1). An engine change an instance needs is made
  here in generic terms and reaches it at its next update.

By hand, for reference:

```bash
git clone <the fork's repository> <home> && cd <home>
git remote add upstream https://github.com/jcbianic/guildery.git
git remote set-url --push upstream no-push   # main never goes back: a PR branch is pushed by URL (above)
git config merge.ours.driver true            # § 3; per clone, git does not version it
```

## 2. `instance.conf`
`bin/instance-new` writes it in `instance/`: `INSTANCE_NAME` and `PRODUCT_NAME` the given
name; `INKLYNE_REPO` and `INKLYNE_DIR` from `--repo` and `--product-dir`, empty
without them (no product yet); `PRODUCT_PITCH` and `RELEASE_NOTES_URL` empty;
`MODULES_OFF="verify stacks release-watch discord"`.

**From the console** (improve-2026-10-06-d40): Réglages › Installation ›
**Instance**, on an installed instance, from the LAN or loopback only. The
fields come prefilled with the effective values (`guildery.conf` where
`instance.conf` says nothing): `INSTANCE_NAME` (required), `INSTANCE_TAGLINE`,
`PRODUCT_NAME`, `PRODUCT_PITCH`, `INKLYNE_REPO` (`owner/name` or empty),
`INKLYNE_DIR` (an existing folder, absolute, or empty), `RELEASE_NOTES_URL`,
and one switch per module (`MODULES_OFF`). « Enregistrer » sends the changed
keys only (`POST /api/instance`, one install action at a time); each value is
refused with a quote, `$`, a backquote, a backslash or a newline, as
`bin/instance-new` refuses them. The console rewrites those keys' lines in
`$INSTANCE_DIR/instance.conf` (or adds them at the end; creates the file when
absent, as on the Guildery, at its root), every other line kept; when the
file is tracked by git in its folder (an instance's `instance/` repository),
it commits it alone there, « instance: réglages »; ignored (the Guildery's
root file, `/instance.conf` in `.gitignore`), no commit. One
`instance.configure` event names the keys (never a value), then the console
restarts to read them. The tick reads them at its next beat; the responder
and the sessions already running keep the old values until they restart. The
departments stay read-only there (`departments/roster.json`). Or edit it in
`<home>/instance` and commit there.

`guildery.conf` sources `$INSTANCE_DIR/instance.conf` just before the secrets,
so every script and the console read it; `GUILDERY_INSTANCE_CONF` names
another path. On a home without `instance/` (the Guildery) that is
`<home>/instance.conf`, which the engine's `.gitignore` keeps out of its
repository; an `instance.conf` at the root of a home that has an
`instance/instance.conf` is not read: an instance made before
improve-2026-10-06-d41 is made again with `bin/instance-new`. A key left out
keeps the Guildery's value in `guildery.conf`.

| Key | Sets |
|---|---|
| `INKLYNE_DIR`, `INKLYNE_REPO` | the product's checkout and its GitHub `owner/name` (names kept for now) |
| `PRODUCT_NAME`, `PRODUCT_PITCH` | how the console's prompts name the product: « le Director de <name> (<pitch>) » |
| `RELEASE_NOTES_URL` | the page whose `data-version` crosses a release's `live` gate |
| `INSTANCE_NAME`, `INSTANCE_TAGLINE` | the console's brand and tab title; the tagline defaults to « powered by Debussy », empty: none |
| `CONSOLE_SKIN` | the console's skin by default (`atelier`, `signal`, or one of the instance's); Réglages › Apparence sets the instance's own (`operating/skin.json`, git-ignored), which wins. A skin more = one file `skin-<id>.css`, first line `/* Skin: <Name> — <one line> */`: the engine's in `bridge/console/`, the instance's in `$INSTANCE_DIR/operating/skins/` (§ 3), same format, which replaces an engine skin of the same id |
| `CONSOLE_IMAGERY` | the folder (relative to the home, default `operating/imagery`, git-ignored: a fork that versions it does `git add -f`) of the instance's logo and emblems, `logo.png` and `departments/<id>.png` (each department of `roster.json`, plus `director`); Réglages › Apparence writes them. Square PNG advised: logo 512, emblems 256 RGBA. A missing image is the engine's, `bridge/console/<slot>.png` |
| `MODULES_OFF` | space-separated modules the tick skips: `verify`, `release-watch`, `stacks`, `discord`, `publish` (§ 6) |

No secret in it (it is versioned): they stay in
`~/.config/guildery/secrets.env`. It cannot override what `guildery.conf` sets
after it, among which `DISCORD_CHANNEL_ID` and `DISCORD_DIRECTOR_ID` (the
Guildery's channel): an instance without that channel puts `discord` in
`MODULES_OFF` and does not install the responder.

## 3. What belongs to the instance
**In `instance/`**, its own repository, out of the engine's reach:
`instance.conf` (§ 2) and `operating/routines.json`, the auto objectives
(Réglages › Routines writes it; `bin/tick` `auto_pick`, `bin/console`
`ROUTINE_CAT` and `bin/lib/auto_scope.py` read it under `INSTANCE_DIR`).
`bin/instance-new` starts it with the engine's `about` and `"routines": []`:
a new instance has no auto objective (an absent file is none too: « no auto:
aucune routine active »). Réglages › Routines writes it without a commit: the
instance commits in `instance/` by hand. Their runs stay with the data
(`memory/log/routines.jsonl`). The clone still holds the engine's
`operating/routines.json`, unread while `instance/` exists.

**The console's skins** (improve-2026-10-07-d8): an instance's own skin is
`$INSTANCE_DIR/operating/skins/skin-<id>.css`, in the format of the engine's
(`bridge/console/skin-<id>.css`: first line `/* Skin: <Name> — <one line> */`,
the tokens of `skin-atelier.css`). `bin/console` lists both in Réglages ›
Apparence and serves the instance's first, so one of the same id replaces the
engine's; an id outside `[a-z0-9][a-z0-9-]*` is neither listed nor served. A
skin that names the product goes there, never in `bridge/console/` (rule 1,
§ 1's neutrality debt). The Guildery, without `instance/`, keeps its own in
`operating/skins/`, which `operating/layers.json` classes `instance`.

**The departments** (guildery#29): `$INSTANCE_DIR/departments/roster.json`,
when it exists, is the roster every reader takes, else the engine's
`departments/roster.json`: `ROSTER` in `guildery.conf` for `bin/tick`,
`bin/converse`, `bin/committee` and `bin/guildery`; `roster_path` of
`bin/lib/roster.py` for `bin/console`, `bin/push`, `bin/lib/factory.py` and
`bin/lib/release_steps.py`. A charter the same way,
`$INSTANCE_DIR/departments/<id>/charter.md` else the engine's (`charter_path`;
`bin/converse` applies the rule itself; the console's « Lire la charte »,
`/api/doc`). The engine's `departments/` is the **catalogue of models**,
unchanged: the roster and charters an instance's definition starts from.
`bin/instance-new --depts` writes `instance/departments/roster.json`, the
catalogue's roster cut to those departments, committed in `instance/`;
without `--depts` there is no such file and the instance reads the whole
catalogue. No migration: a home without `instance/departments/` reads the
engine's as before (the Guildery; an instance made earlier, whose engine
roster `--depts` cut, keeps it under `merge=ours`). A department's roadmap,
studies and `bridge/data/` stay in the engine's `departments/<id>/`.

**Still in the engine's tree** until the next slices: the files
`operating/layers.json` classes `instance` (§ 1), which is authoritative; as
of improve-2026-10-07-d4: departments (roadmap, studies, `bridge/data/`; the
roster and charters while the instance has no definition of its own, above),
then `constitution.md`, `norms/`, `README.md`,
`memory/decisions/`, `workflows.json`, `pipeline.json`,
`improvement-themes.json`, `modules.json`, the releases' state
(`auto-mode.json`, `grill-calibration.md`, `release-*.json`) and the product's
prompts (`builder.md`, `shaper.md`, `video.md`), held by `merge=ours`.
`bin/instance-new` writes the `.gitattributes` below plus
`operating/workflows.json` and `operating/pipeline.json`, enables the driver
in the clone it makes, writes `instance/departments/roster.json` cut to
`--depts` (above; governor required; without it no file, every department
stays) and cuts `operating/workflows.json` to
those departments (a thread led by another dropped, its voices, topic owners,
gestures and role rows removed, a row mapping an item kept without its
department), sets `release_steps: []` in `operating/pipeline.json` and adds
`operating/NO_BUILD` (§ 6). Another clone of the instance still runs `git
config merge.ours.driver true`.

`constitution.md`, `norms/`, `departments/` and
`operating/prompts/`: the fork rewrites them for its product, departments and
voice (its own roster and charters go to `instance/departments/`, above).
So does any other tracked file it edits for the same reason:
`operating/workflows.json` as soon as its departments differ
(`tests/test_workflows.py` wants every department it names in the roster it reads),
`operating/pipeline.json` when its release circuit differs (§ 6).

By hand, for reference: before the first update, the fork declares them in a
`.gitattributes` at its root (this repository has none, so the file is the
fork's alone) and enables the driver in each clone (§ 1):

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

### Prompts per instance, and the delivery base

**Prompts.** A session prompt is looked for in
`$INSTANCE_DIR/operating/prompts/<name>.md`, else in the engine's
`operating/prompts/<name>.md`: the rule of the roster and the charters.
`prompt_path <name>` in `guildery.conf` (shell) and `roster.prompt_path(home,
name)` in `bin/lib/roster.py` (Python) are the one implementation; every reader
of `operating/prompts/` in `bin/` goes through it (`build`, `pr-review`,
`converse`, `tick`, `committee`, `compact`, `responder`, `grill`, `brief`,
`straighten`, `postmortem`, `release-watch`, `release-review`). Without an
override the engine's file is read, as before. An instance that overrides a
prompt keeps its input and output contract (the « This run » lines `bin/build`
and `bin/pr-review` append, the final message and the review comment formats),
which the governor and the console read.

**Delivery base.** `DELIVERY_BASE` in `instance.conf` (empty: off, nothing
changes) names the branch the product's work is delivered onto directly, with
no release train. Set, `bin/build` takes it as the base without `--release`
(that value alone is accepted without the `release/` prefix), runs no `bin/grill
gate` for it, only fetches `origin/<base>` (absent: exit 3, never created nor
pushed, and no `git fetch origin main`), and cuts the worktree from it; the work
branch and the issue are named as before. `release/*` and `auto/*` keep their
rules, and `bin/release-merge` and `bin/auto-merge` still refuse any other base.
`bin/sweep` writes nothing on GitHub in that mode (« delivery mode: sweep
skipped »). The tick itself and `bin/observe` only read from the product
repository (`gh pr list/view`, `gh api` GETs); the other writers stay behind
their modules (`MODULES_OFF`) or their own triggers (a cloud build's `gh pr
ready` in `bin/guildery`, the reviewer's one PR comment in `bin/pr-review`).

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
3. The launchd agents: `bin/launchd install` renders the tick (every 60 s) and
   the console (kept alive) from `ops/launchd/app.guildery.{tick,console}.plist`,
   with this home and the `PATH` it runs with, into `~/Library/LaunchAgents/`,
   and loads them; `bin/launchd install responder sync` adds those.
   `bin/instance-new` installs the tick and the console as its last step (the
   console skipped while one started by hand holds its port: stop it, then
   `bin/launchd install console`). `bin/launchd status` says whether they are
   loaded, `bin/launchd uninstall` removes them. **Without the tick nothing
   runs by itself**: no conversation turn, no landing, no drive; the console
   shows « Tick arrêté » and a red banner on every view once it has not run for
   10 min. Services are then started and checked with `bin/lib/svc
   start|restart|is-active <unit>` (systemctl on Linux, launchctl on macOS); a
   templated unit (`guildery-compact@…`, `guildery-stack@…`) has no plist.
   Console v2 only (instance mauricio): `bin/console2 build` once, `bin/console
   passwd` for the login, then `GUILDERY_INSTANCE=mauricio bin/launchd install
   tick gateway console2`: `install` writes the `GUILDERY_INSTANCE` it runs with
   into every agent it renders (launchd reads no profile; without it an agent
   starts the legacy instance), and `console2` never builds at start.
4. `bin/test` (what `bin/land` runs) is green on macOS with the `PATH` of step 2
   and `python3` ≥ 3.12 first in it (macOS's is 3.9): 873 tests, 9 skipped (the
   ones that read `/proc`), about 13 min. It runs with no git config of the
   machine (`GIT_CONFIG_GLOBAL=/dev/null`, so a `tag.gpgsign` is harmless) and
   needs no particular locale: the engine reads `vm.loadavg` under `LC_ALL=C`
   (a French `3,46` once held every start as « machine saturée »).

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
- **publish** (`bin/publish`: a release merged into `main` built and pushed
  to the registry, tagged and released as a draft by the product's
  `infra/scripts/ship.sh --skip-vps`, `PUBLISH_CMD`, with the build secrets
  of `PUBLISH_SECRETS`): `MODULES_OFF` `publish` for a product without that
  script or registry.
- **build** (`bin/build`: a worktree under the product's `.claude/worktrees/`
  on a `release/*` branch whose grill passed, the product's specialists
  `.claude/agents/<specialist>.md`): no switch on `main`. The instance either
  matches that shape (its own specialists, its `builder.md`) or keeps chantiers
  stopped with `operating/NO_BUILD` (console *Chantiers*).
- **Labo** (console, Orchestre › Releases): the verification queue and the
  product's `make ci` runs, fed by `verify`; with the module off it has nothing
  to show, and no switch hides it on `main`.
