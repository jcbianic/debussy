# Working on Debussy

**Work starts from the `v5` branch.** `v5` is the clean base the project is rebuilt on, brick by brick; `main` holds the previous
engine and is not the starting point. Branch off `v5` for each task, commit there, open the pull request against `v5`.

## What the repository is

`core/` is Debussy; `extensions/` holds the intent of each extension, the template for a new one with its code skeleton, and the code of those that have one (`voice/`, ADR 0058; the core's `pytest` also runs `extensions/*/tests`, and holds their import rules: `test_an_extension_s_package_holds_the_import_rules_of_the_core`); an extension is declared by the instance, found by entry point, and **never named by the core** (ADR 0057; `test_the_core_names_no_extension_and_holds_none_of_their_code`); `instance/` holds one folder per instance (`guildery`, `mauricio`), a README each, until each instance has its own repository (ADR 0015: an instance is a repository of its own, with its `debussy.toml` and Debussy as a pinned uv dependency); `docs/` is the glossary, the ADRs and the design notes.
`core/` is ranged by what you look for (ADR 0014): a **domain** made of **bricks** (see `docs/GLOSSARY.md`; **Session**, **Board**, **Card** and
**Lane**) and three **edges** that serve it: the CLI, the gateway, the console.

    core/domain/debussy/kernel/         what every brick shares, no brick owns: caller.py (`Caller`, and how any party is shown: `key`, `shown`), errors.py (DomainError: not found | invalid | refused), extension.py (the instance's extensions, declared in `[extensions.<name>]`, found by entry point and loaded at start, one at fault stopping nothing: `Extensions`, `config`; and the console layers of those turned on, found without importing them: `console_layers`; ADR 0057), clock.py (the ledger's stamps, read, written and counted there alone: `test_a_stamp_is_read_and_written_by_the_clock_alone`), sqlite.py (Ledger), media.py (`Media`: the files deposited on what a brick holds, kept in the runtime), settings.py (home: the checkout or none once installed, instance, runtime, PAUSE in it, env), director.py (the Director's key and login, in the runtime; ADR 0027), instance.py (the instance's definition, `debussy.toml`, found and read; ADR 0015), text.py (a title: one line, 120 at most), views.py (`View`, the base of every brick's views, read from any object by attribute: no mapper)
    core/domain/debussy/session/        the Session brick: model.py, gates.py, tree.py, trace.py, stream.py (a run's stream-json read once for both runners, its `modelUsage` among it) (pure) · store.py (its tables, `session_ceilings` and `run_models`, a run's cost by model, among them, SCHEMA_V1…V10: the cap on the runs and the budget over a sliding period, the Director's to set, ADR 0049), runner.py + _supervise.py, workspace.py, fake.py (adapters) · service.py (`Sessions`; `ceilings()`, `set_ceilings()`) · views.py · __init__.py (its interface, `wire`)
    core/domain/debussy/agent/          the Agent brick, above Session (ADR 0028): an assignment, an agent's role held for an owner (ADR 0042), played by sessions owned by `assignment:<id>`; its current session, its cost and whether it is archived read from its sessions; an agent's versions, the fingerprints of what its assignments were born of; a session's persona read from its owner, `Assignments.persona` (who speaks in a conversation, from the agent's file today); the agents of a post compared on its assignments (ADR 0042, D9: each one's tree's cost and duration, read here; its owner's outcome and the Director's interventions, given by the brick above); what a session of an agent costs, `Assignments.costs`: a session alone, whole, on the day it started, in a window of days, per version (its mean, median, p90, histogram and series by day, computed in model.py: `window`, `distribution`, `series`, `delegated`, `runs_to_solve`: the runs of a whole assignment, over those resolved, the unresolved and the work under way apart; and what its delegations cost beside its own sessions, by agent delegated to: the tree of each, never added twice, with its share; a read of the ledger and of the files that say the agent exists, on demand): model.py, identity.py (a declared agent: its grammar, `brief` and `template` among it, its face, and `cited`, the commands a file cites, pure), learning.py (an agent learns from its assignments when the Director asks it: `hr`, the agent that reads them and proposes a new version of its file, declared by its template (the instance pulls it; with no file it is a generic agent, no tools restricted: ADR 0042, D1 bis); what it is told, what a proposal changes; pure; ADR 0042, D8) · store.py (its tables `assignments`, `agent_proposals`, and `assignment_ended`, where its pass read the runs that ended up to; the adoption of the sessions a brick above owned) · service.py (`Assignments`; reads the instance's `agents/`, and an agent's face in its repository; `converse`, the Director's conversations with any agent, ADR 0050; `unfilled()`, the agents holding posts with no file) · templates.py (`Assignments.templates`: the agent templates of its `templates/` folder, one file each, that the package carries and the Director pulls into the instance's `agents/`: `list`, `pull`, `diff`, `cited`; ADR 0032, D6 bis) · views.py · __init__.py (`wire(ledger, sessions)`)
    core/domain/debussy/board/          the Board brick, above Agent and Session (its master and its author are agents): model.py (pure: the words of a board's file, the activity rule, the fold of a journal into facts) · definition.py (pure: a board's definition, its cycles of cards and of lanes and their entry rules) · grammar.py (pure: the grammar of `boards/<id>.toml`, its docstring, and its reader, `parse`, which reads `master = false` (no Board Master), `model = "poste"` (the post model) and the table `[[test]]` (the steps `debussy test` runs for the board's cards, ADR 0052); `starter`, the file a new board starts from) · poste.py (pure: the model of a post's board, ADR 0051: its four states and its type, the ids of the posts' boards, `stub`) · prompts.py (pure: what the board tells its agents first, the data of their birth, where to read it again and the grammars still pushed, never what to do, ADR 0017 A12: its master, an author, a card's or a lane's orchestrator, a stage master) · records.py (what the ledger keeps of a board, pure) · store.py · files.py · clones.py (its clones, `git clone` of each repository; the repository a clone's origin names) · github.py (its repository's issues, read by `gh`) · rules.py (`Rules`, the entry rules and the activity rule on a definition read once, in views: `Boards.rules`) · service.py (`Boards`; `set_queue_share()`, a board's share of the queue, ADR 0052; `test_steps()`, its `[[test]]` steps; `repositories()`, its repositories with their clones, ADR 0056) · views.py · __init__.py (`wire(ledger, settings, sessions, agents)`)
    core/domain/debussy/card/           the Card brick, above Board and Agent (a card asks its board which state it may enter; its orchestrator is an agent it owns): model.py (among its rules, who a spend on a card is imputed to: its orchestrator, a delegation, the hand; the masters are not), journal.py, timeline.py, stats.py, patch.py (a diff read into files and numbered rows, and where a commented line is), recap.py (what a finished card keeps of itself: the archivist's words, then its figures, computed once here), prune.py (which files of earlier versions can go: the last version of each type stays, a link and what the Director commented too) (pure) · store.py, git.py (what a card's branch changed, read from a clone of its board: the only source of its diff, which `Cards` reads in each cloned repository, ADR 0056) · service.py (`Cards`, `review`: a batch of comments on the diff's lines, ADR 0053; `cost`, what a card cost split by who worked, by model and by phase, from the ledger alone; `recap` and `recap_of`, a finished card's recap (a file of the media, the runtime, never a repository) and the last one read; `prune`, the files of its earlier versions dropped once it has a recap (ADR 0055); `pause` and `resume`, the Director's alone: a card put aside, its table `card_pause` (SCHEMA_V12): Card starts and tells nothing for it, what is told meanwhile is kept and told once on resume, ADR 0059; its pass also tells a board's stage masters and task masters, the latter of a card stalled: ADR 0040, 0045, tables `card_watch`, `card_watch_told`; and a request entering `cadrage` on a post's board, told to its post once per entry, through the seam `build.py` hands it: ADR 0051) · views.py · __init__.py (`wire(ledger, settings, sessions, agents, boards)`)
    core/domain/debussy/lane/           the Lane brick, above Card (ADR 0024): a body of work on a board that lands as one; its id (which names its branch), board, type, destination, state (its board judges each move, `Boards.rules(board).lanes`) and journal, opened and archived by the Director; model.py (pure: the id, branch and destination rules, the Director's right, an archived lane's state) · store.py (its tables `lanes`, `lane_journal`) · service.py (`Lanes`: open, get, list, set_state, archive) · views.py · __init__.py (`wire(ledger, sessions, boards)`)
    core/domain/debussy/queue/          the Queue brick, beside Session and Host (ADR 0052; names no brick): the line of the long commands sessions ask to run, a job each, its owner an opaque key; model.py (pure: the states, the bounds, the admission: the pause refuses, the cap holds, a loaded machine holds: `Pressure`), views.py (pure) · store.py (its tables `jobs`, SCHEMA_V1, V3 (the group's share a job was born with) and V4 (the environment it was asked in, given back when it starts), and `queue_ceilings`, SCHEMA_V2: the cap, the default timeout and the holding level, the Director's to set) · service.py (`Queue`: submit, get, list, wait, output, cancel, `ceilings()`, `set_ceilings()`, and the pass `sweep`, which also expires the jobs past their `timeout_s`) · runner.py + _supervise.py (the real executor: a supervisor per job in its own process group, `<runtime>/jobs/<id>.out` and `.rc`), fake.py (adapters) · __init__.py (its interface, `wire(ledger, settings, pressure=, terms_for=)`: `build.queue_pressure`, the worst of Host's CPU and memory, and `build.queue_terms`, the owner's board and its share, are handed over, and `held()`, why the machine holds the line, goes to the instance's attention; `DEBUSSY_QUEUE_CAP`, `_TIMEOUT`, `_HOLD_AT`)
    core/domain/debussy/host/           the Host brick, beside Session (names no brick; ADR 0019): model.py (pure: the measures, their limits, the history's buckets) · probe.py (the machine read: /proc, `os`, `shutil`; `sysctl` and `vm_stat` on macOS) · store.py · service.py (`Host`) · views.py · __init__.py (`wire(ledger, settings)`)
    core/domain/debussy/schema.py       the one ledger (`runtime/debussy.sqlite`): its migrations, in order, across bricks
    core/domain/debussy/instance/       what Debussy does for the instance (ADR 0015; a module, not a brick: one table, its mode on this machine), behind one interface (`Keeper`, `wire`, `create`): scaffold.py (a new instance's files), icon.py (its icon as the console changes it, the favicon drawn from it), update.py (the versions published), product.py (its Product answers or not), shortcuts.py (the console's shortcuts it chooses, its `[shortcuts]` tables: read at each ask, no restart, written from the console; ADR 0031), upkeep.py (its master, an agent, and one sub-agent per subject, role `instance`, both generic until the instance pulls their templates (`instance-master`, `instance`), and its restart asked of `debussy start`), cycle.py (the restart and update cycle `debussy start` and upkeep.py share, which owns its files and their order: `<runtime>/RESTART`, `UPDATE`, how it went in `<runtime>/RESTARTED`), attention.py (what waits for the Director, the budget reached, the line of long commands held by the machine and the posts held by agents with no file among it, pure), store.py (its mode on this machine, in the ledger: production, or dev from a checkout of Debussy, `debussy instance dev`), service.py (`Keeper`); its definition stays in kernel/instance.py, read by `Settings`
    core/domain/debussy/account/        the Account brick, above Session (ADR 0020): the Claude Code account the sessions run under, its quota's history, and the account the instance expects: model.py (pure: the account, a login under way, the expected account, the quota, when to probe it, its history's buckets) · claude.py (`claude auth status|login|logout`, the probe) · quota.py (the readings: the runs', the probe's; those the pass keeps) · store.py (its tables: the quota's samples; the probe's last reading; the expected account and the last one seen) · service.py (`Accounts`) · __init__.py (`wire(ledger, settings, sessions)`)
    core/domain/debussy/build.py        the composition root: opens the ledger, calls each brick's `wire`, then loads the instance's extensions and hands them `Debussy`; `Debussy` (the bricks, `instance`, `settings`, `extensions`), `init_ledger`
    core/cli/debussy_cli/               `debussy`, typer, noun-verb, identifiers are options (`--name`, `--id`): session.py, agent.py, board.py, card.py, lane.py, host.py, run.py (the Queue brick's noun: `debussy run -- <command>` waits and gives its return code, in the caller's environment, and runs the command in line under a job; list, show, output, wait, cancel, ceilings), instance.py (+ instance_agents.py: `instance agents list|pull|diff|check`, the templates the instance pulls), account.py, director.py (the Director's login), start.py (start, stop; + stack.py: the console is built with the layers of the extensions turned on, `DEBUSSY_CONSOLE_LAYERS`, ADR 0057 D10), checkout.py (update check|apply; `test`: the steps of the caller's board, else Debussy's own, in the repository's tree, the heavy ones as jobs of the queue, one each, ADR 0052), common.py (exit codes), relay.py (a dev instance's commands handed over to its checkout), wiring.py (where the CLI gets its Debussy, and whether a person answers on a terminal), app.py
    core/gateway/debussy_gateway/       the FastAPI gateway the console relays: session.py, agent.py, board.py, card.py, lane.py, host.py, queue.py (the jobs, their output, cancelling, the ceilings; and on board.py a board's queue share and test steps), account.py (a router each), instance.py, limits.py (the input limits the console reads once, the loaded extensions' among them), extension.py (the routes the extensions add: their gateway modules found by entry point, behind a gate that answers while the extension is loaded; ADR 0057), director.py (the Director's door before every route: key or login, a session of a day; ADR 0027), app.py (errors → HTTP, the pass), openapi.py (its contract)
    core/console/app/                   the shell: layout, sidebar (two sections under their headers, Boards and Opération: utils/nav.ts, `NavSection`), header, the page frame (AppPage), who speaks in a conversation (`BasePersona`, `usePersona`, utils/persona.ts: the agent's persona read once from the session's owner), the door (pages/login.vue, middleware/director.global.ts, composables/useGateway.ts: the Director's key and its session of a day, ADR 0027), the page Observabilité (a tab per layer page that declares `observability` in its meta: utils/observability.ts), the keyboard (utils/keys.ts, composables/useKeymap.ts, the palette; the Raccourcis page is the instance layer's: ADR 0031), components/base/ (reused by every brick), the hooks an extension's console layer uses (ADR 0057, D11: utils/fields.ts and composables/useActiveField.ts, the text field being typed in and writing in it; `extensionCommands` of the app config and `provideExtensionActs` in useKeymap, its keyboard commands; composables/useOverlays.ts, what it draws over the page; the core names no layer), ALL the CSS (assets/css/), utils/gateway.gen.ts (the gateway's types, generated, not committed)
    core/console/layers/session/        the Session brick's Nuxt layer: pages under `pages/observability/sessions/` (orchestrators; the Sessions are the first tab of the page Observabilité, `useSessionRunning` its badge, and its `nuxt.config.ts` redirects the old `/sessions…` address), components/session/ (presenters), composables, utils
    core/console/layers/agent/          the Agent brick's Nuxt layer, the same shape (components/agent/): the tab Affectations of the page Observabilité (`pages/observability/assignments.vue`), each assignment and its current session; the page Organisation (`pages/organisation/index.vue`), the agents declared or played in views chosen in its header (Postes, Départements, Arbre, Constellation, Liste; the posts, the line and the departments the brick's), each leading to its page (`pages/organisation/[id].vue`: in its rail its persona, its face served by the gateway, its permissions, and its department and line; its assignments, its delegations (given and received), its versions, its instructions, its learning, a view each; « Apprendre », which asks it to learn from the assignments the Director chooses, ADR 0042, D8; « Converser », its conversations in a panel, ADR 0049; the tab Coûts, what a session of it costs, `useAgentCosts`: its figures, the histogram, the series by day and its delegations (`CostDelegations`: by agent delegated to, each opening its page) and the runs to solve a task (`RunsToSolve`: mean, median, a bar per number of runs) over a window chosen in the page (7, 30, 90 days, all; a command each, `w 7`…), read on demand and only while the tab is shown, drawn by `components/base/Bars.vue`)
    core/console/layers/board/          the Board brick's Nuxt layer, the same shape (components/board/); a board's cards through the gateway's /cards, its master's conversation through /sessions, drawn by components/session/; each board's master has its pill in the header of the board's page, and its conversation in a panel (`useBoardMaster`)
    core/console/layers/card/           the Card brick's Nuxt layer, the same shape (components/card/): the split of a card's cost (`CostSplit`, read by `useCardCost`) beside its timeline
    core/console/layers/lane/           the Lane brick's Nuxt layer, the same shape (components/lane/): a board's lanes with « Nouvelle lane » (`/boards/<board>/lanes`), and a lane's page (`/boards/<board>/lanes/<id>`: its header, its brief, its journal; in its rail, where it can go as its board judges it, and archiving it)
    core/console/layers/host/           the Host brick's Nuxt layer, the same shape (components/host/): the tab Machine of the page Observabilité (`pages/observability/host.vue`), its measures now and their history; the header's card (HostCard) and its popover
    core/console/layers/queue/          the Queue brick's Nuxt layer, the same shape (components/queue/): the tab File of the page Observabilité (`pages/observability/queue.vue`): what runs (since when, the time it has left), what waits (its place, why), the last jobs that ended, the output of the job chosen (read by offset, when it changes) and « Annuler » (confirmed); in its rail the instance's settings (the cap, the default timeout, the level of the machine that holds the line), read by all and set by the Director; the gateway's relay `useQueueApi`, the words of a job (utils/queue.ts)
    core/console/layers/instance/       the instance's layer, shaped like a brick's (not one): its page (a control room: what waits for the Director, its definition, Debussy's versions and update, its sessions, its boards, the restart), its nav entry and the Instance Master's (the last of Opération, `g m`)
    core/console/layers/account/        the Account brick's Nuxt layer, the same shape (components/account/): the Compte page (who, which plan, the expected account; login, logout; the quota), its link at the sidebar's foot; the tab Quota of the page Observabilité (`pages/observability/quota.vue`), the quota now and its consumption; the header's card (QuotaCard, which warns of another account than the expected one)
    core/console/e2e/probe/             `debussy_probe`, a fake extension with a console layer (plugin, button, command, CSS in tokens): what the e2e turns on to prove the model; it is not an extension of Debussy
    core/tests/                         test_architecture.py (every brick whole, and under the import contracts), the extensions' template; each package has its own tests/

Each file of a brick, a module, the kernel or a Python edge is named on its folder's line of this map, and each file of the domain's root on a line of its own: `test_every_file_is_named_on_its_line_of_the_map` holds it.

Three Python packages in one uv workspace (`debussy`, `debussy-cli`, `debussy-gateway`). A brick is a deep module: outside it (an edge,
another brick, an extension, `build.py`, `schema.py`) only its package is imported (`from debussy.session import Sessions, Tell`),
never its files; the brick wires its own adapters (`wire(ledger, settings)`, reading its variables from `settings.env`), and `build.py`
calls it. The CLI and the gateway are thin: they parse, call the brick, print. The console holds no rule: it
relays the gateway; its pages orchestrate, its components present. Bricks stack: a brick names only the bricks below it, and Session
is at the bottom, with Host and Queue beside it (each names no other); Agent and Account above Session, Board above Agent, Card above Board, Lane above Card.

## How to design

- **Frugal.** The smallest implementation that does today's job: an option, a layer, a seam or a dependency arrives with its second
  use, not before. Prefer deleting to adding, and the standard library to a new package.
- **Domain-driven.** Code speaks the words of `docs/GLOSSARY.md`. A **brick** is a bounded context: its words, rules and ledger stay
  inside it, and the rest of Debussy reaches it through its interface. Sharpen a word or record a hard-to-reverse decision with
  `/domain-modeling`.
- **Deep modules.** A small interface over a lot of behaviour, a seam only where two adapters exist, tests through the interface.
  Design and review them with `/codebase-design`.

## Rules

Each rule names what holds it: a test, a lint rule or a contract. A new rule comes with its guard; a rule nothing can hold says so, and the review holds it.

- **Debussy only.** The package, the commands, the environment variables (`DEBUSSY_*`), the UI and the docs of `core/` name Debussy and
  nothing else. `guildery` survives only as an *instance* name (`instance/guildery/`), never in `core/`. `test_the_core_names_no_instance` holds the instances' names; the rest: the review holds it.
- **One language per surface.** French: a `DomainError`'s `why` (the CLI prints it after its code), the console's text, a PR's title
  and body. English: the CLI's output and help (a command's docstring is its help; sessions read the CLI as much as the Director does),
  identifiers, comments, docstrings, test names, lint messages, commit messages. Error codes (`NOT_FOUND`) stay as they are; the ADRs
  and the glossary keep theirs. (No guard: the review holds it; the CLI quotes the console's French labels and passes on the French `why`s, so a lint cannot tell.)
- **A brick's rules are pure; its adapters touch the outside.** A file of a brick or module that touches nothing outside (the ledger,
  a file, a process, the network) is under a purity contract (`[tool.importlinter]`), so that it stays so; the others are its
  adapters, declared in `ADAPTERS` (core/tests/test_architecture.py). A view is pure: what it shows is read by the service, which
  hands it over. `test_every_file_of_a_brick_is_an_adapter_or_pure` holds it, and `lint-imports` the contracts.
- **An interface is what its callers use.** Every name a brick or module exports (`__all__`) and every public verb of its service
  has a user in production code outside it; a view nested in another needs no export of its own. What only the tests use is listed in
  `FOR_TESTS` and `VERBS_FOR_TESTS` (core/tests/test_architecture.py), with why: lists that only shrink.
  `test_every_name_and_verb_of_an_interface_has_a_user_outside` holds it.
- **Tests for everything.** A change to a brick, the kernel, the CLI, the gateway or the console comes with its tests, in the package
  where it lives, through its interface. Write the test first when you can (`/tdd`). A console presenter's test sits beside it
  (`Columns.test.ts`) and mounts it with `console/test/mount.ts`: props in; what it draws, and the events it emits, out. `pnpm test` runs every
  file in one process: a composable's test opens with `startEach(import.meta.url)` and awaits the `unmount()` of what it mounts (`stop`,
  `console/test/composable.ts`, fails the test that leaves one mounted). `pytest --cov` fails under 95 % of lines and branches.
- **A new brick lives in four places** (ADR 0014, its checklist): `domain/debussy/<brick>/` (exporting `wire` and its `SCHEMA_V1`, called by `build.py` and `schema.py`), `cli/…/<brick>.py`,
  `gateway/…/<brick>.py`, `console/layers/<brick>/`, and its name in the import contracts (`[tool.importlinter]`, core/pyproject.toml).
  `core/tests/test_architecture.py` checks the four places and that the contracts cover the brick: `test_every_brick_is_wired_served_spoken_and_shown`,
  `test_every_brick_is_a_layer_between_the_schema_and_the_kernel`, `test_outside_a_brick_nothing_reaches_its_files`.
- **Orchestrators and presenters in the console.** Only pages call composables with effects (read, poll, act, navigate); a component
  takes props and emits events. What two bricks would both draw is a `components/base/` component. A brick's page draws itself in
  `<AppPage>` and fills its slots (`title`, `meta`, `actions`, its content, an optional `rail` with `rail-label`): the shell gives it the
  whole width, its header, and its rail, a column on a wide screen (its button folds it into a gutter that keeps that button and
  an icon per section, and unfolds it; remembered for every page) and under 1100 px a panel opened from the header; the page wires none of it (ESLint holds it). A rail is made of `BaseFold` sections, each with its `icon` (`nuxt typecheck`
  holds it): a section declares itself to the rail it is drawn in, and the gutter shows it. A layer's composables and utils are auto-imported into every layer: name them after their brick
  (`toCardRequest`, not `toRequest`), or two bricks shadow each other (`nuxt typecheck` catches it). A layer calls no other layer's composable
  or component, which Nuxt would let through without an `import` (ESLint's `debussy/layer-calls` holds it); the session layer's components
  (`<SessionLink>`) are the exception, any layer may draw them. ESLint holds the rest (`core/console/lint/debussy.mjs`, each rule proven in `lint/rules.test.mjs`).
- **One keymap** (ADR 0031). The layout binds the console's keyboard once; a brick binds no key (ESLint's `debussy/one-keymap` holds it):
  its sidebar entry carries its default shortcut (`NavItem.keys`), and a page declares its commands in its meta
  (`definePageMeta({ commands })`: an id, a label, its default keys) and gives them their acts while it is shown (`useCommands`). The
  instance chooses other keys by command id in its `debussy.toml` (`[shortcuts]`, read at each ask: no restart); the palette (`⌘K`,
  `?`) lists the commands of the moment with their keys, the Raccourcis page every command of every page, and edits the instance's choice.
- **No CSS in the console's components.** No `<style>` block and no utility class in a `.vue` file, none in a layer: the look lives in `core/console/app/assets/css/` (`theme/` for the palettes, the styles and the tokens, `components/` for the classes). A palette is one file in `theme/palettes/` (every colour, light and dark) and a style one in `theme/styles/` (the form and textures, no literal colour), each with its entry in `app/utils/appearance.ts`; a palette defines `--sk-docked` in both modes, an opaque colour (no alpha, even for a palette of glass): what is docked at a page's foot hides what scrolls under it (`appearance.test.ts` holds it); a session is shown only through the `components/session/` components (another brick's layer draws `<SessionLink>`), and its page is
  `sessionPath(session)`, by its id, never its name, which archiving frees (ESLint's `debussy/session-link` holds it); ESLint's `vue/no-restricted-block` and `vue/no-restricted-class` hold the rest in a `.vue`, stylelint in the CSS.
- **A brick names only the bricks below it** (ADR 0016). Session names none, nor does Agent above it (ADR 0028): something of another brick is an opaque `<kind>:<ref>`
  it keeps and never reads (its tests use a made-up kind, `ticket:12`). A brick above learns what happened below by reading the lower
  brick's interface in its own pass; the lower brick calls no one up. `test_session_and_agent_name_no_brick_above_them` holds it (the word « lane » too), and so does `test_the_card_names_no_lane` for the Card brick (ADR 0024, D1: a lane tells its cards' orchestrators what they must know of it, the card never names it); the layers contract of `lint-imports` holds the order of the bricks. What a brick tells
  a session names no command of a brick above it: the brick above writes those words and `build.py` hands them down
  (`card.commands_on_board`, ADR 0017 A9, which A12 retired: the first message of a birth carries data and pointers, never a command to act on); `test_a_brick_names_no_command_of_a_brick_above_it` holds it, and `test_a_brick_names_no_option_that_only_a_brick_above_it_takes` its options (read from the CLI's apps; `NAMED_ABOVE` lists what
  still does, a list that only shrinks). What a brick below knows in advance of a brick above (Board the kinds of a card's journal,
  Agent Session's names and efforts) stays theirs: `test_the_words_a_brick_below_knows_in_advance_are_the_brick_aboves` pins it.
- **A domain rule is computed once, in its brick; the edges show it.** When a word of the glossary needs computing (a link, the
  order of what was said, a count), the brick returns it in its view, and the CLI and the console print and draw that view. An edge
  that filters, groups or orders by a rule of the domain is a rule in the wrong place: move it into the brick, test it there. (No guard: the review holds it.)
- **One rendering per thing.** A party (owner, requester, sender, a journal line's actor) crosses every view as `x`, its key, and
  `x_name`, what a person reads (`kernel.caller.key`, `shown`; a brick above Session reads the names with `Sessions.names`); a new
  view reuses them, and the edges show `x_name`. `test_a_party_is_shown_by_its_key_and_its_name_in_every_view` holds it.
- **The console's shapes are generated, never written.** A layer takes its types from `app/utils/gateway.gen.ts`
  (`type X = Schemas["X"]`), generated from the gateway's OpenAPI and never committed: `pnpm typecheck` regenerates it before it
  checks, `pnpm gen:gateway` alone serves the editor. Every model the gateway answers with derives from `kernel.views.View` (a module's
  too), so its type requires every field: `test_every_view_the_gateway_answers_with_says_every_field_is_there` holds it.
- **What the console polls is cheap.** A read that touches files, streams, processes or `git` is a verb of its own (`trace`, not a
  flag on `get`), done with the brick's lock released (the lock guards the connection, nothing else), and the console reads it when
  something changed rather than on every tick. A brick above Session reads it through the reads made for it (`find`, `capacity`,
  `names`), never through `list`, the console's page (counts, capacity, summary): `test_a_brick_above_session_never_reads_the_consoles_page_of_sessions`
  holds that part. The whole suite holds the lock's (core/conftest.py, `test_the_lock_guard_bites`): production code that uses the
  ledger without its lock, or calls the World's runner, board files, GitHub or machine with it held, fails the test that did it.
  `test_what_the_console_polls_touches_nothing_outside_the_ledger` (core/tests/test_polled.py) reads from the console's source every
  route it polls and asks each of the gateway: none opens or lists a file, starts a process or calls an adapter, but those named in
  `TOUCHING`, with why, a list that only shrinks.
- **The console rests when nothing changes.** It stays open all day: a state that lasts (a run, a card at work) is drawn still, an
  animation plays a bounded number of times (stylelint's `declaration-property-value-disallowed-list`; the restart's wait is the one
  loop, named in place). A hidden tab reads and ticks nothing, and a read that answers the same leaves its data as it is, so nothing
  is drawn again (`whileShown`, `keepSame` in `app/utils/polling.ts`): `usePolledRead.test.ts` and `useNow.test.ts` hold it.
- **Exit codes** of the CLI: 0 done (a held message too); 1 not found: what the request names does not exist (or what it needs is not
  there: the instance, the checkout), and `debussy start|stop` failing; 2 invalid: the request is malformed or incomplete, fixing it
  fixes it; 3 refused: a well-formed request that the current state or the caller's rights forbid (a hard gate, a right, a conflict
  with what is there: it exists, a session owns it). A brick raises a `DomainError` of that kind (`kernel/errors.py` holds the rule);
  `cli/…/common.py` (`EXIT`) and `gateway/…/app.py` (`STATUS`: 404, 422, 409) translate it, nowhere else. `test_exit_codes` (cli/tests/test_cli.py) pins `EXIT` and `test_errors_map_to_http`
  (gateway/tests/test_gateway.py) pins `STATUS`; that nowhere else translates is the review's.
- **One ledger, changed by migration.** Every brick's tables live in `runtime/debussy.sqlite`. A schema change is a new SQL constant in
  the brick's `store.py`, exported by its package, and a new entry at the end of `schema.MIGRATIONS`, never an edit of an old one;
  `debussy start` applies what is missing; a migration runs with the foreign keys off, so it may rebuild a table. A write that decides on what it read does both in one `store.transaction()` (BEGIN IMMEDIATE):
  the gateway and a CLI inside a session are two processes on the same file. A table belongs to one brick, whose store alone writes it; another brick references it and reads it in joins. `test_every_brick_is_wired_served_spoken_and_shown` wants each brick's `SCHEMA_V1` in `schema.py`; `test_kernel.py` pins the migrations
  (`test_a_new_file_gets_every_migration`, `test_a_failing_migration_leaves_the_file_at_its_version`, `test_a_transaction_keeps_all_or_nothing`), and an old
  one never edited: `test_a_migration_once_applied_is_never_rewritten` reads each one's fingerprint in `core/domain/tests/schema.lock`, where a new
  migration adds its line. A table written by its store alone: the review holds it.
- **A card's session writes on its own card alone** (ADR 0047). A session whose home (`Cards.home`) is a card is refused (`NOT_YOURS`, exit 3)
  on the write verbs of any other card; reading, creating a card, the Director, the engine and a session of no card are free. Declared,
  never proven (ADR 0018). `test_every_write_is_refused_to_the_orchestrator_of_another_card_and_leaves_the_journal_as_it_was`
  (core/domain/tests/test_card_ownership.py) holds it.
- **A session's sender and requester are derived, never claimed**: the console is the director; inside a session (`DEBUSSY_SESSION_ID`)
  it is that session. Its owner is fixed at creation (by default the calling session, or the Director). A message to a running session
  is queued and read by its next run; an archived session is still woken by a message. Identity is declared, never proven (ADR 0018):
  a right on the caller guards against a mistake, not a hostile session; never present one as a security boundary. `test_inside_a_session_the_caller_is_that_session` (cli/tests/test_card_cli.py) and
  `test_the_caller_is_the_session_that_runs_it` (cli/tests/test_cli.py) hold it. The gateway answers whoever presents the Director's
  session, opened by their login or key (ADR 0027), an obstacle for a session, not a proof; the console's reads carry its cookie,
  during SSR too, and lead back to the door when it is over (`useGateway` in a layer's `use*Api`, never `$fetch`).
  `test_without_a_session_every_route_but_health_and_director_answers_401` (gateway/tests/test_director_gateway.py) holds the door.
- **A commit a person can read.** A subject line of at most 72 characters says what changed; after a blank line, a short body says
  why, when the subject does not. (No guard: the review holds it.)
- **A pull request a person can review.** One concern per pull request, under about 800 changed lines (lockfiles and generated files
  aside). A new brick that would pass it enters as a skeleton in its four places (the architecture test asks for them all at once),
  then grows in stacked pull requests, each a vertical slice through the places it touches. A stack is one branch per slice, each cut
  from the one below and named after the first with the slice's suffix (`<branch>`, `<branch>-board`, `<branch>-card`…); each pull
  request targets the branch below it, the first one `v5`, and they are squash-merged in order, each next one brought up to `v5` by
  merging it (no force push) and retargeted to it. (No guard: the review holds it.)
- **A docstring says what the code cannot.** A module's docstring says what the module is and names its interface; a function's says
  what it is for, or the rule it holds, in a line or two. The code says how. (No guard: the review holds it.)

## Check before you push

```bash
cd core && uv run debussy test
```

It runs, in order, stopping at the first failure (`core/cli/debussy_cli/checkout.py`, `default_steps`: Debussy's own steps, a board's `[[test]]` replacing them for its cards): `uv run ruff check`, `uv run ruff
format --check`, `uv run lint-imports`, `uv run mypy`, `uv run pytest --cov` in `core/`, then `pnpm lint`, `pnpm test`, `pnpm
typecheck` (types generated first), `pnpm e2e` in `core/console/`; run one alone while you work. `ruff` lints and formats (`uv run ruff format` to apply), `lint-imports` holds who may import whom (the contracts are in
`core/pyproject.toml`), `mypy` (strict) checks the types of the three packages and their tests, `pytest --cov` measures lines and
branches and fails under 95 %. `pnpm lint` is ESLint and stylelint, which hold the console's rules
(presenters without effects, no CSS in a `.vue`, a brick's layer apart, colours only through the palettes' tokens; `console/lint/`).
`pnpm test` also runs the tests of the extensions' console layers (`extensions/*/debussy_*/console`), and `pnpm e2e` their e2e (`extensions/*/e2e`), one file at a time: each instance builds the console for the layers it turns on. `pnpm e2e` needs `uv sync` and `pnpm install`; it runs `debussy start`, of the checkout `DEBUSSY_HOME` names (a session of an instance has it on its own clone: set it to the worktree under test) (so the start command is tested too, and builds the console as a real start does: when
its sources or the gateway's address changed since its last build) with a fake
`claude` (`console/e2e/fake-claude.py`) and a real browser, then `debussy stop`. To run Debussy by hand, start it for a dev instance outside the checkout (it
holds none), which runs the checkout's code with no tag: `mkdir ../debussy-dev && cd ../debussy-dev && uv run --project ../debussy/core
debussy instance init --dev`, then `uv sync && uv run debussy start` there, and `uv run debussy stop` from another terminal in the same folder. To stop a test run, kill its PID; never `pkill -f` on a pattern other runs share.

Before merging, run it on the pull request merged with the latest `v5`: two pull requests that each pass alone can fail together (#226 and #231 did). A check that fails now and then is a bug to root-cause, never a reason to re-run until it passes.

## Test frugally

A build session runs the narrowest test first and the machine's capacity is shared: heavy runs are the exception, and they go through the queue.

- Run the targeted test first (the file, the case: `uv run pytest path::test`, `node --test path`); the whole suite
  (`uv run debussy test`) once, before delivering.
- Do not rerun the whole suite for an error already isolated: fix, rerun that test.
- Heavy commands (the full suite, e2e, builds) go through the queue: `debussy test` runs the board's steps and queues the heavy ones; any
  other heavy command, `debussy run -- <command>`. Past two minutes (a tool call has a time limit), `--detach`, then `debussy run wait --id N`.
  Do not start a heavy command bare. `debussy run list` shows what runs and what waits, `debussy host show` how loaded the machine is.
- The queue is a guard against forgetting, not a boundary (ADR 0018): nothing stops a bare `pnpm e2e`, the rule does.
- Concurrency at most 2 (`node --test --test-concurrency=2`); for e2e, one shared browser per file, not one per test, when possible.
- Prefer a unit or integration test when it covers the same thing; e2e for journeys, not for every case.
- Kill the Chromium processes left over (by PID, never `pkill -f` on a shared pattern).
- No automatic retry loop on a flaky test: diagnose it.

## Where the design is

`docs/GLOSSARY.md` (the words; the glossary lives in `docs/`, not at the root), `docs/adr/` (0011 the CLI, 0012 the ledger, 0013 the session module, 0014 the layout: bricks and edges, 0015 the instance, 0016 Session names no brick above it, rules stay in the brick, 0017 the board, 0018 identity is declared, never proven, 0019 the host, 0020 the account, 0021 artifacts, decisions and the card's orchestrator, 0022 the card type, 0023 the card's activity and its progress, 0024 the lane, 0025 the card's page: its course, its artifacts by category and version, the questionnaire, 0026 the sub-session inside the Session brick, 0027 the Director's key and login, 0028 the agent, 0029 arming a card from an issue, 0030 the card type's path, changed by framing, 0031 the keyboard: one keymap, the palette, the instance's `[shortcuts]` and their page, 0032 declared roles: the instance's, completed by a board, translated for Claude Code, 0033 captures, 0034 the board's capacity: who works at once, the others wait their line, 0035 the card's timeline, 0036 the capacity of a state: the cards in excess queue at it, 0037 a state's pause, 0038 the priority: who is served first when sessions wait for a place, 0039 the master's conversations: an agent each, archived as a session, 0040 the stage master: the agent a state names, told each card that enters it, 0041 the routine: a card a board opens by itself, 0042 the agent is an identity: it holds posts, which give it assignments; masters' reliefs and their threshold, 0044 the demand: the Director asks for artifacts for a step ahead, required or optional, 0045 the prototype: an HTML page played in a frame with no origin, whose return the Director confirms, 0047 the own card: a card's session writes on that card alone, 0048 the board's pause: a flag apart, its capacity untouched, what is new held back, 0049 the ceilings of Session: the cap on the runs and the budget, settings of the ledger the Director sets; the BUDGET gate comes after PAUSE and CAPACITY, 0050 the Director's conversations with any agent, from its page, 0051 the post's board: the post model a file takes by its name, `master = false`, the requests, 0052 the queue: the line of the long commands, a board's test steps in its file (`[[test]]`), a brick beside Session (names no brick), a job each, a capacity of 1 by default, the machine's level read through a callback of `build.py`, 0053 the review comment: a comment on a line of the card's branch diff, sent in one batch, 0054 the board's presets: a named set of pace settings its file declares, applied at once, 0055 archiving a card: `[archive]`, its archivist holding the final states' stage master post, the recap kept in the runtime, 0056 the board's repositories: `[[repositories]]`, one by default, the former `[board] repository` read and said to migrate, 0057 the extensions: `[extensions.<name>]` of `debussy.toml`, found by entry point, the core never names one, 0059 the card's pause: put aside by the Director alone, soft (Card only, Session holds nothing back), what is told meanwhile kept and told once on resume, the word `paused` just after `done`), `docs/operating/session-module.md`

and `docs/operating/architecture.md` (the notes that rethink sessions, cards and the layers: they describe the former engine and its
intended shape; the code in `core/` is what exists). The card's life cycle and the swimlanes are in `instance/guildery/departments/ops/` on `main`.

### Session, Card and Board: the map

The three bricks are being defined one after the other (Session, then Card, then Board) on the wayfinder map
[jcbianic/guildery#131](https://github.com/jcbianic/guildery/issues/131): its *Decisions so far* is the state of the design, its tickets
are where each question is settled with the Director. The research notes behind them are in `docs/research/` (the owner model against
the first session CLI: `session-owner-gaps.md`; where the core wires the meaning of the stages: `sens-des-etapes-cable-dans-le-core.md`;
the former engine's supervisors, release circuit and transition rules). A term or a decision settled there lands in `docs/GLOSSARY.md`
or `docs/adr/` through a pull request against `v5`, after the Director confirms it.
`docs/operating/session-module.md` is the former six-verb design: on the verbs, ADR 0013 (amended) wins.

## Agent skills

### Issue tracker

Issues are tracked in GitHub Issues of `jcbianic/debussy`, via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default triage labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `docs/GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
