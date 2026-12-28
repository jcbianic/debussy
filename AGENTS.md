# Working on Debussy

**Pull requests target `next`.** Debussy moves on `next`, one squash commit per pull request (*From a branch to `next`*); `main` holds
the published versions only, each a tag `vX.Y.Z`, a nightly is a tag `vX.Y.Z-nightly.N` on `next`, and `legacy` holds the previous
engine, frozen (ADR 0015). This file is the code's contract, what any contribution must respect; how the instance that develops
Debussy works (its branches, its tests, its tags) is its own (ADR 0061).

**The core does not know git** (ADR 0063). The agents clone, branch, commit, push and open their pull requests; Debussy runs none of it
and tells an agent no git command. What an agent cannot do (the issues a card is armed from, a pull request's state, a card's diff,
Debussy's own versions) lives in the module Git, `core/domain/debussy/git/`, alone. Before a line touches git or GitHub, ask whether an
agent can do it: if it can, the agent does. When `test_the_core_runs_git_only_in_its_module` or `test_the_core_tells_no_agent_a_git_command`
fails, git is leaking back: remove the leak, since neither guard takes an exception.
Debussy writes git in two places only: the instance's own repository, through its module (the draft, ADR 0063 D3), and, in the Director's
clone, the retirement of a delivered card's worktree (`git.retire`, card 554): never forced, no branch touched, `Worksites` its one caller,
named in `RETIRERS`. `test_debussy_writes_git_in_the_instance_repository_alone` holds both.

## What the repository is

`core/` is Debussy. `extensions/` holds each extension's intent, the template for a new one, and the code of those that have one (the
core's `pytest` runs their tests); the core never names an extension (ADR 0057). `instance/` holds one folder per instance until each has
its own repository (ADR 0015). `site/` holds the sources of the public page (GitHub Pages) and its build. `docs/` holds the glossary, the
ADRs and the design notes.

`core/` is ranged by what you look for (ADR 0014): a **domain** made of **bricks** and **modules** (`docs/GLOSSARY.md`), and three
**edges** that serve it: the CLI, the gateway, the console.

    core/domain/debussy/kernel/         what every brick shares and no brick owns (ADR 0014): who asks, the errors, the clock, the ledger's machinery, the settings; below every brick
    core/domain/debussy/session/        the Session brick, above the kernel (ADR 0016): the runs of a harness for an opaque owner, their ledger, the runners; names no other brick
    core/domain/debussy/agent/          the Agent brick, above Library (ADR 0028): a role held for an owner, played by sessions of its own (ADR 0042)
    core/domain/debussy/cycle/          the module Cycle, beside Agent, below Board and Card (ADR 0065): a board's rules, pure, in its file's words
    core/domain/debussy/library/        the module Library, between Agent and Session, so it may use Git (ADR 0093): what an instance pulls from a repository, and what it keeps for its agents
    core/domain/debussy/documents/      the module Documents, beside Artefact and Journal (card 385): the documents an agent keeps (ADR 0068), read and edited from its page
    core/domain/debussy/board/          the Board brick, above Card (ADR 0017, 0065): a board's file (`boards/<id>.toml`), its steward; names no Session, no Git
    core/domain/debussy/card/           the Card brick, above Agent, below Board (ADR 0014, 0065, 0101): a piece of work to deliver: its board, its state (a word), its journal
    core/domain/debussy/queue/          the Queue brick, beside Session and Host (ADR 0052): the line of the long commands sessions ask to run, a job each; names no brick
    core/domain/debussy/host/           the Host brick, beside Session (ADR 0019): the machine's measures now and their history; names no brick
    core/domain/debussy/artifact/       the module Artefact, beside Session (ADR 0060; not a brick: it names none): what may be deposited on an opaque owner, in which form
    core/domain/debussy/journal/        the module Journal, beside Session (ADR 0062; not a brick: it names none): an owner's append-only lines, read back at a scope
    core/domain/debussy/ids/            the module Ids, beside Session (ADR 0076; not a brick: it names none): the registry of the ids the system emits
    core/domain/debussy/git/            the module Git, beside Session (ADR 0063; not a brick: it names none, no table): what the core still asks of git and GitHub itself
    core/domain/debussy/worksite/       the module Chantier, beside Agent, below Card (ADR 0083; not a brick: it names none, no table): where an owner works, apart from every other
    core/domain/debussy/runners/        the module Runners, below Session, above the kernel (ADR 0106; no brick named): the register of the runners, the Hub's among them, and their orders
    core/domain/debussy/timing/         the relevé, neither brick nor module (card 162, ADR 0100): the time the instance spends, counted for the agent that optimises; the standard library alone
    core/domain/debussy/schema.py       the one ledger (`runtime/debussy.sqlite`): its migrations, in order, across bricks
    core/domain/debussy/plan/           the Plan brick, above Board and Card, beside the instance's module (ADR 0110): intakes, features, dependencies, releases, horizons; arms a card, moves none
    core/domain/debussy/instance/       what Debussy does for the instance (ADR 0015; not a brick, no table): above Board in the layers, names no Card; the runtime is read, not its own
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
    core/console/layers/plan/           the Plan brick's Nuxt layer (ADR 0110): the page Planification, born in regions (ADR 0104)
    core/console/layers/host/           the Host brick's Nuxt layer (ADR 0019): the tab Machine of Observabilité, and the header's card
    core/console/layers/queue/          the Queue brick's Nuxt layer (ADR 0052): the tab File of Observabilité
    core/console/layers/instance/       the instance's layer, shaped like a brick's, not one (ADR 0015): its pages, among them the Library's Skins
    core/console/layers/account/        the Account brick's Nuxt layer (ADR 0020): the Compte page, and the tab Quota of Observabilité
    core/console/e2e/probe/             `debussy_probe`, a fake extension with a console layer: what the e2e turns on to prove the model (ADR 0057); not an extension of Debussy
    core/tools/                         the steps of Debussy's own repository that are no package (ADR 0072): `report.py`, the report `debussy test` ends on; its tests in `tools/tests`
    core/tests/                         test_architecture.py (every brick whole, and under the import contracts), the extensions' template; each package has its own tests/

Each file of a package (a brick, a module, the kernel, `timing`, a Python edge) is named in its package's docstring, and each file of
the domain's root in `debussy/__init__.py`'s (`test_every_file_is_named_in_its_package_s_docstring`).

Three Python packages share one uv workspace (`debussy`, `debussy-cli`, `debussy-gateway`). A brick is a deep module: outside it only its
package is imported (`from debussy.session import Sessions, Tell`), never its files, and it wires its own adapters (`wire(ledger,
settings)`), which `build.py` calls. The CLI and the gateway parse, call the brick and print; the console relays the gateway, its pages
orchestrate and its components present. Bricks stack, each naming only those below it: Session at the bottom with Host and Queue beside
it, Agent and Account above Session, Card above Agent, Board above Card (which reads its board through a port, `card/board.py`, until
the pass is Board's: ADR 0065); Plan above Board, beside the instance's module, naming Card and Board, and reading the runners' register, named by none (ADR 0110); the instance's module names Session, Agent, Board and the
runtime, never Card (contracts of `lint-imports`).

## How to design

- **Frugal.** The smallest implementation that does today's job: an option, a layer, a seam or a dependency arrives with its second
  use, not before. Prefer deleting to adding, and the standard library to a new package.
- **Domain-driven.** Code speaks the words of `docs/GLOSSARY.md`. A **brick** is a bounded context: its words, rules and ledger stay
  inside it, and the rest of Debussy reaches it through its interface. Sharpen a word or record a hard-to-reverse decision with
  `/domain-modeling`.
- **Deep modules.** A small interface over a lot of behaviour, a seam only where two adapters exist, tests through the interface.
  Design and review them with `/codebase-design`.

## Rules

Each rule names what holds it: a test, a lint rule or a contract. A new rule comes with its guard; a rule nothing can hold says so, and
the review holds it. A list of exceptions a guard reads (`ADAPTERS`, `FOR_TESTS`, `TOUCHING`…, in `core/tests/test_architecture.py`)
says why for each entry, and only shrinks.

- **An extension takes of the core only its part** (ADR 0057, card 515). `core/domain/debussy/interface.json` lists the names an extension's package may import of the core and the members of the `Debussy` it is handed, down to the verb; a name enters by a commit that says why, leaves by an amendment of ADR 0057. `test_an_extension_takes_of_the_core_only_its_part`, `test_every_name_the_core_offers_exists`, `test_the_offered_part_guard_bites`.
- **Every verb of an edge has its contract case.** A brick's behaviour is proved once, by its own tests; the CLI and the gateway each prove they are wired to it with one case a verb. `test_every_verb_has_a_contract_case`.
- **The edges' tests grow by decision.** Each file of `core/cli/tests/` and `core/gateway/tests/` has its line count pinned (`EDGE_TESTS`); a file that grows raises its pin in a commit that says why, one that shrinks lowers it. `test_the_edges_tests_grow_only_by_decision`.
- **A pull request that makes the core refuse what a published version read writes its note.** The note goes in
  `core/domain/debussy/runtime/notes.toml` (what is refused, the gestures one by one, how to check; the `version` is the first one, in the
  order of versions, above every version that still reads the form), and the refusal points to `debussy update notes`. Nothing but the review
  holds it (ADR 0064, amendment of card 455): without it the command empties at the next break.
- **Debussy only.** The core (its packages, commands, `DEBUSSY_*` variables, UI and docs) names Debussy and nothing else; an instance's
  name lives under `instance/` alone. `test_the_core_names_no_instance`; the rest, the review.
- **One language per surface.** The console speaks French and English through each layer's catalogues (`i18n/locales/{fr,en}.json`,
  every key under the layer's prefix, French the reference; ADR 0082): a template or a script writes no text, only `t("key")`, `$t`,
  `<i18n-t keypath>`, or `tk("key")` where `t()` cannot be called, and a util that writes text takes the reader's `Tongue`. French is
  for a `DomainError`'s `why` and whatever the instance writes; English for the CLI's output and help, identifiers, comments,
  docstrings, test names and commits. ESLint (`no-raw-text`, `no-dynamic-keys`, `debussy/layer-calls`…), `lint/catalogues.test.mjs`
  and `pnpm typecheck`; comments and identifiers, the review.
- **A brick's rules are pure; its adapters touch the outside.** A file of a brick or module that touches nothing outside (the ledger, a
  file, a process, the network) is under a purity contract; one that does is listed in `ADAPTERS`. A view is pure: the service reads,
  the view shows. `test_every_file_of_a_brick_is_an_adapter_or_pure`, `lint-imports`.
- **An interface is what its callers use.** Every name a package exports and every public verb of its service has a user in production
  code outside it; what only the tests use is in `FOR_TESTS` or `VERBS_FOR_TESTS`. The relevé (`timing`) is held as a
  brick is, here and in the three rules below. Nor does any name a module of the domain, the CLI or the gateway binds stay without a
  reader in production, exported or not (`NAMED_BY_TESTS` aside). `test_every_name_and_verb_of_an_interface_has_a_user_outside`,
  `test_every_name_of_a_module_has_a_user`.
- **An interface grows by decision, never by drift.** Each interface's size, the names its package exports and its verbs (the public
  methods of every class a caller reaches: one it exports, one such a class holds in a public attribute or returns, and so on; views and
  Protocols aside), is pinned in `INTERFACE`: lower the pin when it shrinks, raise it only in a commit that says why it must grow.
  `test_an_interface_grows_only_by_decision`.
