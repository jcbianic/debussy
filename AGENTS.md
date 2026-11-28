# Working on Debussy

**Pull requests target `next`.** Debussy moves on `next`; `main` holds the published versions only, each a tag `vX.Y.Z`, and a
nightly is a tag `vX.Y.Z-nightly.N` on `next` (ADR 0015, amended 2026-11-14). `legacy` holds the previous engine, frozen. A change
reaches `next` as one squash commit, from a branch rebased on it (see *From a branch to `next`*). This file is the code's contract,
what any contribution must respect; how the instance that develops Debussy works (naming and stacking branches, tests, tags) is its
own (ADR 0061).

**The core does not know git** (ADR 0063). The work being built is the agents': they know git and GitHub, and they clone, branch,
commit, push, open their pull requests and read their issues. Debussy runs none of it and tells an agent no git command: what an
agent does is its file's, pulled from a template. What Debussy cannot hand to an agent (the issues a card is armed from, a pull
request's state, a card's branch diff, its own versions) lives in the module Git, `core/domain/debussy/git/`, and nowhere else.
Before you write a line that touches git or GitHub, ask whether an agent can do it; if it can, the agent does it and the core
doesn't. Two guards and no list of exceptions (`test_the_core_runs_git_only_in_its_module`,
`test_the_core_tells_no_agent_a_git_command`): when one fails, git is leaking back. Remove the leak; don't add an exception.

## What the repository is