- **Tests for everything.** A change to a brick, the kernel, an edge or the console comes with its tests, in its package, through its
  interface: a test imports a package, never its files, but those in `REACHED_BY_TESTS` (`test_a_test_reaches_a_brick_through_its_package`).
  Write the test first when you can (`/tdd`). A console presenter's test sits beside it (`Columns.test.ts`) and mounts it with
  `console/test/mount.ts`; a composable's test opens with `startEach(import.meta.url)` and awaits the `unmount()` of what it mounts
  (`console/test/composable.ts`). `pytest --cov` fails under 95 % of lines and branches.
  A test that proves a criterion of its card declares it (`@pytest.mark.proves("309:C1")`; node: the title opens with `309:C1`), so that
  `tools/report.py` carries it to the measure (ADR 0072, card 309); never a criterion of another card (nothing can hold it: the measure only drops the proofs of other cards, the review holds the rule).
- **A new brick lives in four places** (ADR 0014): `domain/debussy/<brick>/` (exporting `wire` and its `SCHEMA_V1`), `cli/…/<brick>.py`,
  `gateway/…/<brick>.py` and `console/layers/<brick>/`, and its name is in the import contracts (`[tool.importlinter]`). It may enter as
  a skeleton in the four and grow slice by slice. `test_every_brick_is_wired_served_spoken_and_shown`,
  `test_every_brick_is_a_layer_between_the_schema_and_the_kernel`, `test_outside_a_brick_nothing_reaches_its_files`.