`core/` is Debussy; `extensions/` holds the intent of each extension, the template for a new one with its code skeleton, and the code of those that have one (the core's `pytest` also runs `extensions/*/tests`, and holds their import rules: `test_an_extension_s_package_holds_the_import_rules_of_the_core`); an extension is declared by the instance, found by entry point, and **never named by the core** (ADR 0057; `test_the_core_names_no_extension_and_holds_none_of_their_code`); `instance/` holds one folder per instance (`guildery`, `mauricio`), a README each, until each instance has its own repository (ADR 0015: an instance is a repository of its own, with its `debussy.toml` and Debussy as a pinned uv dependency); `docs/` is the glossary, the ADRs and the design notes.
`core/` is ranged by what you look for (ADR 0014): a **domain** made of **bricks** (see `docs/GLOSSARY.md`; **Session**, **Board** and **Card**) and three **edges** that serve it: the CLI, the gateway, the console.

    core/domain/debussy/kernel/         what every brick shares and no brick owns (ADR 0014): who asks, the errors, the clock, the ledger's machinery, the settings; below every brick
    core/domain/debussy/session/        the Session brick, above the kernel (ADR 0016): the runs of a harness for an opaque owner, their ledger, the runners; names no other brick
    core/domain/debussy/agent/          the Agent brick, above Library (ADR 0028): a role held for an owner, played by sessions of its own (ADR 0042)
    core/domain/debussy/cycle/          the module Cycle, beside Agent, below Board and Card (ADR 0065): a board's rules, pure, in its file's words
    core/domain/debussy/library/        the module Library, between Agent and Session, so it may use Git (ADR 0093): what an instance pulls from a repository
    core/domain/debussy/board/          the Board brick, above Agent (ADR 0017, 0065): a board's file (`boards/<id>.toml`), its steward; names no Session, no Git
    core/domain/debussy/card/           the Card brick, above Board (ADR 0014, 0017, 0101): a piece of work to deliver: its board, its state (a word), its journal
    core/domain/debussy/queue/          the Queue brick, beside Session and Host (ADR 0052): the line of the long commands sessions ask to run, a job each; names no brick
    core/domain/debussy/host/           the Host brick, beside Session (ADR 0019): the machine's measures now and their history; names no brick
    core/domain/debussy/artifact/       the module Artefact, beside Session (ADR 0060; not a brick: it names none): what may be deposited on an opaque owner, in which form
    core/domain/debussy/journal/        the module Journal, beside Session (ADR 0062; not a brick: it names none): an owner's append-only lines, read back at a scope
    core/domain/debussy/ids/            the module Ids, beside Session (ADR 0076; not a brick: it names none): the registry of the ids the system emits
    core/domain/debussy/git/            the module Git, beside Session (ADR 0063; not a brick: it names none, no table): what the core still asks of git and GitHub itself
    core/domain/debussy/worksite/       the module Chantier, beside Agent, below Card (ADR 0083; not a brick: it names none, no table): where an owner works, apart from every other
    core/domain/debussy/timing/         the relevé, neither brick nor module (card 162, ADR 0100): the time the instance spends, counted for the agent that optimises; the standard library alone
    core/domain/debussy/schema.py       the one ledger (`runtime/debussy.sqlite`): its migrations, in order, across bricks
    core/domain/debussy/instance/       what Debussy does for the instance (ADR 0015; not a brick, no table): above Card in the layers, names no Card; the runtime is read, not its own
    core/domain/debussy/runtime/        the module runtime, beside Agent (ADR 0064; not a brick: it names none): the Debussy that runs for an instance on this host
    core/domain/debussy/account/        the Account brick, beside Board (ADR 0020): the account of each harness's CLI the sessions run under, the quota's history, the account the instance expects
    core/domain/debussy/build.py        the composition root, above every layer (ADR 0014): opens the ledger, wires each brick, then loads the instance's extensions
    core/cli/debussy_cli/               `debussy`, the typer CLI: a noun per brick, identifiers are options (ADR 0014); each file is named in its package's docstring
    core/gateway/debussy_gateway/       the FastAPI gateway the console relays: a router per brick, the Director's door before every route (ADR 0014, ADR 0027)
    core/console/app/                   the console's shell, Nuxt 4 and Nuxt UI (ADR 0014): layout, door, curtain, Observabilité, keyboard, language, base components, ALL the CSS
    core/console/layers/session/        the Session brick's Nuxt layer (ADR 0016): the Sessions, a tab of Observabilité, and the conversation the other layers draw
    core/console/layers/agent/          the Agent brick's Nuxt layer (ADR 0028): the page Agents, the instance's Library, the tab Missions of Observabilité
    core/console/layers/board/          the Board brick's Nuxt layer (ADR 0017): a board's cards, its team and its rail; the kind `board` of the Library (ADR 0093)
    core/console/layers/card/           the Card brick's Nuxt layer (ADR 0014): a card's page, its rail, its artifacts and its diff, its servers (ADR 0097)
    core/console/layers/host/           the Host brick's Nuxt layer (ADR 0019): the tab Machine of Observabilité, and the header's card
    core/console/layers/queue/          the Queue brick's Nuxt layer (ADR 0052): the tab File of Observabilité
    core/console/layers/instance/       the instance's layer, shaped like a brick's, not one (ADR 0015): its pages, among them the Library's Skins
    core/console/layers/account/        the Account brick's Nuxt layer (ADR 0020): the Compte page, and the tab Quota of Observabilité
    core/console/e2e/probe/             `debussy_probe`, a fake extension with a console layer: what the e2e turns on to prove the model (ADR 0057); not an extension of Debussy
    core/tools/                         the steps of Debussy's own repository that are no package (ADR 0070): `report.py`, the report `debussy test` ends on; its tests in `tools/tests`
    core/tests/                         test_architecture.py (every brick whole, and under the import contracts), the extensions' template; each package has its own tests/

Each file of a package (a brick, a module, the kernel, `timing`, a Python edge) is named in that package's docstring, and each file of the domain's root in `debussy/__init__.py`'s: `test_every_file_is_named_in_its_package_s_docstring` holds it.

Three Python packages in one uv workspace (`debussy`, `debussy-cli`, `debussy-gateway`). A brick is a deep module: outside it (an edge,
another brick, an extension, `build.py`, `schema.py`) only its package is imported (`from debussy.session import Sessions, Tell`),
never its files; the brick wires its own adapters (`wire(ledger, settings)`, reading its variables from `settings.env`), and `build.py`
calls it. The CLI and the gateway are thin: they parse, call the brick, print. The console holds no rule: it
relays the gateway; its pages orchestrate, its components present. Bricks stack: a brick names only the bricks below it, and Session
is at the bottom, with Host and Queue beside it (each names no other); Agent and Account above Session, Board above Agent, Card above Board; the instance's module names Session, Agent, Board and the runtime, never Card, and the runtime names no brick (contracts of `lint-imports`).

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
- **One language per surface.** The console's text is French and English, held in the catalogues `i18n/locales/{fr,en}.json` of each layer
  (the shell, a brick, an extension, the probe), every key under its layer's prefix; French is the reference, the reader chooses (ADR 0082).
  No text is written in a template or a script: `t("key")`, `$t`, `<i18n-t keypath>`, and `tk("key")` where `t()` cannot be called (page meta,
  tables of enums), translated in `useLabel` alone. A util that writes text stays pure: it takes the reader's `Tongue` (`utils/format.ts`, bound by `useTongue()`; `useFormat()` binds the date and duration functions), with no default language: a caller that forgets it does not type; a presenter may bind these three composables, they have no effect. French: a `DomainError`'s `why` (the CLI prints it after its code), whatever the instance
  writes (boards, briefs, journals). English: the CLI's output and help (a command's docstring is its help; sessions read the CLI as much
  as the Director does), identifiers, comments, docstrings, test names, lint messages, commit messages. Error codes (`NOT_FOUND`) stay as
  they are; the ADRs and the glossary keep theirs. Guards: `no-raw-text` (everywhere: no folder is exempt),
  `valid-message-syntax`, `no-dynamic-keys` (except `useLabel`), `debussy/layer-calls` (a layer uses
  its own keys and the shell's), `lint/catalogues.test.mjs` (prefix, the same keys in both languages, each used and each known), `tk`
  at `pnpm typecheck`. (The rest, comments and identifiers, the review holds: the CLI quotes the console's labels and passes on the French
  `why`s, so a lint cannot tell.)
- **A brick's rules are pure; its adapters touch the outside.** A file of a brick or module that touches nothing outside (the ledger,
  a file, a process, the network) is under a purity contract (`[tool.importlinter]`), so that it stays so; the others are its
  adapters, declared in `ADAPTERS` (core/tests/test_architecture.py). A view is pure: what it shows is read by the service, which
  hands it over. `test_every_file_of_a_brick_is_an_adapter_or_pure` holds it, and `lint-imports` the contracts.
- **An interface is what its callers use.** Every name a brick or module exports (`__all__`) and every public verb of its service
  has a user in production code outside it; a view nested in another needs no export of its own. What only the tests use is listed in
  `FOR_TESTS` and `VERBS_FOR_TESTS` (core/tests/test_architecture.py), with why: lists that only shrink.
  `test_every_name_and_verb_of_an_interface_has_a_user_outside` holds it.
- **An interface grows by decision, never by drift.** Each brick's and module's interface, the names its package exports and the public
  verbs of its service, is counted and pinned in `INTERFACE` (core/tests/test_architecture.py): a count that moves fails. Lower the pin
  when the interface shrinks; raise it only in a commit that says why it must grow, which the review weighs.
  `test_an_interface_grows_only_by_decision` holds it.
- **Tests for everything.** A change to a brick, the kernel, the CLI, the gateway or the console comes with its tests, in the package
  where it lives, through its interface: a test imports a brick or a module by its package, never its files, but those listed in
  `REACHED_BY_TESTS` (core/tests/test_architecture.py), with why, a list that only shrinks (`test_a_test_reaches_a_brick_through_its_package`). Write the test first when you can (`/tdd`). A console presenter's test sits beside it
  (`Columns.test.ts`) and mounts it with `console/test/mount.ts`: props in; what it draws, and the events it emits, out. `pnpm test` runs the files
  in a few processes, each its share in one process (`console/scripts/test.mjs`; `TEST_PROCESSES=1`, all in one): a composable's test opens with `startEach(import.meta.url)` and awaits the `unmount()` of what it mounts (`stop`,
  `console/test/composable.ts`, fails the test that leaves one mounted). `pytest --cov` fails under 95 % of lines and branches.
- **A new brick lives in four places** (ADR 0014, its checklist): `domain/debussy/<brick>/` (exporting `wire` and its `SCHEMA_V1`, called by `build.py` and `schema.py`), `cli/…/<brick>.py`,
  `gateway/…/<brick>.py`, `console/layers/<brick>/`, and its name in the import contracts (`[tool.importlinter]`, core/pyproject.toml).
  `core/tests/test_architecture.py` checks the four places and that the contracts cover the brick: `test_every_brick_is_wired_served_spoken_and_shown`,
  `test_every_brick_is_a_layer_between_the_schema_and_the_kernel`, `test_outside_a_brick_nothing_reaches_its_files`.