- **Pages and regions act, presenters present.** Pages and regions (`components/<brick>/<Name>Region.vue`, ADR 0104 D3) alone call
  composables with effects (`useFormat()` has none); a region takes identifiers, acts through its own layer's `use<Brick><Name>` and
  the shell's, never the gateway itself, and binds no key; a test mounts it on the fake gateway (`test/fixtures/Region.test.ts`).
  Any other component takes props and emits events, and what two bricks would both draw is a `components/base/` component. A page draws itself in `<AppPage>` and
  fills its slots, its rail made of `BaseFold` sections with an icon. A layer names its composables and utils after its brick
  (`toCardRequest`) and names nothing of another layer but what that layer's `interface.json` lists (`debussy/layer-calls`). Every text the Director writes goes through
  `<BaseComposer>`, but a file edited as such, marked `data-editor`. ESLint (`core/console/lint/debussy.mjs`, each rule proven in
  `lint/rules.test.mjs`), `nuxt typecheck`.
- **One keymap** (ADR 0031). The layout binds the keyboard once and a brick binds no key: a sidebar entry carries its default shortcut
  (`NavItem.keys`), and a page declares its commands in its meta and gives them their acts with `useCommands`. The instance rebinds them
  by id in its `[shortcuts]`. `debussy/one-keymap`.