- **Orchestrators and presenters in the console.** Only pages call composables with effects (read, poll, act, navigate), except `useFormat()`, which has none and which a presenter may call; a component
  takes props and emits events. What two bricks would both draw is a `components/base/` component. A brick's page draws itself in
  `<AppPage>` and fills its slots (`title`, `meta`, `actions`, its content, an optional `rail` with `rail-label`): the shell gives it the
  whole width, its header, and its rail, a column on a wide screen (its button folds it into a gutter that keeps that button and
  an icon per section, and unfolds it; remembered for every page) and under 1100 px a panel opened from the header; the page wires none of it (ESLint holds it). A rail is made of `BaseFold` sections, each with its `icon` (`nuxt typecheck`
  holds it): a section declares itself to the rail it is drawn in, and the gutter shows it: an icon of the gutter opens its section alone in a popover and the rail stays folded (only its head's button unfolds it). A layer's composables and utils are auto-imported into every layer: name them after their brick
  (`toCardRequest`, not `toRequest`), or two bricks shadow each other (`nuxt typecheck` catches it). A layer calls no other layer's composable
  or component, which Nuxt would let through without an `import` (ESLint's `debussy/layer-calls` holds it); the session layer's components
  (`<SessionLink>`) are the exception, any layer may draw them. Every text the Director writes goes through `<BaseComposer>` (its `@` and `#`, its keys, its files; `mode="form"` inside a form: no send button, Enter breaks the line, Ctrl/Cmd+Enter emits `submit`, which the form wires to its own validation): no `<textarea>` nor `<UTextarea>` in a `.vue` but in `base/Composer.vue`, but for a file edited as such (a TOML definition, a `SKILL.md`, an agent's document, a description), which the element marks `data-editor` (ESLint's `debussy/one-composer` holds it). ESLint holds the rest (`core/console/lint/debussy.mjs`, each rule proven in `lint/rules.test.mjs`).
- **One keymap** (ADR 0031). The layout binds the console's keyboard once; a brick binds no key (ESLint's `debussy/one-keymap` holds it):
  its sidebar entry carries its default shortcut (`NavItem.keys`), and a page declares its commands in its meta
  (`definePageMeta({ commands })`: an id, a label, its default keys) and gives them their acts while it is shown (`useCommands`). The
  instance chooses other keys by command id in its `debussy.toml` (`[shortcuts]`, read at each ask: no restart); the palette (`⌘K`,
  `?`) lists the commands of the moment with their keys, the Raccourcis page every command of every page, and edits the instance's choice.
- **The console shows no emitted id** (ADR 0076, card 87). A board or an agent is read by its name: its id (six characters Crockford, emitted by the system) is an address, which `BaseCopyId` copies and the URLs and the CLI keep, never text a person reads. The card's number, a job's, the versions and the words of a vocabulary are not emitted ids. The e2e (`console/e2e/sessions.e2e.test.mjs`, « the console shows no emitted id ») reads the ids of `debussy board list` and `debussy agent list` and fails if one is in the text of the pages Accueil, board, card, Organisation, agent, Sessions, Observabilité and Instance, but where a session is drawn (`[data-session]`, a session's link or row): the sessions' labels (card 87b) lift that exclusion.
- **The console shows the reader's time.** Stamps stay UTC `…Z` in the ledger and the gateway; the console draws them in the browser's zone. Only `app/utils/format.ts` reads a time zone (`Intl`, `timeZone`, the local accessors of `Date`): its functions take the zone as an argument, `useFormat()` binds the reader's, and the server rendering reads it from the cookie `debussy-zone` (one for every instance, as the palette's; the gateway never reads it), which `plugins/zone.client.ts` writes and applies only once the page is hydrated, so both sides draw alike. ESLint's `debussy/time-zone` holds it; a slice of a stamp's string (`at.slice(0, 10)`) it cannot see, and the review holds that. The days of an agent's costs stay UTC, and the axis says so.
- **No CSS in the console's components.** No `<style>` block and no utility class in a `.vue` file, none in a layer: the look lives in `core/console/app/assets/css/` (`theme/` for the palettes, the styles and the tokens, `components/` for the classes). A palette is one file in `theme/palettes/` (every colour, light and dark) and a style one in `theme/styles/` (the form and textures, no literal colour), each with its entry in `app/utils/appearance.ts`; a palette defines `--sk-docked` in both modes, an opaque colour (no alpha, even for a palette of glass): what is docked at a page's foot hides what scrolls under it (`appearance.test.ts` holds it); a session is shown only through the `components/session/` components (another brick's layer draws `<SessionLink>`), and its page is
  `sessionPath(session)`, by its id, never its name, which archiving frees (ESLint's `debussy/session-link` holds it); ESLint's `vue/no-restricted-block` and `vue/no-restricted-class` hold the rest in a `.vue`, stylelint in the CSS.
- **A brick names only the bricks below it** (ADR 0016). Session names none, nor does Agent above it (ADR 0028): something of another brick is an opaque `<kind>:<ref>`
  it keeps and never reads (its tests use a made-up kind, `ticket:12`). A brick above learns what happened below by reading the lower
  brick's interface in its own pass; the lower brick calls no one up. `test_session_and_agent_name_no_brick_above_them` holds it; the layers contract of `lint-imports` holds the order of the bricks. What a brick tells
  a session names no command of a brick above it, and carries data and pointers, never a command to act on (ADR 0017 A12: what an agent is told to do lives in its file, which the instance pulls from a template); `test_a_brick_names_no_command_of_a_brick_above_it` holds it, and `test_a_brick_names_no_option_that_only_a_brick_above_it_takes` its options (read from the CLI's apps; `NAMED_ABOVE` lists what
  still does: the `INVALID TO` refusal of cycle/judge.py, the Director reads it, and the filters the module Git asks GitHub with; a list that only shrinks). What a brick below knows in advance of a brick above (Board and the module Cycle the kinds of a card's journal,
  Agent Session's names and efforts) stays theirs: `test_the_words_a_brick_below_knows_in_advance_are_the_brick_aboves` pins it.
- **A domain rule is computed once, in its brick; the edges show it.** When a word of the glossary needs computing (a link, the
  order of what was said, a count), the brick returns it in its view, and the CLI and the console print and draw that view. An edge
  that filters, groups or orders by a rule of the domain is a rule in the wrong place: move it into the brick, test it there. (No guard: the review holds it.)
- **One rendering per thing.** A party (owner, requester, sender, a journal line's actor) crosses every view as `x`, its key, and
  `x_name`, what a person reads (`kernel.caller.key`, `shown`; a brick above Session reads the names with `Sessions.names`, or with `Assignments.names` when it names no Session, as Board); a new
  view reuses them, and the edges show `x_name`. `test_a_party_is_shown_by_its_key_and_its_name_in_every_view` holds it.
- **The console's shapes are generated, never written.** A layer takes its types from `app/utils/gateway.gen.ts`
  (`type X = Schemas["X"]`), generated from the gateway's OpenAPI and never committed: `pnpm typecheck` regenerates it before it
  checks, `pnpm gen:gateway` alone serves the editor. Every model the gateway answers with derives from `kernel.views.View` (a module's
  too), so its type requires every field: `test_every_view_the_gateway_answers_with_says_every_field_is_there` holds it.
- **What the console polls is cheap.** A read that touches files, streams, processes or `git` is a verb of its own (`trace`, not a
  flag on `get`), done with the brick's lock released (the lock guards the connection, nothing else), and the console reads it when
  something changed rather than on every tick. A read of the ledger is read again when the gateway says the ledger moved (`/changes`,
  ADR 0087), never more often than its period and at the latest every 30 s; a read of a route `TOUCHING` names says `outside: true` and keeps its period, and no other
  does (`test_a_polled_read_outside_the_ledger_says_so_and_only_it_does`). A brick above Session reads it through the reads made for it (`find`, `capacity`,
  `names`), never through `list`, the console's page (counts, capacity, summary): `test_a_brick_above_session_never_reads_the_consoles_page_of_sessions`
  holds that part. The whole suite holds the lock's (core/conftest.py, `test_the_lock_guard_bites`): production code that uses the
  ledger without its lock, or calls the World's runner, board files, GitHub or machine with it held, fails the test that did it.
  `test_what_the_console_polls_touches_nothing_outside_the_ledger` (core/tests/test_polled.py) reads from the console's source every
  route it polls and asks each of the gateway: none opens or lists a file, starts a process or calls an adapter, but those named in
  `TOUCHING`, with why, a list that only shrinks.
- **The console rests when nothing changes.** It stays open all day: a state that lasts (a run, a card at work) is drawn still, an
  animation plays a bounded number of times (stylelint's `declaration-property-value-disallowed-list`; the curtain's scene
  (`curtain.css`), shown while the server is out of reach and behind the Director's door (`/login`), is the one place that loops, named in place). A hidden tab reads and ticks nothing, and a read that answers the same leaves its data as it is, so nothing
  is drawn again (`whileShown`, `keepSame` in `app/utils/polling.ts`): `usePolledRead.test.ts` and `useNow.test.ts` hold it.
- **Exit codes** of the CLI: 0 done (a held message too); 1 not found: what the request names does not exist (or what it needs is not
  there: the instance, the checkout), and `debussy start|stop` failing; 2 invalid: the request is malformed or incomplete, fixing it
  fixes it; 3 refused: a well-formed request that the current state or the caller's rights forbid (a hard gate, a right, a conflict
  with what is there: it exists, a session owns it). A brick raises a `DomainError` of that kind (`kernel/errors.py` holds the rule);
  `cli/…/common.py` (`EXIT`) and `gateway/…/app.py` (`STATUS`: 404, 422, 409) translate it, nowhere else. `test_exit_codes` (cli/tests/test_cli.py) pins `EXIT` and `test_errors_map_to_http`
  (gateway/tests/test_gateway.py) pins `STATUS`; that nowhere else translates is the review's.
- **One ledger, changed by migration.** Every brick's tables live in `runtime/debussy.sqlite`. A schema change is a new SQL constant in
  the brick's `store.py`, exported by its package, and a new entry at the end of `schema.MIGRATIONS`, never an edit of an old one;
  `debussy start` applies what is missing, and only it (`build.init_ledger`, at a start or a restart, the services down): any other opener
  refuses a ledger behind its code (`LEDGER_BEHIND`), so a branch's code run where an instance's ledger is never migrates it under the
  Debussy that runs (`test_a_ledger_behind_the_code_is_migrated_by_init_ledger_alone`); and an instance that installs its Debussy (a `.venv`
  in its folder) has its ledger migrated by that one alone, a checkout's start refused (`LEDGER_NOT_ITS_DEBUSSY`, `build.its_own_debussy`); a migration runs with the foreign keys off, so it may rebuild a table. A write that decides on what it read does both in one `store.transaction()` (BEGIN IMMEDIATE):
  the gateway and a CLI inside a session are two processes on the same file. A table belongs to one brick or one module of the domain (ADR 0060), whose store alone writes it; another brick references it and reads it in joins. `test_every_brick_is_wired_served_spoken_and_shown` wants each brick's `SCHEMA_V1` in `schema.py`; `test_kernel.py` pins the migrations
  (`test_a_new_file_gets_every_migration`, `test_a_failing_migration_leaves_the_file_at_its_version`, `test_a_transaction_keeps_all_or_nothing`), and an old
  one never edited: `test_a_migration_once_applied_is_never_rewritten` reads each one's fingerprint in `core/domain/tests/schema.lock`, where a new
  migration adds its line. A table written by its store alone: the review holds it.
- **The core does not know git** (ADR 0063; the callout at the head of this file). Only the module Git (`debussy.git`) runs `git` or
  `gh` or reads a tree's `.git`; the domain, the CLI and the gateway outside it, and the console, run neither (no command, no shell
  string, no git library, no `child_process`): `test_the_core_runs_git_only_in_its_module`. No string of the domain, the CLI or the
  gateway names a git or gh command to anyone, an agent or the Director (a docstring aside); the agent's template says how it works with
  git: `test_the_core_tells_no_agent_a_git_command`. Neither guard has a list of exceptions, and neither gets one. A third holds the arguments of the verbs the module has (`head`, `tags`: no `rev-parse --short`, no `ls-remote` composed outside it): `test_the_core_composes_no_argument_of_a_verb_the_module_git_has`; it is narrow while the dev mode lives (`commits` composes the rest through `run`) and widens when it goes.
- **The core reads no name it made** (card 58). A name (`steward-<board>.2`, `stage-<id>-<state>`) is composed for an address and never read back: what it was made of is recorded where it is born (an assignment's `thread`, a post board's `for`). No split or prefix test on a `.name`, no `.name` compared with an f-string: `test_the_core_reads_no_name_it_made`, no list of exceptions.
- **The core declares no agent and tells none what to do** (ADR 0017 A12, ADR 0032). The core carries the mechanism (posts, rotation, templates), not an identity or an instruction: an agent is the instance's file, a post with no file is served by a generic agent and the instance's attention says which template to pull (`debussy instance agents list|pull|diff|check`). A message of the core carries data and pointers (`Relis-la : debussy card show --id n`), listed by file in `IN_RUN`. `test_the_core_declares_no_agent` holds the declarations, `test_the_core_names_no_command_to_an_agent` the commands (`IN_RUN`, and `STILL_SAID`, what still leaves for a template: both only shrink; and `PERMISSIONS`, the verbs an agent is denied, given to Claude Code as tools its agent never has and told to none (`card.DENIED`, ADR 0065 D6): a list that only shrinks), `test_an_agents_version_does_not_move_when_only_the_package_changes` the versions, `test_every_template_cites_commands_this_cli_has` the templates.
- **The work carries no context of the instance** (ADR 0075). What Debussy launches for an agent (a session's process, a job's command, a
  step `debussy test` or `debussy run` runs in line) gets its caller's environment less `DEBUSSY_HOME`, `DEBUSSY_INSTANCE`,
  `DEBUSSY_RUNTIME` and the keys of `.env.local` (`kernel.work.CONTEXT`), and the launcher first on its PATH: an agent's `debussy` reaches
  the instance through it, the code it builds (Debussy's own on a branch) does not. Every launch goes through `Work.env`; a new place that
  launches work does too. A card's server (ADR 0097) is stricter, launched from the gateway: no `DEBUSSY_*` at all and no launcher or
  virtualenv `bin` in its PATH (`Work.apart`), held by `test_a_server_carries_no_debussy_variable_and_finds_no_launcher`. `test_a_run_carries_no_context_of_the_instance_and_finds_its_launcher_first`,
  `test_a_job_carries_no_context_of_the_instance_and_finds_its_launcher_first`, `test_a_step_run_here_carries_no_context_of_the_instance_and_finds_its_launcher_first`
  and `test_under_a_job_a_command_run_in_line_carries_no_context_of_the_instance` hold the four places; `test_a_branch_s_code_run_in_the_work_finds_no_instance` (#610)
  the reason. Declared, never proven (ADR 0018).
- **A card's session writes on its own card alone** (ADR 0047). A session whose home (`Cards.home`) is a card is refused (`NOT_YOURS`, exit 3)
  on the write verbs of any other card; reading, creating a card, the Director, the engine and a session of no card are free. Declared,
  never proven (ADR 0018). `test_every_write_is_refused_to_the_handler_of_another_card_and_leaves_the_journal_as_it_was`
  (core/domain/tests/test_card_ownership.py) holds it.
- **The Director is asked, never compared** (ADR 0102). A Director is anonymous (`DIRECTOR`) or named (`director("alice")`, key
  `director:alice`): an equality with `DIRECTOR` or `"director"` is true for the first and silently false for the second. The domain, the
  CLI and the gateway ask `is_director(...)` (`kernel.caller`), the console `isDirectorKey` (`app/utils/role.ts`).
  `test_the_director_is_compared_only_through_its_predicate` and ESLint's `debussy/director-predicate` hold it; a test written another way
  (`.startswith("director")`) the review holds.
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
  aside); a new brick that would pass it enters as a skeleton in its four places (the architecture test asks for them all at once),
  then grows slice by slice. (No guard: the review holds it.)
- **A docstring says what the code cannot.** A module's docstring says what the module is and names its interface; a function's says
  what it is for, or the rule it holds, in a line or two. The code says how. (No guard: the review holds it.)

## From a branch to `next`

`next`'s history is linear: one commit per pull request, a squash. A change lives on its own branch until then.

1. Cut the branch from the latest `next`: `git fetch origin next && git switch -c <branch> origin/next`.
2. Commit on it, push it, open its pull request against `next`.
3. To take what `next` gained meanwhile, rebase: `git fetch origin next && git rebase origin/next`, then
   `git push --force-with-lease`. A working branch only ever rebases on `next`, never merges it: a merge of `next` into the branch
   tangles its history and the review's diff.
4. Before merging, rebase on the latest `next` once more and run the fast track on that tree, `cd core && uv run debussy test --fast`:
   two pull requests that each pass alone can fail together (#226 and #231 did). A green fast track is all a squash-merge needs;
   the full check (*Check before you push*) is run while the branch is worked on, and on `next`.
5. Squash-merge it; the commit's subject is the pull request's title, read as any commit (*A commit a person can read*).
6. A branch stacked on the one just merged is rebased onto `next`, `git rebase --onto origin/next <old base>`: the squash gave the
   commits below it new ids.

(No guard: the review holds it.)

## Check before you push

```bash
cd core && uv run debussy test
```

It runs, in order, stopping at the first failure (`core/cli/debussy_cli/checkout.py`, `default_steps`: Debussy's own steps, a board's `[[test]]` replacing them for its cards): `uv run ruff check`, `uv run ruff
format --check`, `uv run lint-imports`, `uv run mypy`, `uv run pytest -n auto --cov` in `core/` (pytest-xdist, a worker per core), then `pnpm gen:gateway` (the gateway's types, which the console's tests import), `pnpm lint`, `pnpm test`, `pnpm
typecheck`, `pnpm e2e` in `core/console/`; run one alone while you work. `uv run debussy test --fast` is the fast track, under a minute: the same up to
`pnpm test`, pytest with `-m "not slow"` and no coverage floor (its JUnit file written), no `typecheck` nor `e2e`, then a light `report --fast` (tests, Python complexity, debts: no coverage, no console complexity, no e2e count): it measures the card in a card's session all the same (ADR 0072, amended by card 198). A test that waits on real time (a
timeout, a kill, a whole pytest run) is marked `@pytest.mark.slow` (`--strict-markers`: the marker is declared in `core/pyproject.toml`); the full
suite runs it. Run from a checkout (`cd core && uv run debussy test`), it runs on a temporary runtime of its own, removed at the end: it never touches the instance's ledger, measures nothing (it says so) and refuses `--detach`; the instance's `debussy test` is the one that queues, detaches and measures. Off Linux, the test that reads `/proc` (`test_listeners_finds_the_process_that_listens_on_a_port`) is skipped. After a `nuxt prepare`, or on a fresh clone, run `pnpm typecheck` before `pnpm lint`: `.nuxt/` is stale until then and lint fails on it. `ruff` lints and formats (`uv run ruff format` to apply), `lint-imports` holds who may import whom (the contracts are in
`core/pyproject.toml`), `mypy` (strict) checks the types of the three packages and their tests, `pytest --cov` measures lines and
branches and fails under 95 %. `pnpm lint` is ESLint and stylelint, which hold the console's rules
(presenters without effects, no CSS in a `.vue`, a brick's layer apart, colours only through the palettes' tokens; `console/lint/`).
`pnpm test` also runs the tests of the extensions' console layers (`extensions/*/debussy_*/console`), and `pnpm e2e` their e2e (`extensions/*/e2e`), one file at a time: each instance builds the console for the layers it turns on. `pnpm e2e` needs `uv sync` and `pnpm install`; it runs `debussy start`, of the checkout `DEBUSSY_HOME` names (a session of an instance has it on its own clone: set it to the worktree under test) (so the start command is tested too, and builds the console as a real start does: when
its sources or the gateway's address changed since its last build) with a fake
`claude` (`console/e2e/fake-claude.py`) and a real browser, then `debussy stop`. To run Debussy by hand, start it for a dev instance outside the checkout (it
holds none), which runs the checkout's code with no tag: `mkdir ../debussy-dev && cd ../debussy-dev && uv run --project ../debussy/core
debussy instance init --dev`, then `uv sync && uv run debussy start` there, and `uv run debussy stop` from another terminal in the same folder. To stop a test run, kill its PID; never `pkill -f` on a pattern other runs share.

A check that fails now and then is a bug to root-cause, never a reason to re-run until it passes. Heavy runs share the machine: `debussy test` queues its heavy steps, and any other heavy command goes through `debussy run -- <command>`.

## Where the design is

`docs/GLOSSARY.md` (the words; the glossary lives in `docs/`, not at the root), `docs/adr/` (0011 the CLI, 0012 the ledger, 0013 the session module, 0014 the layout: bricks and edges, 0015 the instance, 0016 Session names no brick above it, rules stay in the brick, 0017 the board, 0018 identity is declared, never proven, 0019 the host, 0020 the account, 0021 artifacts, decisions and the card's handler, 0022 the card type, 0023 the card's activity and its progress, 0025 the card's page: its course, its artifacts by category and version, the questionnaire, 0026 the sub-session inside the Session brick, 0027 the Director's key and login, 0028 the agent, 0029 arming a card from an issue, 0030 the card type's path, changed by framing, 0031 the keyboard: one keymap, the palette, the instance's `[shortcuts]` and their page, 0032 declared roles, now agents: the instance's, translated for Claude Code (its completion by a board and its function go with ADR 0067), 0033 captures, 0034 the board's capacity: who works at once, the others wait their line, 0035 the card's timeline, 0036 the capacity of a state: the cards in excess queue at it, 0037 a state's pause, 0038 the priority: who is served first when sessions wait for a place, 0039 the steward's conversations: an agent each, archived as a session, 0040 the stage steward: the agent a state names, told each card that enters it, 0041 the routine: a card a board opens by itself, 0042 the agent is an identity: it holds posts, which give it assignments; stewards' reliefs and their threshold, 0044 the demand: the Director asks for artifacts for a step ahead, required or optional, 0045 the prototype: an HTML page played in a frame with no origin, whose return the Director confirms, 0047 the own card: a card's session writes on that card alone, 0048 the board's pause: a flag apart, its capacity untouched, what is new held back, 0049 the ceilings of Session: the cap on the runs and the budget, settings of the ledger the Director sets; the BUDGET gate comes after PAUSE and CAPACITY, 0050 the Director's conversations with any agent, from its page, 0051 the post's board: the post model a file takes by its name, `steward = false`, the requests, 0052 the queue: the line of the long commands, a board's test steps in its file (`[[test]]`), a brick beside Session (names no brick), a job each, a capacity of 1 by default, the machine's level read through a callback of `build.py`, 0053 the review comment: a comment on a line of the card's branch diff, sent in one batch, 0054 the board's presets: a named set of pace settings its file declares, applied at once, 0055 archiving a card: `[archive]`, its archivist holding the final states' stage steward post, the recap kept in the runtime, 0056 the board's repositories: `[[repositories]]`, one by default, the former `[board] repository` read and said to migrate, 0057 the extensions: `[extensions.<name>]` of `debussy.toml`, found by entry point, the core never names one, 0059 the card's pause: put aside by the Director alone, soft (Card only, Session holds nothing back), what is told meanwhile kept and told once on resume, the word `paused` just after `done`, 0060 the artifact has its table: a deposit is a thin line of its owner's journal, the event, and a row of `artifacts`, the thing, at the same place; the module Artefact, below Board, 0061 the guidelines: the repository keeps its contract (the map, the rules and their guards, the check), the instance that develops Debussy keeps its way of working; 0062 the journal is a module: one table for the lines of any owner (`<kind>:<ref>`), one sequence of places, never rewritten; Card's lines handed over at their places, the board's at its need; 0063 the core does not know git: what an agent can do (clone, init, say a capture's commit) it does, the rest (issues and pull requests through `gh`, a branch's diff, Debussy's own versions) is the module Git's alone; 0064 the runtime: the Debussy that runs on a host, apart from the instance; it updates, restarts and rolls back on its own, keeps the instance's repository aligned fast-forward only, writes what it went through in its journal, which the instance reads; 0065 the board above the card: the card a free record, the board judges after (a card it does not admit is stray, told to an agent who puts it back) and does the flight control; one agent per board, its Board Steward; the Director decides and writes no line himself; the module Cycle, the rules of a cycle, below Card; the dev mode goes, the nightly channel takes its place; and on 0015, amended 2026-11-14: an instance's channel, `stable` or `nightly`, the nightlies `vX.Y.Z-nightly.N`, and Debussy moving on `next`, `main` fast-forwarded to each published version; 0066 the skills of an agent: the libraries the instance plugs in, installed on an agent; 0067 the agent simplified: an identity and nothing else, the kind of a post read from the key that declares it, a post's brief instead of a board's complement of an agent, a template only a model copied once, 0069 the parent card: an explicit link, one level, 2 to 20 sub-cards (`MAX_SUB_CARDS`, amended 2026-11-23, card 128), `parent` fixed at birth and nothing stored on the mother, one transactional verb `split`, done before the Go, the board (not the core) says what a parent card is, the condition `{ children = "ended" }`; amended 2026-11-24, card 163: `[split] parent = "<type>"`, the type a split gives the parent card in its transaction, and the watch counting no parent card whose sub-cards still work as stalled; amended 2026-11-24, card 160: a parent card's fold, the reader's alone, in a cookie per board, 0071 no hierarchy: `reports_to` removed, an open delegation bounded by the chain of owners, the departments a label, 0072 the measure of a card: a `measured` line of its journal, computed by Debussy, the repository's report of named numbers read in no tool's format, observed with no threshold for 4 weeks, 0073 the handler: the name of a card's post, the policy to rename a kind of post (the former key read one version and said, no alias, stored values migrated not the journal, `Former` in the kernel, `Posting`), 0074 the steward: the one word for the four posts of the instance, the board, a stage and a task, one `steward` key at each scope, `[priority] posts`, the ids of the posts' boards kept as stored keys, 0075 the environment of a card's work: no context of the instance in what Debussy launches for an agent, the instance reached through its launcher; the orchestrator outside the card's code; a work folder per card where its delegations start, 0077 the instance's library of skills: a skill pulled is a pin of `skills.toml`, committed, downloaded in the runtime; its update read and applied by the Director; a skill of the instance in its `skills/`, written there or made its own; a folder no longer a library; the page Skills), 0078 the targets of a board: `[targets]` in its file, indicative figures by type and by state, the rule of the gap a value of the module Cycle, 0080 the attachments of a card: kept where their text is kept, `Attachment` read as base64 in JSON, `GET /cards/{id}/files/{name}`, 0081 reword a draft: an agent proposes, the Director decides; the brick Agent, `reword:<surface>`, template `reword`, nothing sent, 0082 the localized console: one catalogue per layer under its prefix, `@nuxtjs/i18n` with no language in the URL, the reader's language by a cookie of the instance then the instance's, `tk` and `useLabel`, the guards that keep a text out of a template, 0085 the quota's pace: burn or follow the target on a window, set by the Director in the quota's popover, the soft gate `PACE` after `BUDGET` read through one callback, Account's pass before Session's, an unknown or stale quota lets through, 0086 the use of the console: an extension that traces it on the machine, the Director's act alone handing a digest to an agent; the core only offers `onConsoleEvent`, `data-surface` and a fold's `name`, and an engagement: a literal `data-test` and a fold's name are read in production, renaming one cuts a series, 0087 the console told when the ledger changed: a stream (`/changes`, not a WebSocket) that says the ledger moved, not what; the console's reads of the ledger read again then, never more often than their period and at the latest every 30 s, those outside it on their period), 0088 the templates pulled from a repository: the instance's library, the upstream, the avatar and the agent a source offers), 0089 the party of a card: an agent under one parent makes one party, its key its oldest mission's (`assignment:<id>`), `owner` its parent party's key, the same agent under two parents two parties linked by `also`, 0090 the harness: a session runs on a CLI of its own (Claude Code, Mistral Vibe), the Kit it is given in the words of no harness, one adapter each in Session; replaces ADR 0009 D24, `docs/operating/session-module.md`, 0102 the named Directors: `director(login)`, key `director:<login>`, `is_director` and never an equality, `cards.director`, `seen` and `STALE` (card 222, in three tickets); 0092 the outcome of a conversation: `assignments.outcome` (`done`, `dropped`) set by `Assignments.close`, which archives its sessions first, read only while it is archived, cleared by a message; amends 0039 D2 and 0050 D1

and `docs/operating/architecture.md` (the notes that rethink sessions, cards and the layers: they describe the former engine and its
intended shape; the code in `core/` is what exists). The card's life cycle and the swimlanes are in `instance/guildery/departments/ops/` on `v4`.

### Session, Card and Board: the map

The three bricks are being defined one after the other (Session, then Card, then Board) on the wayfinder map
[jcbianic/guildery#131](https://github.com/jcbianic/guildery/issues/131): its *Decisions so far* is the state of the design, its tickets
are where each question is settled with the Director. The research notes behind them are in `docs/research/` (the owner model against
the first session CLI: `session-owner-gaps.md`; where the core wires the meaning of the stages: `sens-des-etapes-cable-dans-le-core.md`;
the former engine's supervisors, release circuit and transition rules). A term or a decision settled there lands in `docs/GLOSSARY.md`
or `docs/adr/` through a pull request against `main`, after the Director confirms it.
`docs/operating/session-module.md` is the former six-verb design: on the verbs, ADR 0013 (amended) wins.

## Agent skills

### Issue tracker

Issues are tracked in GitHub Issues of `jcbianic/debussy`, via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default triage labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Performance

To find where the time goes and to prove a gain, `debussy timing top --json` and `docs/agents/performance.md`.

### Domain docs

Single-context: `docs/GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