- **The console shows no emitted id** (ADR 0076). A board or an agent is read by its name; its id is an address, which `BaseCopyId`
  copies and the URLs and the CLI keep. The e2e « the console shows no emitted id » (`console/e2e/sessions.e2e.test.mjs`).
- **The console shows the reader's time.** Stamps stay UTC `…Z` in the ledger and the gateway. Only `app/utils/format.ts` reads a time
  zone, taken as an argument: `useFormat()` binds the reader's, which the server reads from the cookie `debussy-zone`.
  A component reads no clock: a time said from now is drawn from the `now` its page takes from `useNow()`, the same on the server and
  in the browser. `debussy/time-zone`, the components' `no-restricted-syntax`; a slice of a stamp's string, the review.
- **No CSS in the console's components.** The look lives in `core/console/app/assets/css/` alone: no `<style>` block and no utility
  class in a `.vue`. A palette is one file of `theme/palettes/` (every colour, light and dark, `--sk-docked` opaque) and a style one of
  `theme/styles/` (no literal colour), each with its entry in `app/utils/appearance.ts`. A session is shown only through the
  `components/session/` components (another brick's layer draws `<SessionLink>`), and its page is `sessionPath(session)`, by its id.
  `vue/no-restricted-block`, `vue/no-restricted-class`, stylelint, `appearance.test.ts`, `debussy/session-link`.
- **A brick names only the bricks below it** (ADR 0016). Something of a brick above is an opaque `<kind>:<ref>` it keeps and never reads
  (its tests use a made-up kind, `ticket:12`), and a brick above learns what happened below by reading the lower brick's interface in
  its own pass. What a brick tells a session carries data and pointers, never a command of a brick above (ADR 0017 A12).
  `test_session_and_agent_name_no_brick_above_them`, `lint-imports`, `test_a_brick_names_no_command_of_a_brick_above_it`,
  `test_a_brick_names_no_option_that_only_a_brick_above_it_takes` (`NAMED_ABOVE`),
  `test_the_words_a_brick_below_knows_in_advance_are_the_brick_aboves`.
- **A harness is an adapter, named by it alone** (ADR 0090, D2). A harness is one adapter of the runner's port (`session/<harness>.py`) and,
  if it has an account, one of the account's (`account/<harness>.py`), given to their `wire`. Each says what it is (`Traits`, `About`); a
  rule asks that (`Sessions.harnesses`), never a harness's name. `test_a_harness_is_named_by_its_adapters_alone` (`HARNESS_NAMED`); in the
  console, the review.
- **What stands below the bricks names none.** Artefact, Journal, Chantier and Host know their owner as an opaque key, in their code
  and in their own tests. `test_what_stands_below_the_bricks_names_none` (`APART`).
- **A rule is written once.** Two functions with the same body, names apart, are one rule in two places: what two bricks both need lives
  below both (the kernel, or the lower brick), what two files of a package both need in one of them. `test_no_rule_is_written_twice`
  (`WRITTEN_TWICE`).
- **A domain rule is computed once, in its brick; the edges show it.** An edge that filters, groups or orders by a rule of the domain
  holds a rule in the wrong place: move it into the brick's view and test it there. The review.
- **One rendering per thing.** A party crosses every view as `x`, its key, and `x_name`, what a person reads (`kernel.caller.key`,
  `shown`; above Session, `Sessions.names` or `Assignments.names`), and the edges show `x_name`.
  `test_a_party_is_shown_by_its_key_and_its_name_in_every_view`.
- **The console's shapes are generated, never written.** A layer takes its types from `app/utils/gateway.gen.ts` (`type X =
  Schemas["X"]`), generated from the gateway's OpenAPI by `pnpm typecheck` (`pnpm gen:gateway` alone for the editor) and never
  committed. Every model the gateway answers with derives from `kernel.views.View`.
  `test_every_view_the_gateway_answers_with_says_every_field_is_there`.
- **A page loads in under 200 ms** (ADR 0126). Every page of the console, from the reload or the click that asks for it to the end of the
  first frame where its content can be read: the median of five loads or more, on a machine at rest and an instance of some size. A pull
  request that adds a page, or changes what one reads or draws before its content, gives that figure before and after, measured as
  `docs/agents/performance.md` says (section 7); over 200 ms, it is not merged. The ADR names the cases still over: they get no slower, and
  another enters by an amendment. A test never counts on the machine's pace, so none holds this: the review.
- **What the console polls is cheap.** A read that touches files, streams, processes or git is a verb of its own (`trace`, not a flag on
  `get`), done with the brick's lock released, and read when something changed. A read of the ledger, or of the instance's files the
  gateway's mark stamps (`MARKED`, ADR 0087 amended), is read again when `/changes` says the mark moved, never more often than its period
  and at the latest every 30 s; any other read outside the ledger says `outside: true` and is named in `TOUCHING`. A brick above Session
  reads it through `find`, `capacity` and `names`, never `list`. `test_what_the_console_polls_touches_nothing_outside_the_ledger`,
  `test_a_polled_read_outside_the_ledger_says_so_and_only_it_does`,
  `test_what_a_marked_read_reads_moves_the_mark_and_the_reads_themselves_move_nothing`,
  `test_a_brick_above_session_never_reads_the_consoles_page_of_sessions`, and the lock guard of `core/conftest.py`.
- **An answer is given again only while all it says stands** (ADR 0126). The gateway keeps the answer of every polled read (`KEPT`,
  `gateway/…/kept.py`) at the ledger's mark, but of those that read outside it (`TOUCHING`) or say what no mark does (`ANEW`). So a kept
  route looks at nothing the mark does not, and takes its path, its query and its caller, never the request.
  A page the server draws is given the last answer though the mark moved, and of what no mark tells (`AGO`: the machine, the update) that of
  a moment ago, and reads it again once it lives: never one of before a
  Director's act, nor of a route its page reads `fresh` (`FRESH`). So what a page fixes for the visit (what it pins, what it marks read)
  is read `fresh`, or waits for what the visit asked (`readAnswered`): the review. A page the browser takes from its own copy of it (Back, a
  tab it had put to sleep) reads again all its server drew: a page draws a read's `data` or follows it, never a copy made at setup: the review.
  `test_the_answers_given_again_are_the_polled_reads_whose_all_the_mark_says`, `test_what_a_kept_answer_looks_at_the_mark_looks_at_too`,
  `test_a_kept_answer_says_nothing_of_its_request_but_its_path_its_query_and_the_caller_its_route_takes`,
  `test_a_page_is_drawn_on_no_former_answer_of_what_it_reads_fresh`, `test_kept_gateway.py`,
  the e2e « a page the browser takes from its own copy of it » (`console/e2e/ssr-reads.e2e.test.mjs`).
- **The browser hydrates onto what the server drew.** The console reads through `useRead` (`usePolledRead` builds on it), never
  `useAsyncData` or `useFetch`: on the server, a key read once in a request is not read again in it, so the layout's header and a page
  that read the same key draw one answer, and the payload says it. `debussy/one-read`, `useRead.test.ts`.
- **What the server drew is the page alive** (ADR 0126). Nothing comes, goes, moves or says another thing once a page lives: what the
  window's size or its pointer decides is the sheet's, never a measure the script takes; a `<select>` says its choice by `v-model`, since
  Vue draws no `:value` of one on the server; what the browser alone can read has its place kept, but the issues of the plan's triage, which
  come when GitHub says them. `debussy/select-model`, the e2e « a page alive is what the server drew » (`console/e2e/ssr-reads.e2e.test.mjs`).
- **A page declares what it reads first.** The reads its first screen is drawn from are in its meta (`reads`), each written once, key and
  fetch, in its layer's `<name>Reads.ts`, where the composable that holds it takes it too: the server asks them, behind the layout's, as
  soon as it knows the page (`plugins/first.server.ts`), the browser as soon as the reader rests on a link to it, and one that still holds
  when he arrives is not asked again by a reader that polls. So a key says all that its fetch asks, a key declared is held by a composable
  of the page, and its route costs what a polled one may, or the read says `outside: true` and is asked only of a reader who goes there.
  What stands around every page (the header, the sidebar) holds it for a moment only: the page whose matter it is declares it. And what came
  too late is said to be read (« … »), never to be absent nor refused.
  `useRead.test.ts`, the e2e « what a page declares it reads » and « what comes too late for a page » (`console/e2e/ssr-reads.e2e.test.mjs`),
  `core/tests/test_polled.py`.
- **One voice for a toast.** A toast goes through `useNotify` (`said`, `held`, `failed`, `copy`), which alone calls `useToast` and
  decides how long it stays and how it looks. `debussy/one-toast`, `useNotify.test.ts`.
- **The console rests when nothing changes.** A state that lasts is drawn still and an animation plays a bounded number of times (the
  curtain's scene alone loops); a hidden tab reads and ticks nothing, and a read that answers the same draws nothing again (`whileShown`,
  `keepSame` in `app/utils/polling.ts`). The long lists (`BaseColumns` and its tiles, `BaseJournal`, `BaseJournalToday`, `BaseJournalRhythm`),
  the layout's header and the presenters the Home, board, instance and card pages draw themselves (not their regions) read the page's clock
  through its getter (`clock`, the page's `() => now.value`) in computeds, so a tick of `useNow` that changes no word draws them not
  again; a presenter drawn only while open (a popover, a panel) may take `now`. Stylelint, `usePolledRead.test.ts`, `useNow.test.ts` (the templates of the layout and of those
  four pages read no `now`), the rests of `Columns.test.ts`, `Journal.test.ts`, `CardTile.test.ts` and `useHome.test.ts` (its threads).
- **A gesture is settled within .2 s** (ADR 0126). What it opens, folds or moves is in its place by then: no transition lasts longer, nor the
  move of a page (`--sk-move`), nor an animation that brings a thing or takes it away; a longer one plays only on what is whole meanwhile (a
  flash, a beat). A scroll it asks for lands at once: a smooth one takes .3 to 1.5 s, by how far it goes. Stylelint for the transitions and the
  sheets' scrolls, `debussy/scroll-at-once` for the scripts'; the animations, the review.
- **A gesture leads only who stayed.** One that waits for the gateway, then opens a page, opens it only for a reader who is still on the page
  they made it from: `const go = lead()` (`lead` being `useLead()`, in the setup) notes that page as the gesture is sent, then `await go(path)`
  leads there, or nowhere. A gesture that waits for nothing calls `navigateTo`, and so does the door (`DOOR`). `debussy/lead-who-stayed`,
  `useLead.test.ts`, the e2e « a gesture answered late » (`console/e2e/shell.e2e.test.mjs`); a navigation kept under another name, the review.
- **Exit codes** of the CLI: 0 done; 1 not found (or what it needs is missing: the instance, the checkout), and `debussy start|stop`
  failing; 2 invalid, fixing the request fixes it; 3 refused by the current state or the caller's rights. A brick raises a `DomainError`
  of that kind (`kernel/errors.py`), which `EXIT` (`cli/…/common.py`) and `STATUS` (`gateway/…/app.py`) alone translate.
  `test_exit_codes`, `test_errors_map_to_http`; nowhere else, the review.
- **One ledger, changed by migration.** Every table lives in `runtime/debussy.sqlite` and belongs to one brick or module, whose store
  alone writes it. A schema change is a new SQL constant in its `store.py` and a new entry at the end of `schema.MIGRATIONS`, with its
  fingerprint in `core/domain/tests/schema.lock`, never an edit of an old one; it runs with the foreign keys off, so it may rebuild a
  table. Only `debussy start` migrates (`build.init_ledger`): any other opener refuses a ledger behind its code (`LEDGER_BEHIND`), and
  an instance with a Debussy of its own is migrated by that one alone (`LEDGER_NOT_ITS_DEBUSSY`). A write that decides on what it read
  does both in one `store.transaction()`. `test_kernel.py`, `test_a_migration_once_applied_is_never_rewritten`,
  `test_a_ledger_behind_the_code_is_migrated_by_init_ledger_alone`; a table written by its store alone, the review.
- **The core does not know git** (the head of this file). Only `debussy.git` runs `git` or `gh` or reads a tree's `.git`, and composes
  the arguments of its verbs (`head`, `tags`). `test_the_core_runs_git_only_in_its_module`, `test_the_core_tells_no_agent_a_git_command`,
  `test_the_core_composes_no_argument_of_a_verb_the_module_git_has`.
- **The core reads no name it made** (card 58). A name (`steward-<board>.2`) is composed for an address and never read back: what it was
  made of is recorded where it is born. `test_the_core_reads_no_name_it_made`.
- **The core declares no agent and tells none what to do** (ADR 0017 A12, ADR 0032). The core carries the mechanism (posts, reliefs,
  templates), never an identity nor an instruction: an agent is the instance's file, pulled from a template, and a message of the core
  carries data and pointers (`Relis-la : debussy card show --id n`), listed by file in `IN_RUN`; one exception, what a steward that leaves is
  asked to write (ADR 0042, D5 ter). `test_the_core_declares_no_agent`,
  `test_the_core_names_no_command_to_an_agent` (`IN_RUN`, `PERMISSIONS`),
  `test_an_agents_version_does_not_move_when_only_the_package_changes`, `test_every_template_cites_commands_this_cli_has`.
- **What an agent can do, it does** (ADR 0063 D2, card 456). The core reads the current form of the instance's files and refuses the
  old one, saying where. Changing that form is a card of the steward, never a `migrate*` function or command, the ledger's excepted
  (`schema.MIGRATIONS`). `test_the_core_has_no_migration_verb_but_the_ledgers`.
- **The work knows only a URL and a run token** (ADR 0075, amended by card 221). What Debussy launches for an agent (a session, a job, a
  step run in line) goes through `Work.env`: its caller's environment less every `DEBUSSY_*` but `DEBUSSY_TOKEN` and `DEBUSSY_JOB_ID`, less
  `kernel.work.CONTEXT`, with the launcher first on its PATH: `<tmp>/debussy-<uid>-<port>/debussy`, a script of Python's standard library
  whose one constant is the gateway's URL (`Work.url`); it sends each command to `POST /cli`, and the gateway runs the real `debussy` for
  it. A run is launched by a process that knows the gateway's port (`DEBUSSY_GATEWAY_PORT`). A card's server is stricter (`Work.apart`:
  no `DEBUSSY_*`, no launcher). Declared in the subprocess, proved at the door (ADR 0018). `test_the_work_knows_only_a_url_and_a_token`,
  `test_a_job_carries_its_token_and_its_job_and_nothing_else_of_debussy_and_finds_its_launcher_first`, `test_a_step_run_here_carries_no_context_of_the_instance_and_finds_its_launcher_first`,
  `test_under_a_job_a_command_run_in_line_carries_no_context_of_the_instance`, `test_a_server_carries_no_debussy_variable_and_finds_no_launcher`,
  `test_a_branch_s_code_run_in_the_work_finds_no_instance`, `gateway/tests/test_cli_launcher.py`.
- **A card's session writes on its own card alone** (ADR 0047). A session whose home is a card is refused (`NOT_YOURS`, exit 3) the
  write verbs of any other card, but `tell` between a parent card and its sub-cards, either way, never between sisters (ADR 0109), and
  between two cards directly linked by `card block`, either way (card 641). And the link to a parent card (`card parent`) is also posed by
  the handler of the parent card it has and of the one aimed at; a card is born a sub-card (`card create --parent`) only by who may write
  on its parent card (card 642).
  `test_every_write_is_refused_to_the_handler_of_another_card_and_leaves_the_journal_as_it_was`,
  `test_every_write_but_tell_stays_refused_between_a_parent_card_and_its_sub_cards`,
  `test_every_write_but_tell_stays_refused_between_two_linked_cards`.
- **The Director is asked, never compared** (ADR 0102). A Director is anonymous (`DIRECTOR`) or named (`director("alice")`, key
  `director:alice`): an equality with `DIRECTOR` or `"director"` is silently false for the second. The domain, the CLI and the gateway ask
  `is_director(...)` (`kernel.caller`), the console `isDirectorKey` (`app/utils/role.ts`); a gateway route that acts takes `who: Who` and
  hands it to the verb, never `DIRECTOR`. `test_the_director_is_compared_only_through_its_predicate`, ESLint's `debussy/director-predicate`,
  `test_the_gateway_passes_its_caller_to_every_verb_that_takes_one`, `test_the_gateway_names_no_anonymous_director`.
- **A session's sender and requester are derived, never claimed.** Inside a session the caller is that session, proved at the gateway's door by the run token (declared by `DEBUSSY_SESSION_ID` in the
  subprocess it runs); elsewhere, the Director. Identity is proved at the door, never a boundary (ADR 0018): a right on the caller guards against a mistake, and is never a
  security boundary. The gateway answers whoever presents a Director's badge (ADR 0027, ADR 0107): from the network a boundary against a machine that holds no secret, for a session of the hub or a peer never a proof, so the console reads through `useGateway`,
  never `$fetch`. `test_inside_a_session_the_caller_is_that_session`, `test_the_caller_is_the_session_that_runs_it`,
  `test_without_a_session_every_route_but_health_and_director_answers_401`.
- **`debussy help` has three sources, one each** (card 541). The CLI is the reference: a command, an option and what `-h` says are
  read from it, never copied. `docs/GLOSSARY.md` holds the words: `help` prints a definition as written. `core/cli/debussy_cli/help.toml`
  holds the routes (topics, gestures). Move a command or an option a gesture cites: `test_every_template_reads_as_a_command_of_the_cli`
  fails. Move a word's definition: `test_a_topic_holds_the_fingerprint_of_each_definition_it_re_read` names the topic to re-read and the
  `read` value to set once it is. Rename a glossary word a topic cites: `test_every_word_of_a_topic_is_in_the_glossary`. A command's
  behaviour that changes with its name and options unchanged, and the wording of `-h`, no test holds: the review does.
- **A commit a person can read.** A subject line of at most 72 characters says what changed; a short body after a blank line says why,
  when the subject does not. The review.
- **A pull request a person can review.** One concern, under about 800 changed lines (lockfiles and generated files aside). The review.
- **A docstring says what the code cannot.** A module's says what it is and names its interface; a function's says what it is for, or
  the rule it holds, in a line or two. The review.

## From a branch to `next`

`next`'s history is linear: one commit per pull request, a squash. A change lives on its own branch until then.

1. Cut the branch from the latest `next`: `git fetch origin next && git switch -c <branch> origin/next`.
2. Commit on it, push it, open its pull request against `next`.
3. To take what `next` gained meanwhile, rebase: `git fetch origin next && git rebase origin/next`, then `git push --force-with-lease`.
   A working branch only ever rebases on `next`, never merges it: a merge tangles its history and the review's diff.
4. Before merging, rebase on the latest `next` once more and run the fast track on that tree, `cd core && uv run debussy test --fast`:
   two pull requests that each pass alone can fail together. A green fast track is all a squash-merge needs.
   The pull request's `fast` check (`.github/workflows/ci.yml`) judges two lanes (`debussy test --fast --lane python|console`, one runner each) of that track on the rebased tree, green only when both are, and `next` requires it green on a
   branch that is up to date (`.github/rulesets/`).
5. Squash-merge it; the commit's subject is the pull request's title.
6. A branch stacked on the one just merged is rebased onto `next`, `git rebase --onto origin/next <old base>`.

## Check before you push

```bash
make ci        # the fast track, what the pull request's check runs: cd core && uv run debussy test --fast
make ci-full   # the full track: cd core && uv run debussy test
```

`debussy test` runs Debussy's own steps and stops at the first failure (`default_steps`, `core/cli/debussy_cli/checkout.py`): ruff,
lint-imports, mypy and pytest in `core/`, the console's lint, tests, typecheck and e2e in `core/console/`. Run one alone while you
work. The fast track is under 3 minutes on the CI, in two lanes: no `@pytest.mark.slow` test, no coverage floor, no
e2e. From a checkout it runs on a temporary runtime of its own and measures nothing, its steps side by side (`debussy_cli/abreast.py`): a step
that reads what another writes, or cannot bear its company, says so (`Step.after`). For an instance, one after the other: the queue shares the machine.

- A test that waits on real time (a timeout, a kill, a whole pytest run) or times what it asserts (a cost in µs) is marked `@pytest.mark.slow`.
- After adding or moving a composable or a component, run `pnpm typecheck` before `pnpm lint`, which reads their names in `.nuxt/`: it is stale until then.
- A script of the console that goes through `unlessDone` (`core/console/lint/cache.mjs`) does nothing on the very files it last passed on, and says so: `pnpm gen`, `pnpm lint`, `pnpm typecheck`, `pnpm test`. One that starts reading
  a file outside its `sources` adds it there: the review.
- `pnpm e2e` needs `uv sync`, `pnpm install` and Playwright's Chromium and WebKit (`pnpm exec playwright install chromium webkit`), and runs `debussy start` of the checkout `DEBUSSY_HOME` names: in a session of an
  instance, set it to the worktree under test. It runs several files at once, an instance each (`scripts/e2e.mjs`, `E2E_PROCESSES`), and a file that opens parts (`part(2);`: `sessions`, `ssr-reads`, `layout-shift`) a part at a time: a test there builds on its own part alone.
  Neither its browsers (`launched`) nor its gateways (`cleanEnv`, both in `e2e/env.mjs`) ask anything outside the machine: a service that fails now and then would fail a test with it. And a test never counts
  on the machine's pace: a load returns once the console listens (`launched`), a run is held until the test has seen what it looks for (`[tenu:<path>]`, `e2e/fake-claude.py`), a long list, whose rows come by
  slices (`fromTop`), is whole once the key End is pressed, and a wait on a page gives no limit of its own but those that prove something (`LIMITS`, `e2e/env.unit.test.mjs`).
- `pnpm test` needs Node 22.15 or later: `core/console/test/vue-hooks.mjs` loads the components through `module.registerHooks`. On a fresh clone, run `pnpm gen` first (the gateway's types and Nuxt's): `lint/icons.test.mjs` reads what it writes.
- To run Debussy by hand, start a dev instance outside the checkout: `mkdir ../debussy-dev && cd ../debussy-dev && uv run --project
  ../debussy/core debussy instance init --dev`, then `uv sync && uv run debussy start`, and `uv run debussy stop` from the same folder.
- A check that fails now and then is a bug to root-cause, never a reason to re-run until it passes.
- Heavy runs share the machine: `debussy test` queues its heavy steps, and any other heavy command goes through `debussy run -- <command>`.
  To stop a test run, kill its PID, never a `pkill -f` pattern other runs share.

## Where the design is

`docs/GLOSSARY.md` holds the words. `docs/adr/` holds the decisions, one per file, numbered, the subject in the file's name: read those
that touch the area you work in (`ls docs/adr`); a later ADR or an amendment wins. `docs/operating/` and `docs/research/` are notes on
the former engine and the research behind the decisions: the code in `core/` is what exists.

## Agent skills

### Issue tracker

Issues are tracked in GitHub Issues of `jcbianic/debussy`, via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default triage labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Performance

To find where the time goes and to prove a gain, `debussy timing top --json` and `docs/agents/performance.md`.

### Domain docs

Single-context: `docs/GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
