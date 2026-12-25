"""grammar: a board's file (`boards/<id>.toml`) read into its definition, pure. `parse(text, agents=)` reads it whole into a
`definition.Definition`, or refuses its first mistake with where it is; `starter(name)` is the file a new board starts from. The grammar
below is the one `prompts` gives the session that writes a board.

A **board** says what its cards' states mean: which states exist and in what order, which one a card is born in, whence a card may
enter each and what must hold for it to enter, how the console groups them in columns, its **card types** (what a card of each type
carries: its types of artifact, its **decisions**, the kinds of line of its journal, the **post** of the **handler** it is given,
the agent that makes it move forward), the **repositories** its cards move forward (one by default: the instance's Product unless it names others), its look
(an icon and a colour, to tell it apart at a glance), the post of its **steward**, the agent it owns that watches over it as a whole, the
which of its states are **end states**, how it weighs its cards' **activity** (ADR 0023), and its **routines** (ADR 0041), the cards it opens
by itself at a regular interval, under conditions. The core keeps no meaning of its own: a board is declared by the instance, in a file of its repository (`boards/<id>.toml`),
whose grammar is this module's:

    [board]
    name = "Livraison"                  # required: what the console shows
    description = "…"                   # optional
    icon = "truck"                      # optional: its icon, one of ICONS (default: kanban)
    color = "teal"                      # optional: its colour, one of COLORS (default: none)
    self = true                         # optional: this board is the instance's own, the one that holds its repository (default: false);
                                        # one board at most in an instance
    steward = "chef"                    # optional: its Board Steward's post (default: board-steward, the instance's); a post is one agent;
                                        # its long form says its threshold too: { agents = "chef", threshold = 60, brief = "…" }:
                                        # the threshold in percent of its sessions' context window, over its model's and the instance's
                                        # ([relief]); the brief, the work to do at this post (ADR 0067), told to each agent it gives an
                                        # assignment, after the agent's own brief: the board's text lives here, never in an agent's file
                                        # (the long form of a type's handler says `tunable` too, below: nowhere else)
                                        # `steward = false` says it has none: `board tell` is refused, nobody is woken for it
    recruits = ["architect", "developer"] # optional: the agents of its team beside the holders of its posts (ADR 0079), each declared by the
                                        # instance, none twice; a holder may be listed too, it is one recruit. The key absent says nothing
                                        # of the team; an empty list says the holders alone
    guide = "guides/alpha.md"           # optional: the board's guide (ADR 0121), a Markdown file of the instance, a relative path without `..`: its text
                                        # opens the instructions of every session born under the board, its team's and its cards'. Absent from
                                        # the instance, it is refused; a board of `model = "poste"` has none
    project = "acme/3"                  # optional: its GitHub project, owner/<number> (the number from 1, no leading zero): data the core checks
                                        # and applies nowhere; an agent of the instance sets the status of each state on the card's issue
    model = "poste"                     # optional: the board takes the core's model of a post's board (ADR 0051) whole: its states, its
                                        # type `requete`, no steward. The file then says only name, description, icon and color (and `for`,
                                        # whose requests it holds, which only the core writes); any other key or table is the model's,
                                        # refused (the models: poste)

    [team.architect]                    # optional, one table per agent of the board's team (its posts' holders and `[board] recruits`; another is
                                        # refused): what the board tells this agent, after its guide, in every session it works under the board
    instructions = "…"                  # the text, any length, the board's alone: nothing of another board's reaches this agent. No other key

    [[states]]                          # one or more, in order; a card is born in the first (or in the one marked `start = true`)
    id = "todo"                         # a word: lowercase, digits, _ - (40 at most), what the card's state holds
    label = "À faire"                   # optional (default: the id)
    start = true                        # optional: a card is born in this state (default: the first); one state at most carries it

    [[states]]
    id = "review"
    from = ["doing"]                    # optional: the states a card may come from (default: any)
    when = { decision = "framing" }     # optional: what must hold to enter (default: nothing); a list is all of them
    demandable = ["demo"]               # optional: the artifact types the Director may demand for entering it (default: none, nothing is asked there);
                                        # it applies the demands, as `{ demanded = true }` in its `when` would (added if missing)
    recruits = ["farrenc"]              # optional: the recruits expected in this state (ADR 0079, amended), drawn on the workflow: an intention,
                                        # no right, no one told when a card enters. Each is a holder or listed in `[board] recruits`, none twice,
                                        # and not this state's own stage steward; dismissing one is refused while a state names it
    produces = ["build-plan"]           # optional: the artifact types expected in this state, drawn on the workflow and in `board show --workflow`;
                                        # an expectation, nothing is refused at a deposit. Each is declared once by a card type whose path goes
                                        # through the state; to declare nothing, omit the key
    project_status = "In progress"      # optional: the status the card's issue takes in the project while a card is in this state, one line;
                                        # it supposes `[board] project`, above

    [[states]]
    id = "done"
    end = "success"                     # optional: an end state, a card there is done whatever its sessions do: "success" or "failure"
    fold = true                         # optional: the console shows the cards there folded to a line by default (the reader may unfold one)
    sort = { by = "entered" }           # optional: the order of the cards of this state on the board's page (default: `{}`, the highest number first).
                                        # `activity`: the words of what a card is doing that come first, each a group of its own in this order, the
                                        # others after in one (asks, awaits, running, idle, queued, failed, ...: `Sort.WORDS`); `by`, within a group:
                                        # "newest" (the highest number first, the default) or "entered" (the last entry into the state first, which
                                        # in a delivered state is the latest delivery); e.g. sort = { activity = ["asks", "awaits", "running", "idle"] }
    steward = "promoter"                # optional: its Stage Steward's post, an agent the board owns, told each card that enters (ADR 0040)
    steward_after = "7d"                # optional, with steward: told a card only once it has stayed that long (1m to 7d), not on entry
    steward_relieve_after = 5           # optional, with steward: its steward is relieved once that many cards (an integer from 1) entered
                                        # the state since its birth, when it is at rest, as at its context threshold, whichever comes first;
                                        # its relief starts again from zero (default: none, only the threshold relieves it; ADR 0042, D5)

    [[columns]]                         # optional: how the console groups the states (default: a column per state);
    id = "work"                         # when given, every state is in exactly one column
    label = "Travail"
    states = ["doing", "review"]
    drain = true                        # optional: its header says in hours how long it would take to empty it (its cards times the median working time of a pass, over its places)

    [[types]]                           # the board's card types (none: the board takes no card); a card has one, the first by default,
    id = "idea"                         # which framing may change while the card's state is on the new type's path
    label = "Idée"                      # optional (default: the id)
    handler = "card-handler"            # optional: the Handler's post of this type, the agent each card is given, born with the
                                        # card (default: none); its long form, { agents = "…", tunable = true }, offers the harness, the
                                        # model and the effort at the creation of a card (default: false; this key is the handler's alone)
    states = ["todo", "review", "done"] # optional: its path, the states its cards go through, in the board's order (default: all)
    from = { done = ["review"] }        # optional: replaces the board's `from` for these states, for its cards

    [[types.artifacts]]                 # optional: the types of artifact a card of this type may carry (files deposited on it)
    id = "diff"
    label = "Le changement"
    group = "Revue"                     # optional: the category the console files it under (its tabs, group by group)
    form = "file"                       # optional: file (shown as it is, the default), questionnaire (a TOML of [[questions]],
                                        # each answered by the Director), captures (a proof plan in TOML, then the screenshots it asks for),
                                        # prototype (one self-contained HTML page the console plays in an isolated frame),
                                        # dag (a TOML of [[nodes]], boxes joined by their needs, each with its [[nodes.questions]]; always
                                        # interactive), link (an https address, a PR, a ticket) or server (see below); see the Card brick
    description = "…"                   # optional: what it must hold, free text of 600 characters at most (default: none); the
                                        # handler reads it under the artifact in `board show --card-type`, with a demand and
                                        # with the refusal of an entry that asks for it; `card show` prints it
    optional = true                     # optional (default: false): a card may never carry it; its page shows it from its first deposit,
                                        # and no `when` may ask for it; a decision's `on` may name it (ADR 0021, card 67)
    interactive = "optional"            # optional: never (the default), optional or always (the default of a questionnaire and the only one of a dag): a deposit of
                                        # it, flagged (the deposit's interactive flag) when optional, suspends the verdict until it is
                                        # answered (a questionnaire: every question; else a choice or a note), and the pieces of the
                                        # verdict (its `on`) are deposited again after it
    recipe = "apercu"                   # optional: the id of a [[recipes]] table of the board: the command that produces this artifact (form = "captures"
                                        # or "file", with `{out}`) or serves it (form = "server", see below)
    publish = "revue"                   # optional, and only with form = "link": the id of a [[recipes]] table, the command that publishes the Director's review on
                                        # the pull request (card 545, `{review}` is the file of the review; see below)
    contract = "Critères d'acceptation" # optional, and only with form = "file": the title of the section of its markdown where the criteria of the card's
                                        # contract are written, one bullet each, `- [Cn: test, capture] text` (ADR 0072, card 308); a deposit
                                        # of it is one .md file, refused when that section is absent or a criterion is ill formed
    plan = true                         # optional (default: false), and only with form = "file", in a card type that has an artifact with a `contract`: this
                                        # artifact is the plan whose one ```toml contract block gives each ticket the criteria it carries (ADR 0072, card 311);
                                        # a deposit of it is crossed with the contract's last deposit, and refused when it leaves a criterion with no ticket,
                                        # cites one the contract does not promise, or drops a promised `structure`; at most one per card type
    findings = true                     # optional (default: false), and only with form = "file": this artifact is the review, whose bullets and headings
                                        # that open with `[Rn]` or `[Rn: C3]` are findings, read at the deposit (an `Rn` twice is refused) and, when one names a
                                        # criterion of the contract, contest its row on the card's grid (card 309); at most one per card type
    walkthrough = true                  # optional (default: false), and only with form = "file": this artifact is the walkthrough (card 457), a markdown read at
                                        # the deposit as steps (`## title`, its why, `diff path:from-to` anchors that designate the diff, quoted contexts); at most
                                        # one per card type, and not the plan, the review nor the contract
    handoff = true                      # optional (default: false), and only with form = "file", "link" or "captures": this artifact is what the card hands to
                                        # the team that follows it; a plan cites its last version closed by a green decision (card 424); at most one per card type
    cite = false                        # optional (default: true): the conversation of the card draws an encart under a message that names this artifact (by its
                                        # id, its label or its address); false when its id or label is a common word (« version »), so that only its address cites it
    skill = "demo"                      # optional: the recipe, the name of the skill (installed on the agent, ADR 0066) that knows how to
                                        # produce and deposit this type; the handler reads it under the artifact in `board show --card-type`
    axes = { device = ["mobile", "desktop"], theme = ["clair", "sombre"] }
                                        # optional, and only with form = "captures": the axes a capture's config gives a value on
                                        # (words, up to 4 axes of up to 12 unique values); a capture's config then names every axis, and
                                        # a capture is refused when it does not (default: none, and no capture carries a config)
    default = { device = "desktop", theme = "sombre" }
                                        # optional: the config of reference, a value for an axis (an axis left out takes its first value):
                                        # a capture that names no config is taken in it, and the console opens on it, the others apart

    # A server (form = "server", ADR 0097) is "ready to look at, at this commit": the agent deposits a commit (and a path), the Director
    # launches the dev server on the card's worktree from the page of the artifact, looks at it in a tab, stops it. It cites a recipe
    # of the board (ADR 0099), which says what runs:
    # recipe = "apercu"                                 # required: the id of a [[recipes]] table; its command, folder, repository and delay
    # `recipe` is refused on any other form but captures, file and link.
    # A captures or a file cites a recipe too, which produces its files: `{out}` in its command, a word or inside one, is the folder it
    # leaves them in (ADR 0099); a recipe a server cites has none, and one cited by both is refused. Its `skill` becomes the type's, and
    # the type then declares none of its own.
    # A link may also cite, under `publish = "<id>"`, the recipe that publishes the Director's review on the pull request (card 545): the same
    # rules as for a merge, and one more variable, `{review}`, the file of the review (ADR 0099, amended).
    # A link cites a recipe too (card 471): the command that merges a pull request, which the Director launches from the card, link by link.
    # It runs in the bench of the card, outside any repository, so the recipe has no `cwd`, `repository` nor `ready`, and no `{out}` nor
    # `{port}`; its only variables are `{url}`, `{number}`, `{repository}` (owner/name) and `{card}`. A recipe has one use: one cited by
    # a link is cited by no other form.

    [[recipes]]                         # optional: the commands the board names once, which its artifact types cite (ADR 0099); each is cited
    id = "apercu"                       # a word
    label = "Aperçu de la console"      # optional (default: the id)
    run = "pnpm dev --port {port} --host 127.0.0.1"
                                        # required: the command, split like a [[test]]'s and run WITHOUT a shell; `{port}` is the port
                                        # Debussy asks of the OS (also in PORT): listen on 127.0.0.1:{port}
    cwd = "web"                         # optional: a folder of the repository, relative to its root, never above it
    repository = "api"                  # optional: the id of one of the board's [[repositories]] (default: the default one)
    ready = "3m"                        # optional: how long a server has to answer on its port, 1m to 30m (default: 60 s); refused when
                                        # no server cites the recipe
    skill = "demo"                      # optional: the name of the skill that knows the recipe, the `skill` of the types that cite it

    [[types.decisions]]                 # optional: the decisions taken on a card of this type
    id = "framing"                      # a word
    label = "Verdict de cadrage"        # optional (default: the id)
    on = ["diff"]                       # optional: the artifacts it is taken on (each required one deposited before it may be taken; an
                                        # optional one is covered when deposited, ignored when not)
                                        # (always the Director's: an agent asks for it, never takes it, ADR 0065)
    options = [                         # one or more, at least one green
      { id = "go", label = "Go", green = true },               # green: it opens the condition `{ decision = "framing" }`
      { id = "revise", label = "Réviser", note = true },       # note: it is taken with a note, for the handler
      { id = "drop", label = "Abandonner", closes = true },    # closes: said to whoever decides, never on a green option; the handler
                                                               # closes the card and its pull request, the engine closes nothing
    ]

    [[types.journal]]                   # optional: the kinds of line its journal takes besides the core's, written by `Cards.write`
    id = "question"                     # a word, none of the core's (created, renamed, split, state, archived, unarchived, recap, pruned, artifact, decision, reply, progress)
    label = "Question au Directeur"     # optional (default: the id)
    by = "session"                      # optional: director | session (default: either)

    [[types.journal]]
    id = "answer"
    label = "Réponse du Directeur"
    by = "director"
    answers = "question"                # optional: the kind of this type it answers. A line of that kind waits, and the card awaits the
                                        # Director when he may write the answer (`by`), until a line of this kind names it by its place
                                        # in the journal (its author says which line it answers). Never itself, nor a core kind.

    [activity]                          # optional: how the board weighs its cards' activity (ADR 0023)
    first = "failed"                    # optional: "awaits" (default) or "failed", which a card shows when it awaits the Director
                                        # and its handler failed
    late = 720                          # optional: minutes after which a card awaiting the Director is late (default: never)

    [artifacts]                         # optional: how the cards of the board order their artifacts (card 556); reading order only, no gate
    first = ["review"]                  # optional: the artifact types that come first in each step of a card, in this order, each a type a card
                                        # type declares ([[types.artifacts]]) and named once; the others keep the order of their card type

    [watch]                             # optional: the task stewards, who are told of a card that stopped without a word (ADR 0046)
    steward = "gardien"                 # required: their post (like a state's `steward`)
    stalled = "30m"                     # required: how long a card must have stood still, unexplained, to be told (1m to 7d)
    silent = "45m"                      # optional: how long a card at work may go without a line in its journal, of anyone, before it is
                                        # told (1m to 7d; no key: the board does not watch for it; there is no 0)
    pool = 5                            # optional: the cards each task steward keeps at most (1 to 20; default 5)
    tries = 3                           # optional: the times a stopped card is told to a task steward for one entry in a state, before the
                                        # core asks the Director if nobody did (1 to 5; default 2)

    [lots]                              # optional: what the board says of its lots (ADR 0123, D7 and D8), one key at least
    meaning = "…"                       # optional: what a lot means on this board (a branch, a milestone, a version…), a text of 1200 characters
                                        # at most: told to every new session of the board's team and of its cards, and shown on a lot's page;
                                        # the core creates and checks nothing of it
    steward = "gestionnaire"            # optional with `meaning`: the post (like a state's `steward`) of the steward of the lots, conversations of their
                                        # own per lot (card 598): it reads cards, sets their lot, tells the handlers. None: a message to a lot is refused

    [split]                             # optional: the type of the board's parent cards (ADR 0069): a card that is split becomes one, in the
                                        # same operation, if its state is on that type's path; no `[split]`: a split leaves the card's type
    parent = "large"                    # required: a type the board declares, with a state that reads its sub-cards (`children`) ahead of its
                                        # birth state, in one step (card 418): else the mother would never be woken

    [targets]                           # optional: what the Director expects, figures that are indicative: nothing is refused or held back
                                        # for them, a card beyond one is told to the board's steward (ADR 0078)
    cost = { m = 8, s = 2.5 }           # optional: the most a card of a type should cost, in dollars (above 0), by type id
    lead = { m = "2d" }                 # optional: the longest from a card's birth to its success, by type id (1m to 90d)
    stay = { landing = "15m" }          # optional: the longest a card stays in a state once taken in hand, by state id, never an end state
                                        # (1m to 7d); the wait for the Director and the card's pause do not count
    [targets.usual]                     # optional: the figures the board tracks, one per name: cost, lead, stay, lines, concentration, hotspots,
                                        # coverage, tests, complexity, debts, structure; no message to the steward, the board's page lists them
    coverage = { side = "low", low = 80 }   # side, required: "high", "low" or "both", the side that worries; low, high: optional targets set by
                                        # hand, on that side only, low < high, in the figure's unit: coverage of the patch in %, 80 and not 0.8
    debts = { side = "high" }           # cost, lead and stay are tracked here but take no target: theirs stays in cost, lead and stay above

    [[routines]]                        # optional: a card the board opens by itself, every so often, under conditions (ADR 0041)
    id = "architecture"                 # a word, unique among the routines
    label = "Hygiène d'architecture"    # optional (default: the id)
    every = "30m"                       # required: the interval, 1m to 7d (m minutes, h hours, d days)
    type = "work"                       # optional: the type of the card it opens, one the board declares (default: the first)
    title = "Hygiène d'architecture"    # required: the card's title, one line
    brief = "…"                         # optional: the card's text, what the task asks
    on = false                          # optional: born switched off, it opens nothing until switched on (default: true; with
                                        # `arms`, always: the Director alone switches it on, `on` says nothing)
    [routines.when]                     # optional: what must hold for it to open one, all of it (default: always)
    quota = "ok"                        # the account's quota at worst this level: ok | warn (an unknown quota passes)
    places = 1                          # at least this many places left in the board's capacity (1 to 99)
    empty = true                        # only when every card of the board is done or archived (none at work, at a verdict, aside)
    [routines.arms]                     # optional: what its card may arm (default: it arms nothing). A routine that arms is born off; its
                                        # card arms one issue that never had a card; it opens none once the board has `[routines] live`
                                        # cards alive (`debussy.toml`); only the Director switches it on or runs it
    group = "framed"                    # required: an issue of this issue group (one the board holds)
    type = "work"                       # required: into a card of this type (one the board declares)

    [[repositories]]                    # optional: the repositories its cards move forward (ADR 0056); none: the instance's Product alone
    id = "app"                          # a word, unique in the board
    repository = "acme/app"             # owner/name, one each
    role = "the mobile app"             # optional: what is found in it, one line, for the agents
    default = true                      # exactly one of them: the one its cards move forward first
    [[repositories]]
    id = "api"
    repository = "acme/api"

    [[presets]]                         # optional: a named set of settings of its pace, applied at once (ADR 0054)
    id = "cadrage"                      # a word, unique among the presets
    label = "Cadrage"                   # optional (default: the id)
    capacity = 0                        # optional: the board's capacity (0: no limit); not named: left as it is
    [presets.states]                    # optional: the capacity of the states it names (0 lifts it); the others are left as they are
    build = 1
    [presets.paused]                    # optional: the states paused (not an end state); the others are resumed. The board's pause is no preset's
    states = ["build"]

    [[test]]                            # optional, in order: the steps `debussy test` runs for this board's cards, the first failure stops (ADR 0052)
    id = "pytest"                       # a word, unique among the steps (30 steps at most)
    run = "uv run pytest --cov"         # required: the command, split like a shell would and run WITHOUT one: no pipe, no `&&`, no redirection
                                        # (a script, or `sh -c '…'`, or one more step); never `debussy run …`, `heavy` queues it
    cwd = "core"                        # optional: a folder of the repository, relative to its root and never above it (default: the root)
    heavy = true                        # optional: it goes through the queue, one job per step, where the machine allows (default: false, it
                                        # runs where `debussy test` runs). Without any `[[test]]`, `debussy test` runs its default steps
    report = "report.json"              # optional: the file this step writes, relative to its `cwd` and never above it: a flat JSON object of
                                        # `name: number` the card's measure keeps (`coverage.total`, `.lines`, `.branches`, `.patch_covered`,
                                        # `.patch_total`, `tests.total`, `tests.slow`, `complexity.total`, `debts.lists`, `debts.escapes`; ADR
                                        # 0072, D5). Such a step is the report's own, after the tests it reads: its failure fails nothing

Every key is known: an unknown one is a mistake, refused. A card goes only through its type's path: it is born at the board's first
state if that is on its path, at its path's first otherwise, and enters a state from where its type, or else the board (kept to the
path), allows. A path follows the board's order and is reached whole from its birth. A card at a state off its type's path, or that the
board does not declare (a **stray**, after the board was edited or its type changed), may move to any state of its path, whatever its
`from`; once there, the `from` holds again. A card whose type the board no longer declares is **off its type**: it moves by the board
alone and carries nothing; it may be given any type. A card may change type only to one whose path holds its state (ADR 0030).

An agent a post takes (its `steward`, a state's `steward`, the watch's `steward`, a type's `handler`) is declared by the instance
(`agents/<id>.toml`; the board declares none, ADR 0067), and the kind of the post is the key that declares it: a Board Steward, a Stage Steward, a
Task Steward or a Handler; checked when the file is checked, edited or adopted, given what the instance declares
(`parse(text, agents=...)`). A post has one agent: every assignment it gives is that agent's (ADR 0042, D3, D4, amended); a list of
agents or a table of weights is refused.

A condition (`when`) is one of seven forms, the first two naming what at least one card type declares, and
concerning only the cards whose type declares it (it holds for the others): `{ artifact = "<type>" }` an artifact of that type was
deposited on the card; `{ decision = "<id>" }` that decision is green and fresh: its last option taken is green, and it was taken after
the last deposit of each artifact it is on (in the journal's order). A decision that is not green moves nothing: the card's handler
reads it and moves the card (ADR 0021, 0022). `{ demanded = true }` (a card's only) holds when each artifact the Director demanded as
required for the entry into this state was deposited after the demand, and when nothing was demanded; it adds to the state's other
conditions, never replaces them (ADR 0044). `{ children = "ended" }` holds when each sub-card of the card, those not archived, is at an end
state, whatever its outcome (ADR 0069, D7), and when the card has none. `{ children = { decision = "<id>" } }` holds when each of them either is at an end state or has that
decision green and fresh, so `ended` implies it (card 274); no other value is read. `{ blockers = "<state>" }` (a card's only) holds
when each card that blocks it (`card block`) has reached that state, one further in the board's order, or an end of success, and when
nothing blocks it (card 641); the state is one of the board, not an end of failure. `{ tested = true }` holds when the card's tree was measured clean (`debussy test`, every step passed) after the card entered its state (card 187, T4); nothing else is read. A state names the types that may be demanded for it, `demandable = ["<type>", ...]` (a card's
only): without it, nothing is asked there; with it, the state applies the demands, `{ demanded = true }` being added to its `when` if it is not there (ADR 0044, D4).

A board's **issue groups** are no part of its file: they are kept by the ledger, set on this machine (ADR 0029). Each names issues of
the board's repository on GitHub by their filters (`IssueGroup`, checked by `checked_group`); a card is **armed** from one of them."""

from __future__ import annotations

import json
import math
import posixpath
import re
import shlex
import tomllib
from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace
from typing import Any, cast

from debussy.artifact import AXES_MAX, AXIS_VALUES_MAX, FORMS, INTERACTIVES, ArtifactType
from debussy.board import poste
from debussy.board.definition import (
    Arms,
    Definition,
    Member,
    Preset,
    Recipe,
    Repository,
    Routine,
    TestStep,
)
from debussy.board.model import (
    BOARD_STEWARD,
    CAPACITY_MAX,
    COLORS,
    CORE_KINDS,
    DEFAULT_ICON,
    DESCRIPTION_MAX,
    EVERY,
    EVERY_MAX,
    EVERY_UNIT,
    HANDLER,
    ICONS,
    LABEL_MAX,
    LATE_MAX,
    LEAD_MAX,
    LOT_MEANING_MAX,
    LOT_STEWARD,
    NAME_AN_AGENT,
    POOL_MAX,
    RELIEVE_AFTER,
    REPOSITORY,
    ROLE,
    ROUTINE_QUOTAS,
    SHELL_OPERATORS,
    STAGE_STEWARD,
    STEWARD,
    STEWARD_AFTER,
    STEWARD_ROLE,
    TASK_STEWARD,
    TEST_STEPS_MAX,
    TRIES_MAX,
)
from debussy.card import TRACKABLE, WORD
from debussy.cycle import (
    AWAITS,
    DIRECTOR_ONLY,
    FAILED,
    OUTCOMES,
    SESSION_ONLY,
    SIDES,
    WATCH_POOL,
    WATCH_TRIES,
    Activity,
    ActivityWord,
    Blocked,
    CardType,
    ChildrenDecided,
    ChildrenEnded,
    Column,
    Condition,
    Cycle,
    Decided,
    Decision,
    Demanded,
    Deposited,
    JournalKind,
    Option,
    Post,
    Sort,
    State,
    Targets,
    Tested,
    Usual,
    Watch,
)
from debussy.kernel.errors import DomainError, invalid

HANDLER_KEY = HANDLER  # the key of a card type's post is the word of its function: `handler` (ADR 0073)


def parse(text: str, agents: Collection[str] | None = None, *, template: bool = False) -> Definition:
    """A board from the text of its file, checked whole, or the first mistake refused with where it is. `agents`: the ids of the agents
    the instance declares; the agents its posts take checked declared by it; None: not checked (an adopted definition). `template`: the
    file is read as a board template of the Library (ADR 0093, D5 b), its repository slots admitted (`repository = ""`), which the pull fills."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("DEFINITION", f"TOML illisible : {e}") from None
    x = _Reader(template).board(data)
    if agents is not None:
        held(x, agents)
    return x


def named(x: Definition) -> list[tuple[str, str]]:
    """The agents the posts and the team of `x` take, each with where the file says it (`board.steward`, `board.recruits`…), in order."""
    posts = [("board.steward", x.steward)] + [(f"types[{i}].{HANDLER_KEY}", t.handler) for i, t in enumerate(x.cards.types)]
    posts += [(f"states[{i}].steward", s.steward) for i, s in enumerate(x.cards.states)]
    posts += [("watch.steward", x.watch.steward)] if x.watch else []
    posts += [("lots.steward", x.lots)] if x.lots else []
    found = [(at, p.agent) for at, p in posts if p is not None]
    found += [(f"states[{i}].recruits", id) for i, s in enumerate(x.cards.states) for id in x.placed.get(s.id, ())]
    return found + [("board.recruits", id) for id in x.recruits or ()]


_NAME = r"(?:[A-Za-z0-9_-]+|\"[^\"\n]*\"|'[^'\n]*')"
_PART = re.compile(r"([A-Za-z0-9_-]+)|\"([^\"\n]*)\"|'([^'\n]*)'")
_HEAD = re.compile(r"\s*(\[\[?)([^\]\n]*)\]\]?\s*(?:#.*)?$")
_KEY = re.compile(rf"\s*({_NAME}(?:\s*\.\s*{_NAME})*)\s*=")
_INLINE = re.compile(rf"\s*({_NAME})\s*=")


def places(text: str) -> dict[str, int]:
    """Where a board's file writes each setting: its place, in the vocabulary of the grammar's errors (`board.name`, `states[2]` for the
    header of the third state, `states[2].sort.by`, `types[0].artifacts[1]`, `routines[0].when`), to its line (from 1). A table is placed
    at its header, a key at its own line (the first of a value over several lines), the keys of a table written in a line at the line
    of that table's key (`sort = { by = "age" }`). One pass over the text, a small lexer for strings and brackets (a header in a `brief`
    is none), no `tomllib`: it runs at each `check`. A text that does not read gives the places found, never an error."""
    lines = text.split("\n")
    found: dict[str, int] = {}
    counts: dict[str, int] = {}
    table, i = "", 0
    while i < len(lines):
        line = lines[i].rstrip("\r")
        if head := _HEAD.match(line):
            array, parts = head[1] == "[[", _names(head[2])
            if not parts:
                i += 1
                continue
            table = ""
            for n, part in enumerate(parts):
                base = f"{table}.{part}" if table else part
                if n == len(parts) - 1 and array:
                    counts[base] = counts.get(base, -1) + 1
                if base in counts:
                    base = f"{base}[{counts[base]}]"
                table = base
                found.setdefault(table, i + 1)
            i += 1
        elif key := _KEY.match(line):
            end, inner = _statement(lines, i, key.end())
            path = table
            for part in _names(key[1]):
                path = f"{path}.{part}" if path else part
                found.setdefault(path, i + 1)
            for name in inner:
                found.setdefault(f"{path}.{name}", i + 1)
            i = end + 1
        else:
            i += 1
    return found


def _names(dotted: str) -> list[str]:
    return [a or b or c for a, b, c in _PART.findall(dotted)]


def _statement(lines: list[str], start: int, col: int) -> tuple[int, list[str]]:
    """The last line of the value that begins at `col` of line `start` (over several lines when a string or a bracket stays open), and the
    keys of the table in a line it opens with (`{ a = 1, b = 2 }`; those of the tables inside it are not read)."""
    stack: list[str] = []
    inner: list[str] = []
    mark, expect = "", False
    for n in range(start, len(lines)):
        line, i = lines[n].rstrip("\r"), col if n == start else 0
        while i < len(line):
            c = line[i]
            if expect and not mark and not c.isspace():
                expect = False
                if m := _INLINE.match(line, i):
                    inner.append(_names(m[1])[0])
                    i = m.end()
                    continue
            if mark:
                if c == "\\" and mark[0] == '"':
                    i += 1
                elif line.startswith(mark, i):
                    i += len(mark) - 1
                    mark = ""
            elif c == "#":
                break
            elif c in "\"'":
                mark = c * 3 if line.startswith(c * 3, i) else c
                i += len(mark) - 1
            elif c in "[{":
                stack.append(c)
                expect = c == "{" and len(stack) == 1
            elif c in "]}":
                if stack:
                    stack.pop()
            elif c == "," and stack == ["{"]:
                expect = True
            i += 1
        if len(mark) < 3:
            mark = ""
        if not mark and not stack:
            return n, inner
    return len(lines) - 1, inner


def held(x: Definition, agents: Collection[str]) -> None:
    """The agents the posts and the team of `x` take, each declared by the instance (`agents`, their ids); the first that is not, refused
    with where it is. What `parse` checks of a definition it read, for one read already."""
    state_of = {f"states[{i}].recruits": s.id for i, s in enumerate(x.cards.states)}
    for at, id in named(x):
        try:
            _declared(at, [id], agents)
        except DomainError as e:
            if at not in state_of:
                raise
            raise invalid("DEFINITION", f"{e.why} (état {state_of[at]})") from e


def post(value: Any, at: str, function: str, agents: Collection[str] | None = None) -> Post:
    """A post declared outside a board's file (the instance's Instance Steward, ADR 0042), in the grammar of a board's: an agent,
    refused with its place `at`; `agents`: the ids of the agents the instance
    declares, those it takes checked declared; None: not checked."""
    p = _Reader().post(value, at, function)
    if agents is not None:
        _held(at, p, agents)
    return p


def _held(at: str, post: Post, known: Collection[str]) -> None:
    """Each agent `post` takes is declared by the instance (`known`); else refused, saying where to declare it."""
    _declared(at, [post.agent], known)


def _declared(at: str, ids: Collection[str], known: Collection[str]) -> None:
    """Each of `ids`, the agents named at `at`, is declared by the instance (`known`); else refused, saying where to declare it."""
    for id in ids:
        if id not in known:
            raise invalid(
                "DEFINITION", f"{at} : l'agent {id!r} n'est déclaré ni par l'instance (agents/{id}.toml) ni par un template du core"
            )


def describe(text: str, changes: Mapping[str, str]) -> str:
    """The file `text` with the keys of its `[board]` table set to `changes` (a key to its text; an empty text removes the key, which
    goes back to its default), the rest of the file as it was. A key the table lacks is added at its end."""
    return _board_keys(text, {k: v or None for k, v in changes.items()})


def slots_filled(text: str, values: Mapping[str, str]) -> str:
    """The file `text` of a board template with `repository = "<owner/name>"` written in the `[[repositories]]` table of each slot `values`
    names (its id to its repository), the rest of the file byte for byte: a comment, another table and a brief that says `repository = ""`
    as well stay as they were. Unchecked: the pull reads the text filled again, as any board's."""
    if not values:
        return text
    ids = [str(t.get("id")) for t in tomllib.loads(text).get("repositories", []) if isinstance(t, dict)]
    lines = text.splitlines(keepends=True)
    seen, inside, quote = 0, False, None  # the `[[repositories]]` tables met so far; whether the line is in the last of them
    for n, line in enumerate(lines):
        head = line.strip()
        if quote is None and head.startswith("["):
            inside = head.split("#")[0].replace(" ", "") == "[[repositories]]"
            seen += inside
            continue
        if quote is None and inside and ids[seen - 1] in values and (m := _SLOT.match(line)):
            lines[n] = f"{m[1]}{json.dumps(values[ids[seen - 1]], ensure_ascii=False)}{line[m.end() :]}"
        for mark in ('"""', "'''"):
            if line.count(mark) % 2:
                quote = None if quote == mark else quote or mark
    return "".join(lines)


_SLOT = re.compile(r'(\s*repository\s*=\s*)"\s*"')


def team(text: str, recruits: Sequence[str]) -> str:
    """The file `text` with its `[board] recruits` set to `recruits` (an empty list is written: the key present and empty bounds the team
    to its holders, which is not the key absent), the rest of the file as it was. The key a file lacks is added at the table's end."""
    return _board_keys(text, {"recruits": list(recruits)})


def _board_keys(text: str, changes: Mapping[str, Any]) -> str:
    """The keys of the `[board]` table set to `changes` (a key to its value, written as JSON, which TOML reads as it does; None removes it)."""
    lines = text.splitlines(keepends=True)
    keys: dict[str, tuple[int, int]] = {}
    start = end = quote = None
    key, depth = "", 0  # `depth`: the brackets a value written over several lines has left open
    for n, line in enumerate(lines):
        head = line.strip()
        if quote is None and not depth and head.startswith("["):
            if start is not None:
                break
            start = n + 1 if head.split("#")[0].strip() == "[board]" else None
            continue
        if start is None:
            continue
        if quote is None and not depth and "=" in head and not head.startswith("#"):
            key = head.split("=", 1)[0].strip()
            keys[key] = (n, n + 1)
            depth = _depth(head.split("=", 1)[1])
        elif key and (quote is not None or depth):
            keys[key] = (keys[key][0], n + 1)
            depth = max(depth + _depth(head), 0) if quote is None else depth
        for mark in ('"""', "'''"):
            if line.count(mark) % 2:
                quote = None if quote == mark else quote or mark
        if (head and not head.startswith("#")) or quote:
            end = n + 1
    if start is None:
        raise invalid("DEFINITION", "le fichier n'a pas de tableau [board] : un board en a un, avec son nom")
    at = end or start
    out: list[str] = []
    skipping = {n for k in changes if k in keys for n in range(*keys[k])}
    for n, line in enumerate(lines):
        for k in changes:
            if k in keys and keys[k][0] == n and changes[k] is not None:
                out.append(f"{k} = {json.dumps(changes[k], ensure_ascii=False)}\n")
        if n not in skipping:
            out.append(line)
        if n + 1 == at:
            out += [f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in changes.items() if k not in keys and v is not None]
    return "".join(out)


def _depth(text: str) -> int:
    """The brackets and braces `text` opens and does not close, its strings and its comment left out."""
    bare = re.sub(r"\"(?:[^\"\\]|\\.)*\"|'[^']*'", "", text).split("#")[0]
    return sum((c in "[{") - (c in "]}") for c in bare)


def starter(name: str) -> str:
    """The definition a new board starts from when none is given: three states, a card going forward or back one step, the last a
    success, a column each, and one card type through them all. Meant to be edited."""
    q = json.dumps
    return f"""# Un board de Debussy : ce que veulent dire les états de ses cartes. Son id est le nom de ce fichier.
[board]
name = {q(name)}
description = ""
# Son allure, pour le repérer d'un coup d'œil : une icône et une couleur, chacune parmi celles que Debussy connaît.
icon = "kanban"
color = "blue"

# Les états d'une carte, dans l'ordre ; une carte naît dans le premier (ou celui qui porte `start = true`).
# `from` : les états d'où l'on peut venir (sans : de partout). `end` : une carte y a fini, "success" ou "failure".
[[states]]
id = "todo"
label = "À faire"
from = ["doing"]

[[states]]
id = "doing"
label = "En cours"
from = ["todo", "done"]

[[states]]
id = "done"
label = "Fait"
from = ["doing"]
end = "success"  # un état de fin : une carte qui y est a fini, réussie
fold = true  # ses cartes s'affichent repliées sur une ligne par défaut (le lecteur peut en déplier une)

# Les types de carte : ce qu'une carte porte et son chemin parmi les états (sans `states` : tous). Le premier est
# celui d'une carte qui n'en nomme pas ; le cadrage peut changer le type d'une carte. Sans type, le board ne prend aucune carte.
[[types]]
id = "carte"
label = "Carte"

# Le contrôle technique, pour un board dont les cartes changent du code : la suite du dépôt, ses étapes dans l'ordre : quand
# elle passe, la carte est mesurée ; la dernière étape écrit le rapport de mesure (un objet JSON plat, `nom → nombre`). Un état
# peut alors exiger des tests verts pour y entrer : `when = {{ tested = true }}`. Décommentez-les et adaptez-les au dépôt.
# [[test]]
# id = "tests"
# run = "npm test"
# [[test]]
# id = "report"
# run = "node tools/report.mjs report.json"
# report = "report.json"

# Les presets d'allure : un jeu nommé de réglages, que le Directeur pose d'un geste (debussy board preset). Un preset pose ce qu'il
# nomme : la capacité du board (0 : sans limite), celle de ses états, les états en pause (les autres sont repris) ; jamais la
# pause du board. Ils s'appliquent à cette machine : le fichier n'est pas réécrit. Décommentez-les et adaptez-les.
# [[presets]]
# id = "cadrage"
# label = "Cadrage"
# [presets.states]
# doing = 1
# [presets.paused]
# states = ["doing"]
#
# [[presets]]
# id = "construction"
# label = "Construction"
# [presets.states]
# doing = 0
# [presets.paused]
# states = []
"""


KEYS: dict[
    str, frozenset[str]
] = {  # the keys each table of a board's file reads, by the table's pattern: the one place the grammar says them
    "": frozenset(
        {
            "board",
            "team",
            "states",
            "columns",
            "types",
            "activity",
            "artifacts",
            "routines",
            "presets",
            "watch",
            "lots",
            "split",
            "targets",
            "test",
            "repositories",
            "recipes",
        }
    ),
    "board": frozenset({"name", "description", "icon", "color", "self", STEWARD, "recruits", "project", "model", "for", "guide"}),
    "team": frozenset({"instructions"}),
    "states": frozenset(
        {
            "id",
            "label",
            "from",
            "when",
            "start",
            "end",
            "fold",
            STEWARD,
            STEWARD_AFTER,
            RELIEVE_AFTER,
            "demandable",
            "sort",
            "recruits",
            "produces",
            "project_status",
        }
    ),
    "states.sort": frozenset({"activity", "by"}),
    "columns": frozenset({"id", "label", "states", "drain"}),
    "types": frozenset({"id", "label", "artifacts", "decisions", "journal", HANDLER_KEY, "states", "from"}),
    "types.artifacts": frozenset(
        {
            "id",
            "label",
            "group",
            "form",
            "optional",
            "interactive",
            "description",
            "axes",
            "default",
            "skill",
            "recipe",
            "publish",
            "contract",
            "plan",
            "findings",
            "walkthrough",
            "handoff",
            "cite",
        }
    ),
    "types.decisions": frozenset({"id", "label", "on", "options"}),
    "types.decisions.options": frozenset({"id", "label", "green", "note", "closes"}),
    "types.journal": frozenset({"id", "label", "by", "answers"}),
    "post": frozenset({"agents", "threshold", "brief", "tunable"}),
    "activity": frozenset({"first", "late"}),
    "artifacts": frozenset({"first"}),
    "watch": frozenset({STEWARD, "pool", "stalled", "silent", "tries"}),
    "lots": frozenset({STEWARD, "meaning"}),
    "split": frozenset({"parent"}),
    "targets": frozenset({"cost", "lead", "stay", "usual"}),
    "targets.usual.figure": frozenset({"side", "low", "high"}),
    "test": frozenset({"id", "run", "cwd", "heavy", "report"}),
    "routines": frozenset({"id", "label", "every", "type", "title", "brief", "when", "on", "arms"}),
    "routines.arms": frozenset({"group", "type"}),
    "routines.when": frozenset({"quota", "places", "empty"}),
    "presets": frozenset({"id", "label", "capacity", "states", "paused"}),
    "presets.paused": frozenset({"states"}),
    "repositories": frozenset({"id", "repository", "role", "default"}),
    "recipes": frozenset({"id", "label", "run", "cwd", "repository", "ready", "skill"}),
}
CORE_KEYS: dict[str, frozenset[str]] = {"board": frozenset({"for"})}  # read, but written by the core alone: not the docstring's either
MERGE_VARIABLES = (
    "url",
    "number",
    "repository",
    "card",
)  # the only `{…}` the command of a recipe cited by a link takes (ADR 0099)
PUBLISH_VARIABLES = (
    *MERGE_VARIABLES,
    "review",
)  # those of the recipe a link cites to publish a review: plus the file of the review
READY_MAX = 30


_PROJECT = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/[1-9][0-9]*")


class _Reader:
    """Reads a parsed TOML document as a board, refusing the first thing out of the grammar, with its place (`states[2].from`)."""

    def __init__(self, template: bool = False) -> None:
        self.template = template
        self.state_ids: set[str] = set()
        self.failed_ids: set[str] = set()
        self.artifact_ids: set[str] = set()
        self.repository_ids: set[str] = set()
        self.recipes: dict[str, tuple[int, Recipe]] = {}
        self.cited_as: dict[str, str] = {}  # the kind that cited each recipe first: a recipe has one use
        self.cited: set[str] = set()
        self.placed: dict[str, tuple[str, ...]] = {}
        self.produced_ids: dict[str, tuple[str, ...]] = {}
        self.statuses: dict[str, str] = {}
        self.served: set[str] = set()  # those of them that a `server` cites: the only ones with a delay to answer in
        self.optional_ids: set[str] = set()  # those of them that are optional: nothing may ask for them
        self.decision_ids: set[str] = set()
        self.paths: dict[str, tuple[Any, Any, str]] = {}

    def board(self, data: dict[str, Any]) -> Definition:
        for moved in ("artifacts", "decisions"):  # ADR 0021's board-wide keys: a card type's now (ADR 0022)
            if moved in data and not (moved == "artifacts" and isinstance(data[moved], dict)):
                raise self.bad(moved, f"se déclare dans un type de carte : [[types]] puis [[types.{moved}]]")
        if "roles" in data or "agents" in data:  # the agents' former forms, before ADR 0042 and before ADR 0067
            raise self.bad(
                "agents" if "agents" in data else "roles",
                "ne se lit plus : un agent s'écrit dans agents/<id>.toml de l'instance ; le texte propre au board est le brief du poste"
                ' (handler = { agents = "<id>", brief = "…" })',
            )
        self.keys(data, "", "")
        head = self.table(data.get("board"), "board")
        model = head["model"] if isinstance(head.get("model"), str) else ""
        requests_for = ""
        if "model" in head:
            requests_for = self.requests_for(head["for"], "board.for") if "for" in head else ""
            data, head = self.modeled(data, head)
        elif "for" in head:
            raise self.bad("board.for", f'ne se dit que dans un board qui prend le modèle {poste.NAME} (`model = "{poste.NAME}"`)')
        self.keys(head, "board", "board")
        name = self.text(head.get("name"), "board.name", required=True)
        description = self.text(head.get("description", ""), "board.description", one_line=False)
        repositories = self.repositories(data.get("repositories", []))
        icon = self.among(head.get("icon", DEFAULT_ICON), "board.icon", ICONS, "une icône")
        color = self.among(head["color"], "board.color", COLORS, "une couleur") if "color" in head else ""
        is_self = head.get("self", False)
        if not isinstance(is_self, bool):
            raise self.bad("board.self", f"true ou false, pas {is_self!r}")
        self.repository_ids = {r.id for r in repositories}
        recipes = self.read_recipes(data.get("recipes", []))
        cards = self.cycle(name, data)
        artifacts_first = self.artifacts_first(data.get("artifacts", {}))
        if late := [i for i, r in enumerate(recipes) if r.ready and r.id not in self.served]:
            raise self.bad(
                f"recipes[{late[0]}].ready", "ready est le délai d'un serveur pour répondre : aucun server ne cite cette recette"
            )
        if unused := [i for i, r in enumerate(recipes) if r.id not in self.cited]:
            raise self.bad(
                f"recipes[{unused[0]}]", f"la recette {recipes[unused[0]].id!r} n'est citée par aucun type d'artefact (recipe = \"…\")"
            )
        columns = self.columns(data.get("columns"), cards.states)
        board_steward = (
            None if head.get(STEWARD) is False else self.post(head.get(STEWARD, STEWARD_ROLE), f"board.{STEWARD}", BOARD_STEWARD)
        )
        activity = self.activity(data.get("activity", {}))
        routines = self.routines(data.get("routines", []), cards)
        presets = self.presets(data.get("presets", []), cards)
        watch = self.watch(data["watch"]) if "watch" in data else None
        lots, lots_meaning = self.lots(data["lots"]) if "lots" in data else (None, "")
        targets = self.targets(data["targets"], cards) if "targets" in data else Targets()
        tests = self.tests(data.get("test", []))
        recruits = self.recruits(head["recruits"]) if "recruits" in head else None
        project = self.project(head["project"]) if "project" in head else ""
        guide = self.guide(head["guide"]) if "guide" in head else ""
        members = self.members(data["team"]) if "team" in data else {}
        if self.statuses and not project:
            first = next(i for i, s in enumerate(cards.states) if s.id in self.statuses)
            raise self.bad(f"states[{first}].project_status", 'un statut de projet suppose un projet : [board] project = "owner/<numéro>"')
        x = Definition(
            name,
            cards,
            columns,
            description,
            board_steward,
            repositories,
            icon,
            color,
            is_self,
            activity,
            routines,
            presets,
            watch,
            model,
            tests,
            requests_for,
            recruits,
            targets,
            recipes,
            dict(self.placed),
            produced=self.resolve_produced(cards),
            project=project,
            statuses=dict(self.statuses),
            guide=guide,
            artifacts_first=artifacts_first,
            members=members,
            lots=lots,
            lots_meaning=lots_meaning,
        )
        self.in_team(x)
        for id in x.members:
            if id not in x.team():
                raise self.bad(
                    f"team.{id}",
                    f"l'agent {id!r} n'est pas de l'équipe du board : il doit tenir un poste du board ou figurer dans [board] recruits",
                )
        return x

    def guide(self, value: Any) -> str:
        """The board's guide: a relative path to a Markdown file of the instance."""
        path = self.text(value, "board.guide", required=True)
        parts = path.split("/")
        if path.startswith(("/", "~")) or ".." in parts or "" in parts or not path.endswith(".md"):
            raise self.bad("board.guide", f"un chemin relatif à l'instance, sans .., d'un fichier .md (guides/<board>.md), pas {path!r}")
        return path

    def members(self, value: Any) -> dict[str, Member]:
        """`[team.<agent>]`: for each agent, the instructions the board gives it."""
        found: dict[str, Member] = {}
        for id, t in self.table(value, "team").items():
            at = f"team.{id}"
            self.word(id, at)
            self.keys(self.table(t, at), at, "team")
            found[id] = Member(self.text(t.get("instructions", ""), f"{at}.instructions", one_line=False))
        return found

    def in_team(self, x: Definition) -> None:
        """Each recruit a state names is a member of the board's team, and not that state's own stage steward; else refused, naming the
        state and the agent. Pure: it reads the definition alone."""
        team = x.team()
        for i, s in enumerate(x.cards.states):
            for id in self.placed.get(s.id, ()):
                at = f"states[{i}].recruits"
                if s.steward and s.steward.agent == id:
                    raise self.bad(at, f"{id} est le stage steward de l'état {s.id} : il n'en est pas la recrue")
                if id not in team:
                    raise self.bad(
                        at,
                        f"l'agent {id!r} n'est pas de l'équipe du board (état {s.id}) : il doit tenir un poste du board ou figurer dans [board] recruits",
                    )

    def read_recipes(self, value: Any) -> tuple[Recipe, ...]:
        """The board's `[[recipes]]` (ADR 0099): an id, a label, the command and where it runs, how long a server has to answer."""
        found = []
        for i, x in enumerate(self.tables(value, "recipes")):
            at = f"recipes[{i}]"
            self.keys(x, at, "recipes")
            id = self.word(x.get("id"), f"{at}.id")
            ready = self.minutes(x["ready"], f"{at}.ready", '"3m"', most=READY_MAX) * 60 if "ready" in x else 0
            found.append(
                Recipe(
                    id,
                    self.label(x.get("label"), id, f"{at}.label"),
                    self.argv(x.get("run"), f"{at}.run", "une recette"),
                    self.directory(x.get("cwd", ""), f"{at}.cwd"),
                    self.known_repository(x.get("repository", ""), f"{at}.repository"),
                    ready,
                    self.word(x["skill"], f"{at}.skill") if "skill" in x else "",
                )
            )
        self.unique([r.id for r in found], "recipes")
        self.recipes = {r.id: (i, r) for i, r in enumerate(found)}
        return tuple(found)

    def known_repository(self, value: Any, at: str) -> str:
        """The id of one of the board's `[[repositories]]` (empty: the default one)."""
        repository = self.text(value, at)
        if repository and repository not in self.repository_ids:
            raise self.bad(
                at, f"un dépôt du board ([[repositories]]), pas {repository!r} : {', '.join(sorted(self.repository_ids)) or 'aucun'}"
            )
        return repository

    def recruits(self, value: Any) -> tuple[str, ...]:
        """The agents `[board] recruits` lists: a list of words, none twice."""
        if not isinstance(value, list):
            raise self.bad("board.recruits", 'une liste d\'agents est attendue : recruits = ["<agent>", …]')
        found = [self.word(x, f"board.recruits[{i}]") for i, x in enumerate(value)]
        self.unique(found, "board.recruits")
        return tuple(found)

    def project(self, value: Any) -> str:
        """`[board] project`: a GitHub project, `owner/<number>`."""
        if not isinstance(value, str) or not _PROJECT.fullmatch(value):
            raise self.bad("board.project", f"un projet GitHub, owner/<numéro>, pas {value!r}")
        return value

    def placed_recruits(self, value: Any, at: str, state_id: str) -> tuple[str, ...]:
        """The agents a state's `recruits` names: a list of words, none twice. A refusal names the state with the place."""
        try:
            if not isinstance(value, list):
                raise self.bad(at, 'une liste d\'agents est attendue : recruits = ["<agent>", …]')
            found = [self.word(x, f"{at}[{i}]") for i, x in enumerate(value)]
            self.unique(found, at)
        except DomainError as e:
            raise invalid("DEFINITION", f"{e.why} (état {state_id})") from e
        return tuple(found)

    def produces(self, value: Any, at: str, state_id: str) -> tuple[str, ...]:
        """The artifact types a state's `produces` names: a non-empty list of words the board's types declare, none twice. A refusal names
        the state with the place."""
        try:
            if not isinstance(value, list) or not value:
                raise self.bad(at, 'une liste non vide de types d\'artefact est attendue : produces = ["<artefact>", …]')
            found = [
                self.ref(x, f"{at}[{i}]", self.artifact_ids, "un type d'artefact d'un type de carte ([[types.artifacts]])")
                for i, x in enumerate(value)
            ]
            self.unique(found, at)
        except DomainError as e:
            raise invalid("DEFINITION", f"{e.why} (état {state_id})") from e
        return tuple(found)

    def resolve_produced(self, cards: Cycle) -> dict[str, tuple[ArtifactType, ...]]:
        """Each state's `produces` resolved once: the type the first card type declaring it gives, after checking that one of the types declaring it passes through the state."""
        found: dict[str, tuple[ArtifactType, ...]] = {}
        for i, s in enumerate(cards.states):
            for id in self.produced_ids.get(s.id, ()):
                declaring = [t for t in cards.types if t.artifact(id)]
                if not any(cards.on_path(t, s.id) for t in declaring):
                    raise self.bad(
                        f"states[{i}].produces",
                        f"{id} est déclaré par {', '.join(t.id for t in declaring)}, dont aucun ne passe par l'état {s.id}",
                    )
                a = declaring[0].artifact(id)
                assert a is not None
                found[s.id] = (*found.get(s.id, ()), a)
        return found

    def requests_for(self, value: Any, at: str) -> str:
        """`for` of a post's board (card 58), whose requests it holds: `"instance"`, or `"steward:<id of a board>"`."""
        if poste.addressed(value) is None:
            raise self.bad(
                at, f'"instance", ou "steward:<id du board>" (le board dont le Board Steward reçoit ces requêtes), pas {value!r}'
            )
        return str(value)

    def repository(self, value: Any, at: str) -> str:
        text = self.text(value, at)
        if text and not REPOSITORY.fullmatch(text):
            raise self.bad(at, f"un dépôt, owner/name, pas {text!r}")
        return text

    def repositories(self, value: Any) -> tuple[Repository, ...]:
        """The board's repositories: its `[[repositories]]`."""
        raw = self.tables(value, "repositories")
        found = tuple(self.connected(x, f"repositories[{i}]") for i, x in enumerate(raw))
        self.unique([r.id for r in found], "repositories")
        self.unique([r.repository for r in found if r.repository], "repositories")  # slots, empty, are no repository twice
        if found and sum(r.default for r in found) != 1:
            raise self.bad("repositories", "un dépôt, et un seul, est par défaut (default = true)")
        return found

    def connected(self, x: dict[str, Any], at: str) -> Repository:
        self.keys(x, at, "repositories")
        repository = self.repository(x.get("repository"), f"{at}.repository")
        if not repository and not self.template:  # a slot, `repository = ""`, named at the pull (the key absent is refused above)
            raise self.bad(
                f"{at}.repository", "un dépôt, owner/name, est attendu ; un emplacement vide ne vit que dans un template de la Bibliothèque"
            )
        return Repository(
            self.word(x.get("id"), f"{at}.id"), repository, self.text(x.get("role", ""), f"{at}.role"), self.flag(x, "default", at)
        )

    def modeled(self, data: dict[str, Any], head: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        """The document of a file that takes a model (ADR 0051): the model's, with the look the file keeps for itself (`poste.OWN`);
        anything else the file says is the model's, refused."""
        model = head["model"]
        if not isinstance(model, str):
            raise self.bad("board.model", f"le nom d'un modèle, un texte : {', '.join(poste.MODELS)}")
        if model not in poste.MODELS:
            raise self.bad("board.model", f"modèle inconnu {model!r} (connus : {', '.join(poste.MODELS)})")
        own = {"model", "for", *poste.OWN}
        for at, found in [*(("board." + k, k) for k in head if k not in own), *((k, k) for k in data if k != "board")]:
            raise self.bad(at, f"ce board prend le modèle {model} : {found} est celle du modèle, rien à y dire")
        if "name" not in head:
            raise self.bad("board.name", "le nom que la console montre, obligatoire")
        document = tomllib.loads(poste.MODELS[model])
        look = {k: v for k, v in head.items() if k in poste.OWN}
        return document, {**document["board"], **look}

    def cycle(self, name: str, data: dict[str, Any]) -> Cycle:
        """The cycle of the cards: its types, then its states, whose conditions name what the types declare."""
        self.paths = {}
        types = tuple(self.card_type(x, f"types[{i}]") for i, x in enumerate(self.tables(data.get("types", []), "types")))
        self.unique([x.id for x in types], "types")
        self.artifact_ids = {a.id for x in types for a in x.artifacts}
        self.optional_ids = {a.id for x in types for a in x.artifacts if a.optional}
        self.decision_ids = {y.id for x in types for y in x.decisions}
        raw = self.tables(data.get("states", []), "states")
        if not raw:
            raise self.bad("states", "un board déclare au moins un état ([[states]])")
        ids = [self.word(s.get("id"), f"states[{i}].id") for i, s in enumerate(raw)]
        self.unique(ids, "states")
        self.state_ids = set(ids)
        self.failed_ids = {id for id, s in zip(ids, raw, strict=True) if s.get("end") == "failure"}
        states = tuple(self.state(s, f"states[{i}]") for i, s in enumerate(raw))
        starts = [s.get("start") for s in raw]
        for i, v in enumerate(starts):
            if v is not None and not isinstance(v, bool):
                raise self.bad(f"states[{i}].start", "true ou false")
        marked = [ids[i] for i, v in enumerate(starts) if v is True]
        if len(marked) > 1:
            raise self.bad("states", f"un seul état porte start = true, pas {', '.join(marked)}")
        cycle = Cycle(name, states, marked[0] if marked else ids[0])
        parent = self.split(data["split"], [x.id for x in types]) if "split" in data else ""
        cycle = replace(cycle, types=tuple(self.path(t, cycle) for t in types), parent=parent)
        mother = cycle.type(parent) if parent else None
        if mother is not None and not cycle.reunites(mother, cycle.birth(mother)):
            at = cycle.birth(mother)
            raise self.bad(
                "split.parent",
                f'une carte « {mother.id} » née à {at} n\'a devant elle aucun état qui lit ses sous-cartes ({{ children = "ended" }}) : '
                f"la mère découpée à {at} ne serait jamais réveillée ; ouvre un tel état depuis {at} (`from`)",
            )
        return cycle

    def split(self, value: Any, types: list[str]) -> str:
        """The board's `[split]` (ADR 0069): `parent`, required, the type a split gives its card, one the board declares."""
        s = self.table(value, "split")
        self.keys(s, "split", "split")
        if "parent" not in s:
            raise self.bad("split.parent", 'le type que prend une carte qu\'on découpe : parent = "large" (un type du board)')
        parent = s["parent"]
        if not isinstance(parent, str) or parent not in types:
            raise self.bad("split.parent", f"un type que le board déclare, pas {parent!r} : {', '.join(types) or 'aucun'}")
        return parent

    def card_type(self, x: dict[str, Any], at: str) -> CardType:
        self.keys(x, at, "types")
        id = self.word(x.get("id"), f"{at}.id")
        self.paths[id] = (x.get("states"), x.get("from", {}), at)
        artifacts = tuple(
            self.artifact(a, f"{at}.artifacts[{i}]") for i, a in enumerate(self.tables(x.get("artifacts", []), f"{at}.artifacts"))
        )
        self.unique([a.id for a in artifacts], f"{at}.artifacts")
        reviewed = [i for i, a in enumerate(artifacts) if a.findings]
        if len(reviewed) > 1:
            raise self.bad(f"{at}.artifacts[{reviewed[1]}].findings", "une seule revue par type de carte")
        toured = [i for i, a in enumerate(artifacts) if a.walkthrough]
        if len(toured) > 1:
            raise self.bad(f"{at}.artifacts[{toured[1]}].walkthrough", "une seule visite par type de carte")
        handed = [i for i, a in enumerate(artifacts) if a.handoff]
        if len(handed) > 1:
            raise self.bad(f"{at}.artifacts[{handed[1]}].handoff", "une seule remise par type de carte")
        planned = [i for i, a in enumerate(artifacts) if a.plan]
        if len(planned) > 1:
            raise self.bad(f"{at}.artifacts[{planned[1]}].plan", "un seul plan par type de carte")
        if planned and not any(a.contract and not a.plan for a in artifacts):
            raise self.bad(
                f"{at}.artifacts[{planned[0]}].plan",
                "un plan recoupe un contrat : le type de carte n'a aucun autre artefact avec `contract`",
            )
        own = {a.id for a in artifacts}
        decisions = tuple(
            self.decision(y, f"{at}.decisions[{i}]", own) for i, y in enumerate(self.tables(x.get("decisions", []), f"{at}.decisions"))
        )
        self.unique([y.id for y in decisions], f"{at}.decisions")
        journal = tuple(self.kind(k, f"{at}.journal[{i}]") for i, k in enumerate(self.tables(x.get("journal", []), f"{at}.journal")))
        self.unique([k.id for k in journal], f"{at}.journal")
        self.answering(journal, f"{at}.journal")
        handler = self.post(x[HANDLER_KEY], f"{at}.{HANDLER_KEY}", HANDLER) if HANDLER_KEY in x else None
        return CardType(id, self.label(x.get("label"), id, f"{at}.label"), artifacts, decisions, journal, handler)

    def path(self, t: CardType, cycle: Cycle) -> CardType:
        """A type's path read against its board's states: in their order (all of them when it names none), its own `from` taken from
        it, reached whole from its birth."""
        raw, own, at = self.paths[t.id]
        order = [s.id for s in cycle.states]
        if raw is None:
            path = order
        else:
            path = [self.ref(x, f"{at}.states", self.state_ids, "un état du board") for x in self.items(raw, f"{at}.states")]
            if not path:
                raise self.bad(f"{at}.states", "un type passe par au moins un état : son chemin (sans states : tous)")
            self.unique(path, f"{at}.states")
            if path != sorted(path, key=order.index):
                raise self.bad(f"{at}.states", f"un chemin suit l'ordre du board : {', '.join(sorted(path, key=order.index))}")
        pairs = []
        for state, whence in self.table(own, f"{at}.from").items():
            where = f"{at}.from.{state}"
            self.ref(state, where, set(path), "un état de son chemin")
            pairs.append((state, tuple(self.ref(w, where, set(path), "un état de son chemin") for w in self.items(whence, where))))
        x = replace(t, states=tuple(path), sources=tuple(pairs))
        born = cycle.birth(x)
        reached, grew = {born}, True
        while grew:
            grew = False
            for st in cycle.states:
                whence = cycle.sources(x, st)
                if st.id in path and st.id not in reached and (whence is None or reached & set(whence)):
                    reached.add(st.id)
                    grew = True
        if lost := [p for p in path if p not in reached]:
            gone = cycle.state(lost[0])
            empty = gone is not None and cycle.sources(x, gone) == ()
            why = "le from du board, réduit au chemin, est vide : donnez-lui un from dans le type" if empty else "rien n'y mène"
            raise self.bad(f"{at}.states", f"{lost[0]} est inatteignable depuis {born}, où naît une carte « {x.label} » : {why}")
        return x

    def kind(self, k: dict[str, Any], at: str) -> JournalKind:
        self.keys(k, at, "types.journal")
        id = self.word(k.get("id"), f"{at}.id")
        if id in CORE_KINDS:
            raise self.bad(f"{at}.id", f"{id} est un genre du core ({', '.join(CORE_KINDS)}) : choisissez-en un autre")
        by = k.get("by", "")
        if by not in ("", DIRECTOR_ONLY, SESSION_ONLY):
            raise self.bad(f"{at}.by", f"director, session, ou rien (l'un et l'autre), pas {by!r}")
        answers = self.word(k["answers"], f"{at}.answers") if "answers" in k else ""
        return JournalKind(id, self.label(k.get("label"), id, f"{at}.label"), by, answers)

    def answering(self, journal: tuple[JournalKind, ...], at: str) -> None:
        """What a kind answers is a kind of its own type (a core kind waits for nothing, and a kind never answers itself)."""
        for i, k in enumerate(journal):
            where = f"{at}[{i}].answers"
            if not k.answers:
                continue
            if k.answers in CORE_KINDS:
                raise self.bad(where, f"{k.answers} est un genre du core, qui n'attend aucune réponse")
            if k.answers == k.id:
                raise self.bad(where, f"{k.id} ne peut pas se répondre à lui-même")
            if k.answers not in {x.id for x in journal}:
                raise self.bad(where, f"{k.answers!r} n'est pas un genre de ce type de carte ([[types.journal]])")

    def state(self, s: dict[str, Any], at: str) -> State:
        self.keys(s, at, "states")
        id = s["id"]
        sources = None
        if "from" in s:
            sources = tuple(self.ref(x, f"{at}.from", self.state_ids, "un état du board") for x in self.items(s["from"], f"{at}.from"))
        when = self.when(s["when"], f"{at}.when") if "when" in s else ()
        demandable = self.demandable(s["demandable"], f"{at}.demandable") if "demandable" in s else ()
        if demandable and not any(isinstance(c, Demanded) for c in when):  # what may be demanded of a state is applied there
            when = (*when, Demanded())
        end = s.get("end", "")
        if "end" in s and end not in OUTCOMES:
            raise self.bad(f"{at}.end", f'comment une carte y finit : "success" ou "failure", pas {end!r}')
        steward = self.post(s[STEWARD], f"{at}.{STEWARD}", STAGE_STEWARD) if STEWARD in s else None
        after = self.minutes(s[STEWARD_AFTER], f"{at}.{STEWARD_AFTER}") if STEWARD_AFTER in s else 0
        if after and not steward:
            raise self.bad(f"{at}.{STEWARD_AFTER}", "un délai n'a de sens qu'avec un stage steward : ajoutez steward = \"<agent>\"")
        relieve = s.get(RELIEVE_AFTER, 0)
        if RELIEVE_AFTER in s:
            if not steward:
                raise self.bad(
                    f"{at}.{RELIEVE_AFTER}", "une relève au compte n'a de sens qu'avec un stage steward : ajoutez steward = \"<agent>\""
                )
            if not isinstance(relieve, int) or isinstance(relieve, bool) or relieve < 1:
                raise self.bad(
                    f"{at}.{RELIEVE_AFTER}",
                    f"le nombre de cartes après lequel son stage steward est relevé, un entier d'au moins 1, pas {relieve!r}",
                )
        sort = self.sort(s["sort"], f"{at}.sort", id) if "sort" in s else Sort()
        if "project_status" in s:
            self.statuses[id] = self.text(s["project_status"], f"{at}.project_status", required=True)
        if "recruits" in s:
            self.placed[id] = self.placed_recruits(s["recruits"], f"{at}.recruits", id)
        if "produces" in s:
            self.produced_ids[id] = self.produces(s["produces"], f"{at}.produces", id)
        return State(
            id,
            self.label(s.get("label"), id, f"{at}.label"),
            sources,
            when,
            str(end),
            self.flag(s, "fold", at),
            steward,
            after,
            demandable,
            sort,
            relieve,
        )

    def sort(self, value: Any, at: str, state_id: str) -> Sort:
        """A state's `sort` (card 84): the words of activity that come first, each once and in order, and what breaks a tie in a group.
        A refusal names the state with the place."""
        try:
            return self._sort(value, at)
        except DomainError as e:
            raise invalid("DEFINITION", f"{e.why} (état {state_id})") from e

    def _sort(self, value: Any, at: str) -> Sort:
        t = self.table(value, at)
        self.keys(t, at, "states.sort")
        words = [self.word(w, f"{at}.activity[{i}]") for i, w in enumerate(self.items(t.get("activity", []), f"{at}.activity"))]
        if unknown := next((w for w in words if w not in Sort.WORDS), None):
            raise self.bad(f"{at}.activity", f"{unknown!r} n'est pas un mot d'activité (connus : {', '.join(Sort.WORDS)})")
        if twice := sorted({w for w in words if words.count(w) > 1}):
            raise self.bad(f"{at}.activity", f"{twice[0]} est cité deux fois")
        by = t.get("by", "newest")
        if by not in Sort.BY:
            raise self.bad(f"{at}.by", f"{by!r} n'est pas un départage (newest ou entered)")
        return Sort(cast(tuple[ActivityWord, ...], tuple(words)), by)

    def demandable(self, value: Any, at: str) -> tuple[str, ...]:
        """The artifact types a state may be demanded: each one declared by a card type, once; a state with none is asked nothing."""
        what = "un type d'artefact d'un type de carte ([[types.artifacts]])"
        found = tuple(self.ref(x, at, self.artifact_ids, what) for x in self.items(value, at))
        if not found:
            raise self.bad(at, "au moins un type d'artefact (sans demandable, l'état ne se laisse rien demander)")
        self.unique(list(found), at)
        return found

    def minutes(self, value: Any, at: str, example: str = '"30m"', most: int = EVERY_MAX) -> int:
        """A duration written `30m`, `2h` or `1d`, in minutes: one minute to a week, or to `most` minutes (`example`: the one the refusal
        quotes)."""
        found = EVERY.fullmatch(value) if isinstance(value, str) else None
        minutes = int(found[1]) * EVERY_UNIT[found[2]] if found else 0
        if not 1 <= minutes <= most:
            top = f"{most // EVERY_UNIT['d']}d" if most % EVERY_UNIT["d"] == 0 else f"{most}m"
            raise self.bad(at, f'une durée de 1m à {top} ({example}, "2h", "1d"), pas {value!r}')
        return minutes

    def when(self, value: Any, at: str) -> tuple[Condition, ...]:
        """A condition, or a list of them (all of them)."""
        if not isinstance(value, list):
            return (self.condition(value, at),)
        if not value:
            raise self.bad(at, "au moins une condition")
        return tuple(self.condition(c, f"{at}[{i}]") for i, c in enumerate(value))

    def condition(self, value: Any, at: str) -> Condition:
        c = self.table(value, at)
        if len(c) != 1 or not {"artifact", "decision", "demanded", "children", "blockers", "tested"} & c.keys():
            raise self.bad(
                at,
                'une condition est { artifact = "<type>" } ou { decision = "<id>" } ou { demanded = true } ou { children = "ended" }'
                ' ou { children = { decision = "<id>" } } ou { blockers = "<état>" } ou { tested = true }',
            )
        if "tested" in c:
            if c["tested"] is not True:
                raise self.bad(f"{at}.tested", "true : des tests verts, mesurés depuis l'entrée dans l'état")
            return Tested()
        if "blockers" in c:
            state = self.ref(c["blockers"], f"{at}.blockers", self.state_ids, "un état du board")
            if state in self.failed_ids:
                raise self.bad(f"{at}.blockers", f"« {state} » est une fin d'échec : une carte qui y finit ne lève rien")
            return Blocked(state)
        if "children" in c:
            kids = c["children"]
            if kids == "ended":
                return ChildrenEnded()
            if isinstance(kids, dict) and set(kids) == {"decision"}:
                what = "une décision d'un type de carte ([[types.decisions]])"
                return ChildrenDecided(self.ref(kids["decision"], f"{at}.children.decision", self.decision_ids, what))
            raise self.bad(
                f"{at}.children",
                '"ended" (toutes les sous-cartes de la carte sont à un état de fin) ou { decision = "<id>" } '
                "(chacune a cette décision verte, ou est à un état de fin)",
            )
        if "demanded" in c:
            if c["demanded"] is not True:
                raise self.bad(f"{at}.demanded", "true : les artefacts demandés pour entrer dans cet état")
            return Demanded()
        if "artifact" in c:
            what = "un type d'artefact d'un type de carte ([[types.artifacts]])"
            return Deposited(
                self.not_optional(self.ref(c["artifact"], f"{at}.artifact", self.artifact_ids, what), f"{at}.artifact", self.optional_ids)
            )
        what = "une décision d'un type de carte ([[types.decisions]])"
        return Decided(self.ref(c["decision"], f"{at}.decision", self.decision_ids, what))

    def decision(self, x: dict[str, Any], at: str, artifacts: set[str]) -> Decision:
        self.keys(x, at, "types.decisions")
        id = self.word(x.get("id"), f"{at}.id")
        on = tuple(
            self.ref(a, f"{at}.on", artifacts, "un type d'artefact de ce type de carte ([[types.artifacts]])")
            for a in self.items(x.get("on", []), f"{at}.on")
        )
        raw = self.tables(x.get("options", []), f"{at}.options")
        options = tuple(self.option(o, f"{at}.options[{i}]") for i, o in enumerate(raw))
        self.unique([o.id for o in options], f"{at}.options")
        if not any(o.green for o in options):
            raise self.bad(f"{at}.options", "au moins une option verte (green = true)")
        return Decision(id, self.label(x.get("label"), id, f"{at}.label"), options, on)

    def option(self, o: dict[str, Any], at: str) -> Option:
        self.keys(o, at, "types.decisions.options")
        id = self.word(o.get("id"), f"{at}.id")
        green, note, closes = (self.flag(o, key, at) for key in ("green", "note", "closes"))
        if green and closes:
            raise self.bad(f"{at}.closes", "une option verte ne ferme pas la carte")
        return Option(id, self.label(o.get("label"), id, f"{at}.label"), green, note, closes)

    def post(self, value: Any, at: str, function: str) -> Post:
        """A post of this function (ADR 0042, D3, amended): an agent; or, to say its threshold (D6) or its brief (ADR 0067), its long form,
        a table of its `agents` (an agent), its `threshold` and its `brief`. A post has one agent: a list or a table of weights is refused."""
        if isinstance(value, dict) and ("agents" in value or "threshold" in value or "brief" in value):
            if not isinstance(value.get("agents"), (str, list, dict)):
                raise self.bad(
                    at, "la forme longue d'un poste nomme ses agents : { agents = <un poste>, threshold = <en %>, brief = <texte> }"
                )
            self.keys(value, at, "post")
            brief = value.get("brief", "")
            if "brief" in value and (not isinstance(brief, str) or not brief.strip()):
                raise self.bad(f"{at}.brief", "un texte non vide est attendu : le travail à faire à ce poste")
            threshold = value.get("threshold", 0)
            if "threshold" in value and (not isinstance(threshold, int) or isinstance(threshold, bool) or not 1 <= threshold <= 100):
                raise self.bad(
                    f"{at}.threshold", f"une part de la fenêtre de contexte, en pour cent, un entier de 1 à 100, pas {threshold!r}"
                )
            tunable = value.get("tunable", False)
            if "tunable" in value and function != HANDLER:
                raise self.bad(
                    f"{at}.tunable",
                    "se déclare dans la forme longue du handler d'un type : types[].handler = { agents = …, tunable = true }",
                )
            if not isinstance(tunable, bool):
                raise self.bad(f"{at}.tunable", f"true ou false, pas {tunable!r}")
            return replace(self.post(value["agents"], f"{at}.agents", function), threshold=threshold, brief=brief.strip(), tunable=tunable)
        if isinstance(value, str):
            return Post(function, self.agent_named(value, at))
        if isinstance(value, (list, dict)):
            raise self.bad(at, f"un poste n'a qu'un agent : {NAME_AN_AGENT.format(key=at)} (ni liste d'agents, ni poids)")
        raise self.bad(at, 'un poste prend un agent ("<id>")')

    def agent_named(self, value: Any, at: str) -> str:
        """An agent named: its id."""
        if not isinstance(value, str) or not ROLE.fullmatch(value):
            raise self.bad(at, f"le nom d'un agent, un mot en minuscules, pas {value!r}")
        return value

    def artifacts_first(self, value: Any) -> tuple[str, ...]:
        """The board's `[artifacts] first` (card 556): the artifact types its cards read first in each group, each one a card type declares, once."""
        a = self.table(value, "artifacts")
        self.keys(a, "artifacts", "artifacts")
        what = "un type d'artefact d'un type de carte ([[types.artifacts]])"
        found = [
            self.ref(x, f"artifacts.first[{i}]", self.artifact_ids, what)
            for i, x in enumerate(self.items(a.get("first", []), "artifacts.first"))
        ]
        self.unique(found, "artifacts.first")
        return tuple(found)

    def activity(self, value: Any) -> Activity:
        a = self.table(value, "activity")
        self.keys(a, "activity", "activity")
        first = a.get("first", AWAITS)
        if first not in (AWAITS, FAILED):
            raise self.bad("activity.first", f"{AWAITS} ou {FAILED}, pas {first!r}")
        late = a.get("late", 0)
        if "late" in a and (not isinstance(late, int) or isinstance(late, bool) or not 1 <= late <= LATE_MAX):
            raise self.bad("activity.late", f"des minutes, de 1 à {LATE_MAX} (une semaine), pas {late!r}")
        return Activity(first, late)

    def lots(self, value: Any) -> tuple[Post | None, str]:
        """The board's `[lots]` (ADR 0123, D7 and D8): the post of its lot steward and what a lot means on it, one of them at least."""
        w = self.table(value, "lots")
        self.keys(w, "lots", "lots")
        if not w:
            raise self.bad("lots", f'[lots] dit au moins une clé : meaning = "…" (ce qu\'un lot veut dire) ou {STEWARD} = "<agent>"')
        meaning = self.text(w["meaning"], "lots.meaning", required=True, one_line=False) if "meaning" in w else ""
        if len(meaning) > LOT_MEANING_MAX:
            raise self.bad("lots.meaning", f"{LOT_MEANING_MAX} caractères au plus, pas {len(meaning)}")
        return self.post(w[STEWARD], f"lots.{STEWARD}", LOT_STEWARD) if STEWARD in w else None, meaning

    def watch(self, value: Any) -> Watch:
        """The board's watch (ADR 0046): its task stewards' post and its threshold, both required, its pool, and `silent`, a second threshold
        for a card at work that says nothing, which it may leave out (ADR 0046, D2 bis)."""
        w = self.table(value, "watch")
        self.keys(w, "watch", "watch")
        if STEWARD not in w:
            raise self.bad(f"watch.{STEWARD}", NAME_AN_AGENT.format(key=STEWARD) + ", dans [watch]")
        steward = self.post(w[STEWARD], f"watch.{STEWARD}", TASK_STEWARD)
        if "stalled" not in w:
            raise self.bad("watch.stalled", 'depuis combien de temps une carte arrêtée est signalée : stalled = "30m" (de 1m à 7d)')
        stalled = self.minutes(w["stalled"], "watch.stalled")
        silent = self.minutes(w["silent"], "watch.silent", '"45m"') if "silent" in w else 0
        pool = w.get("pool", WATCH_POOL)
        if not isinstance(pool, int) or isinstance(pool, bool) or not 1 <= pool <= POOL_MAX:
            raise self.bad("watch.pool", f"le nombre de cartes d'un task steward, un entier de 1 à {POOL_MAX}, pas {pool!r}")
        tries = w.get("tries", WATCH_TRIES)
        if not isinstance(tries, int) or isinstance(tries, bool) or not 1 <= tries <= TRIES_MAX:
            raise self.bad(
                "watch.tries",
                f"les fois qu'une carte arrêtée est signalée avant qu'on interroge le Directeur, un entier de 1 à {TRIES_MAX}, pas {tries!r}",
            )
        return Watch(steward, stalled, pool, silent, tries)

    def targets(self, value: Any, cards: Cycle) -> Targets:
        """The board's targets (ADR 0078): a cost and a lead by type, a stay by state, each one indicative. A type or a state the board
        does not declare is refused, and so is a stay at an end state, where a card is done."""
        t = self.table(value, "targets")
        self.keys(t, "targets", "targets")
        types = {x.id for x in cards.types}
        states = {x.id: x for x in cards.states}

        def each(measure: str, known: set[str], what: str) -> dict[str, Any]:
            found = self.table(t.get(measure, {}), f"targets.{measure}")
            for id in found:
                if id not in known:
                    raise self.bad(f"targets.{measure}.{id}", f"{id!r} n'est pas {what} du board")
            return found

        cost = {id: self.cost(v, f"targets.cost.{id}") for id, v in each("cost", types, "un type").items()}
        lead = {id: self.minutes(v, f"targets.lead.{id}", '"2d"', LEAD_MAX) * 60 for id, v in each("lead", types, "un type").items()}
        stay = each("stay", set(states), "un état")
        for id in stay:
            if states[id].end:
                raise self.bad(f"targets.stay.{id}", "un état de fin : une carte qui y est est finie, elle n'y séjourne plus")
        return Targets(
            tuple(cost.items()),
            tuple(lead.items()),
            tuple((id, self.minutes(v, f"targets.stay.{id}", '"15m"') * 60) for id, v in stay.items()),
            self.usual(t.get("usual", {})),
        )

    def usual(self, value: Any) -> tuple[Usual, ...]:
        """The figures the board tracks (ADR 0078, card 260): one table per name of the vocabulary (`TRACKABLE`), each with its side
        (required) and at most two targets on that side, `low` < `high`, in the figure's unit. Returned in the vocabulary's order."""
        found = self.table(value, "targets.usual")
        for name in found:
            if name not in TRACKABLE:
                raise self.bad(f"targets.usual.{name}", f"{name!r} n'est pas une métrique suivie (connues : {', '.join(TRACKABLE)})")
        out = []
        for name in sorted(found, key=TRACKABLE.index):
            at = f"targets.usual.{name}"
            if not isinstance(found[name], dict):
                raise self.bad(at, f'une table est attendue : {name} = {{ side = "low" }}')
            e = found[name]
            self.keys(e, at, "targets.usual.figure")
            side = e.get("side")
            if side not in SIDES:
                raise self.bad(f"{at}.side", f"le côté surveillé, requis : {' ou '.join(f'"{s}"' for s in SIDES)}, pas {side!r}")
            targets = {k: self.number(e[k], f"{at}.{k}") for k in ("low", "high") if k in e}
            for k in targets:
                if name in ("cost", "lead", "stay"):
                    raise self.bad(
                        f"{at}.{k}", f"le coût, le délai et le séjour se suivent sans cible ici : elle se fixe dans `targets.{name}`"
                    )
                if side not in (k, "both"):
                    raise self.bad(
                        f"{at}.{k}", f'une cible `{k}` se lit du côté {k} : le côté surveillé est "{side}", écris side = "{k}" ou "both"'
                    )
            if len(targets) == 2 and targets["low"] >= targets["high"]:
                raise self.bad(at, f"`low` doit être inférieur à `high`, pas {targets['low']} et {targets['high']}")
            out.append(Usual(name, side, targets.get("low"), targets.get("high")))
        return tuple(out)

    def number(self, value: Any, at: str) -> float:
        """A target set by hand: a finite number, in the unit of its figure."""
        if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
            raise self.bad(at, f"un nombre fini, dans l'unité du chiffre (80 pour 80 %), pas {value!r}")
        return float(value)

    def cost(self, value: Any, at: str) -> float:
        """A target cost: a number of dollars above 0."""
        if isinstance(value, bool) or not isinstance(value, int | float) or not 0 < value < math.inf:
            raise self.bad(at, f"un coût en dollars, un nombre au-dessus de 0 (8 ou 2.5), pas {value!r}")
        return float(value)

    def tests(self, value: Any) -> tuple[TestStep, ...]:
        raw = self.tables(value, "test")
        if len(raw) > TEST_STEPS_MAX:
            raise self.bad("test", f"{TEST_STEPS_MAX} étapes de test au plus, pas {len(raw)}")
        found = tuple(self.test_step(x, f"test[{i}]") for i, x in enumerate(raw))
        self.unique([s.id for s in found], "test")
        return found

    def test_step(self, x: dict[str, Any], at: str) -> TestStep:
        self.keys(x, at, "test")
        id = self.word(x.get("id"), f"{at}.id")
        argv = self.argv(x.get("run"), f"{at}.run", "une étape")
        if argv[:2] == ("debussy", "run"):
            raise self.bad(f"{at}.run", "une étape lourde se met en file d'elle-même : heavy = true, pas debussy run")
        report = self.directory(x.get("report", ""), f"{at}.report")  # a file is named as a folder is: relative, never above
        return TestStep(id, argv, self.directory(x.get("cwd", ""), f"{at}.cwd"), self.flag(x, "heavy", at), report)

    def argv(self, value: Any, at: str, what: str) -> tuple[str, ...]:
        """A command split like a shell would and run WITHOUT one (a test step's, a server's): required; an operator is refused, and says
        what to do instead."""
        text = self.text(value, at, required=True)
        try:
            lexer = shlex.shlex(text, posix=True, punctuation_chars=True)  # `make;` is `make` and `;`: an operator is a word of its own
            lexer.whitespace_split = True
            argv = tuple(lexer)
        except ValueError as e:
            raise self.bad(at, f"la commande ne se découpe pas ({e}) : des guillemets mal fermés ?") from None
        if operators := sorted(set(argv) & SHELL_OPERATORS):
            raise self.bad(
                at, f"{what} se lance sans shell : « {operators[0]} » n'y a pas de sens ; un script, ou sh -c '…', ou une étape de plus"
            )
        return argv

    def directory(self, value: Any, at: str) -> str:
        """A folder of the repository, relative to its root and never above it: normalised, empty for the root itself."""
        text = self.text(value, at)
        if text.startswith("/") or ".." in text.split("/"):
            raise self.bad(at, f"un dossier du dépôt, relatif à sa racine et jamais au-dessus, pas {text!r}")
        normal = posixpath.normpath(text) if text else ""
        return "" if normal == "." else normal

    def routines(self, value: Any, cards: Cycle) -> tuple[Routine, ...]:
        raw = self.tables(value, "routines")
        if raw and not cards.types:
            raise self.bad(
                "routines", "un board qui déclare des routines déclare au moins un type de carte ([[types]]) : sans type, aucune ne s'ouvre"
            )
        found = tuple(self.routine(x, f"routines[{i}]", {t.id for t in cards.types}) for i, x in enumerate(raw))
        self.unique([r.id for r in found], "routines")
        return found

    def routine(self, x: dict[str, Any], at: str, types: set[str]) -> Routine:
        self.keys(x, at, "routines")
        id = self.word(x.get("id"), f"{at}.id")
        minutes = self.minutes(x.get("every"), f"{at}.every")
        type = self.ref(x["type"], f"{at}.type", types, "un type de carte du board ([[types]])") if "type" in x else ""
        when = self.table(x.get("when", {}), f"{at}.when")
        self.keys(when, f"{at}.when", "routines.when")
        quota = self.among(when["quota"], f"{at}.when.quota", ROUTINE_QUOTAS, "un niveau du quota") if "quota" in when else ""
        places = when.get("places", 0)
        if "places" in when and (not isinstance(places, int) or isinstance(places, bool) or not 1 <= places <= CAPACITY_MAX):
            raise self.bad(f"{at}.when.places", f"un nombre de places, de 1 à {CAPACITY_MAX}, pas {places!r}")
        return Routine(
            id,
            self.label(x.get("label"), id, f"{at}.label"),
            minutes,
            self.text(x.get("title"), f"{at}.title", required=True),
            type,
            self.text(x.get("brief", ""), f"{at}.brief", one_line=False),
            quota,
            places,
            self.flag(when, "empty", f"{at}.when"),
            self.flag({"on": True, **x}, "on", at) and "arms" not in x,  # one that arms is born off
            self.arms(x["arms"], f"{at}.arms", types) if "arms" in x else None,
        )

    def arms(self, value: Any, at: str, types: set[str]) -> Arms:
        t = self.table(value, at)
        self.keys(t, at, "routines.arms")
        return Arms(
            self.word(t.get("group"), f"{at}.group"), self.ref(t.get("type"), f"{at}.type", types, "un type de carte du board ([[types]])")
        )

    def presets(self, value: Any, cards: Cycle) -> tuple[Preset, ...]:
        found = tuple(self.preset(x, f"presets[{i}]", cards) for i, x in enumerate(self.tables(value, "presets")))
        self.unique([p.id for p in found], "presets")
        return found

    def preset(self, x: dict[str, Any], at: str, cards: Cycle) -> Preset:
        self.keys(x, at, "presets")
        id = self.word(x.get("id"), f"{at}.id")
        known = {s.id for s in cards.states}
        capacity = self.capacity(x["capacity"], f"{at}.capacity") if "capacity" in x else None
        states = tuple(
            (self.ref(s, f"{at}.states", known, "un état du board"), self.capacity(n, f"{at}.states.{s}"))
            for s, n in self.table(x.get("states", {}), f"{at}.states").items()
        )
        paused = None
        if "paused" in x:
            held = self.table(x["paused"], f"{at}.paused")
            self.keys(held, f"{at}.paused", "presets.paused")
            working = {s.id for s in cards.states if not s.end}
            paused = tuple(
                self.ref(s, f"{at}.paused.states", working, "un état où l'on travaille : un état final n'a pas de pause")
                for s in self.items(held.get("states", []), f"{at}.paused.states")
            )
        return Preset(id, self.label(x.get("label"), id, f"{at}.label"), capacity, states, paused)

    def capacity(self, value: Any, at: str) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= CAPACITY_MAX:
            raise self.bad(at, f"une capacité, de 0 à {CAPACITY_MAX} (0 : sans limite), pas {value!r}")
        return value

    def columns(self, value: Any, states: tuple[State, ...]) -> tuple[Column, ...]:
        if value is None:
            return tuple(Column(s.id, s.label, (s.id,)) for s in states)
        cols: list[Column] = []
        seen: dict[str, str] = {}
        for i, c in enumerate(self.tables(value, "columns")):
            at = f"columns[{i}]"
            self.keys(c, at, "columns")
            id = self.word(c.get("id"), f"{at}.id")
            held = tuple(
                self.ref(x, f"{at}.states", self.state_ids, "un état du board") for x in self.items(c.get("states"), f"{at}.states")
            )
            for x in held:
                if x in seen:
                    raise self.bad(f"{at}.states", f"{x} est déjà dans la colonne {seen[x]}")
                seen[x] = id
            cols.append(Column(id, self.label(c.get("label"), id, f"{at}.label"), held, self.flag(c, "drain", at)))
        self.unique([c.id for c in cols], "columns")
        if missing := [s.id for s in states if s.id not in seen]:
            raise self.bad("columns", f"chaque état est dans une colonne : {', '.join(missing)} n'est dans aucune")
        return tuple(cols)

    def artifact(self, a: dict[str, Any], at: str) -> ArtifactType:
        self.keys(a, at, "types.artifacts")
        id = self.word(a.get("id"), f"{at}.id")
        group = self.label(a["group"], "", f"{at}.group") if "group" in a else ""
        form = a.get("form", "file")
        if form not in FORMS:
            raise self.bad(f"{at}.form", f"{' ou '.join(FORMS)}, pas {form!r}")
        f = FORMS[form]
        interactive = a.get("interactive", f.interactives[0])
        if interactive not in INTERACTIVES:
            raise self.bad(f"{at}.interactive", f"{', '.join(INTERACTIVES[:-1])} ou {INTERACTIVES[-1]}, pas {interactive!r}")
        if interactive not in f.interactives:
            raise self.bad(
                f"{at}.interactive",
                f'un DAG est toujours interactif, ses boîtes non traitées suspendent le verdict : interactive = "always", pas {interactive!r}',
            )
        description = self.text(a.get("description", ""), f"{at}.description", one_line=False)
        if len(description) > DESCRIPTION_MAX:
            raise self.bad(f"{at}.description", f"{DESCRIPTION_MAX} caractères au plus")
        axes = self.axes(a["axes"], f"{at}.axes") if "axes" in a else ()
        if axes and not f.shots:
            raise self.bad(f"{at}.axes", "des axes ne se déclarent que sur un artefact de forme captures")
        default = self.default(a["default"], axes, f"{at}.default") if "default" in a else ()
        if "recipe" in a and not f.recipe:
            raise self.bad(f"{at}.recipe", "une recette se cite depuis server, captures, file ou link")
        if "recipe" in a and "skill" in a:
            raise self.bad(f"{at}.skill", "une seule source : le skill de la recette")
        run: tuple[str, ...] = ()
        cwd, repository, ready, recipe = "", "", 0, ""
        if f.recipe == "serves":
            run, cwd, repository, ready, recipe = self.server(a, at)
        elif "recipe" in a:
            run, cwd, repository, ready, recipe = self.cite(a, at, f.recipe)
        contract = ""
        if "contract" in a:
            if not f.text:
                raise self.bad(f"{at}.contract", "un contrat ne se déclare que sur un artefact de forme file")
            contract = self.text(a["contract"], f"{at}.contract", required=True)
        plan = self.flag(a, "plan", at)
        if plan and not f.text:
            raise self.bad(f"{at}.plan", "un plan ne se déclare que sur un artefact de forme file")
        findings = self.flag(a, "findings", at)
        if findings and not f.text:
            raise self.bad(f"{at}.findings", "une revue ne se déclare que sur un artefact de forme file")
        walkthrough = self.flag(a, "walkthrough", at)
        if walkthrough and not f.text:
            raise self.bad(f"{at}.walkthrough", "une visite ne se déclare que sur un artefact de forme file")
        if walkthrough and (plan or findings or contract):
            raise self.bad(f"{at}.walkthrough", "la visite est un autre artefact que le plan, la revue ou le contrat")
        publish = ""
        publish_run: tuple[str, ...] = ()
        if "publish" in a:
            if f.recipe != "merges":
                raise self.bad(f"{at}.publish", "une recette de publication se cite depuis un lien")
            publish_run, _, _, _, publish = self.cite(a, at, "publishes", "publish")
        handoff = self.flag(a, "handoff", at)
        if handoff and not f.handed:
            raise self.bad(
                f"{at}.handoff", "une remise est un fichier, un lien ou des captures : les autres formes ne se citent pas par version"
            )
        cite = a.get("cite", True)
        if not isinstance(cite, bool):
            raise self.bad(f"{at}.cite", "true ou false")
        skill = self.word(a["skill"], f"{at}.skill") if "skill" in a else self.recipes[recipe][1].skill if recipe else ""
        return ArtifactType(
            id,
            self.label(a.get("label"), id, f"{at}.label"),
            group,
            form,
            self.flag(a, "optional", at),
            interactive,
            description=description,
            axes=axes,
            default=default,
            skill=skill,
            run=run,
            cwd=cwd,
            repository=repository,
            recipe=recipe,
            publish=publish,
            publish_run=publish_run,
            ready=ready,
            contract=contract,
            plan=plan,
            findings=findings,
            walkthrough=walkthrough,
            handoff=handoff,
            cite=cite,
        )

    def server(self, a: dict[str, Any], at: str) -> tuple[tuple[str, ...], str, str, int, str]:
        """What a server artifact launches (ADR 0099): the command, folder, repository and delay of the recipe it cites, which it must."""
        if "recipe" not in a:
            raise self.bad(f"{at}.recipe", 'un serveur cite une recette du board ([[recipes]]) : recipe = "<id>"')
        found = self.cite(a, at, "serves")
        self.served.add(found[4])
        return found

    def cite(self, a: dict[str, Any], at: str, kind: str, key: str = "recipe") -> tuple[tuple[str, ...], str, str, int, str]:
        """The recipe an artifact cites under `key`, resolved, by `kind` ("produces", "serves", "merges": the use its form gives it; or "publishes": a link's second recipe, card 545, which takes `{review}` too). A recipe that produces files (cited by captures or a file) has `{out}` in its
        command; one that a server launches has none; one that a link cites is run by the Director from the card, PR by PR (card 471): in the
        bench of the card, so no `cwd` nor `repository`, and no word `{…}` but `{url}`, `{number}`, `{repository}` and `{card}`. A recipe cited
        by two kinds is refused where the second cites it."""
        word = self.word(a[key], f"{at}.{key}")
        if word not in self.recipes:
            raise self.bad(f"{at}.{key}", f"une recette du board ([[recipes]]), pas {word!r} : {', '.join(self.recipes) or 'aucune'}")
        i, r = self.recipes[word]
        if kind == "produces" and not any("{out}" in w for w in r.argv):
            raise self.bad(
                f"recipes[{i}].run", "une recette citée par captures ou file dit où elle dépose ses fichiers : {out} dans sa commande"
            )
        if kind == "serves" and any("{out}" in w for w in r.argv):
            raise self.bad(f"recipes[{i}].run", "{out} est le dossier d'une recette qui produit des fichiers : un serveur n'en dépose pas")
        if kind in ("merges", "publishes"):
            self.merge_recipe(i, r, PUBLISH_VARIABLES if kind == "publishes" else MERGE_VARIABLES)
        if self.cited_as.setdefault(word, kind) != kind:
            raise self.bad(
                f"recipes[{i}].run",
                f"une recette n'a qu'un usage : déjà citée par {self.cited_as[word]!r}, elle ne l'est pas aussi par {kind!r}",
            )
        self.cited.add(word)
        return r.argv, r.cwd, r.repository, r.ready, word

    def merge_recipe(self, i: int, r: Recipe, variables: tuple[str, ...]) -> None:
        """What a link may cite: a command the Director runs in the bench of the card, outside any repository, with four variables."""
        for w in r.argv:
            for name in re.findall(r"\{[^{}]*\}", w):
                if name == "{out}":
                    raise self.bad(
                        f"recipes[{i}].run", "{out} est le dossier d'une recette qui produit des fichiers : un lien n'en dépose pas"
                    )
                if name == "{port}":
                    raise self.bad(f"recipes[{i}].run", "{port} est le port d'un serveur : la recette d'un lien n'en lance pas")
                if name[1:-1] not in variables:
                    raise self.bad(
                        f"recipes[{i}].run",
                        f"{name} n'existe pas pour un lien : {', '.join('{' + v + '}' for v in variables)} seulement",
                    )
        if r.cwd:
            raise self.bad(f"recipes[{i}].cwd", "la recette d'un lien tourne dans l'établi de la carte, hors de tout dépôt : pas de cwd")
        if r.repository:
            raise self.bad(
                f"recipes[{i}].repository",
                "la recette d'un lien tourne hors de tout dépôt : pas de repository ({repository} donne owner/name de la PR)",
            )
        if r.ready:
            raise self.bad(f"recipes[{i}].ready", "ready est le délai d'un serveur pour répondre : la recette d'un lien n'en a pas")

    def default(self, value: Any, axes: tuple[tuple[str, tuple[str, ...]], ...], at: str) -> tuple[tuple[str, str], ...]:
        """The config of reference of captures: a value of a declared axis, for some axes or all (the others take their first value)."""
        known = dict(axes)
        given = []
        for name, v in self.table(value, at).items():
            if name not in known:
                raise self.bad(f"{at}.{name}", f"{name!r} n'est pas un axe déclaré dans axes")
            if v not in known[name]:
                raise self.bad(f"{at}.{name}", f"{v!r} n'est pas une valeur de l'axe {name} ({', '.join(known[name])})")
            given.append((name, v))
        return tuple(given)

    def axes(self, value: Any, at: str) -> tuple[tuple[str, tuple[str, ...]], ...]:
        """The axes of captures: a table, an axis (a word) a list of its values (words, unique), a few axes, a few values."""
        table = self.table(value, at)
        if len(table) > AXES_MAX:
            raise self.bad(at, f"{AXES_MAX} axes au plus")
        axes = []
        for name, values in table.items():
            self.word(name, f"{at}.{name}")
            listed = [self.word(v, f"{at}.{name}") for v in self.items(values, f"{at}.{name}")]
            if not listed or len(listed) > AXIS_VALUES_MAX:
                raise self.bad(f"{at}.{name}", f"de 1 à {AXIS_VALUES_MAX} valeurs")
            self.unique(listed, f"{at}.{name}")
            axes.append((name, tuple(listed)))
        return tuple(axes)

    def not_optional(self, type: str, at: str, optional: set[str]) -> str:
        """A type an entry asks for: never an optional one, which a card may go without. An entry (`when`), which names a type for every
        card type, is held to those any type of the cycle declares optional: an id optional in one type and not in another is refused
        there. A decision's `on` may name an optional type (ADR 0021, card 67)."""
        if type in optional:
            raise self.bad(at, f"un artefact optionnel ne peut pas être exigé : {type!r} est optional = true")
        return type

    def bad(self, at: str, why: str) -> Exception:
        return invalid("DEFINITION", f"{at} : {why}" if at else why)

    def keys(self, t: dict[str, Any], at: str, table: str) -> None:
        """Refuses the first key of `t` (at `at`) that the grammar's `table` (a pattern of `KEYS`) does not read."""
        known = KEYS[table]
        if unknown := sorted(set(t) - known):
            raise self.bad(f"{at}.{unknown[0]}" if at else unknown[0], f"clé inconnue (connues : {', '.join(sorted(known))})")

    def table(self, value: Any, at: str) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise self.bad(at, "une table est attendue")
        return value

    def tables(self, value: Any, at: str) -> list[dict[str, Any]]:
        if not isinstance(value, list) or not all(isinstance(x, dict) for x in value):
            raise self.bad(at, f"une liste de tables est attendue ([[{at}]])")
        return value

    def items(self, value: Any, at: str) -> list[Any]:
        if not isinstance(value, list):
            raise self.bad(at, "une liste est attendue")
        return value

    def text(self, value: Any, at: str, *, required: bool = False, one_line: bool = True) -> str:
        if not isinstance(value, str) or (required and not value.strip()):
            raise self.bad(at, "un texte non vide est attendu" if required else "un texte est attendu")
        if one_line and ("\n" in value or len(value) > LABEL_MAX * 2):
            raise self.bad(at, f"une ligne, {LABEL_MAX * 2} caractères au plus")
        return value.strip()

    def flag(self, t: dict[str, Any], name: str, at: str) -> bool:
        v = t.get(name, False)
        if not isinstance(v, bool):
            raise self.bad(f"{at}.{name}", "true ou false")
        return v

    def label(self, value: Any, default: str, at: str) -> str:
        if value is None:
            return default
        label = self.text(value, at, required=True)
        if len(label) > LABEL_MAX:
            raise self.bad(at, f"{LABEL_MAX} caractères au plus")
        return label

    def among(self, value: Any, at: str, known: tuple[str, ...], what: str) -> str:
        if value not in known:
            raise self.bad(at, f"{what} parmi {', '.join(known)}, pas {value!r}")
        return str(value)

    def word(self, value: Any, at: str) -> str:
        if not isinstance(value, str) or not WORD.fullmatch(value):
            raise self.bad(at, f"un mot est attendu (minuscules, chiffres, _ -, 40 au plus), pas {value!r}")
        return value

    def ref(self, value: Any, at: str, known: set[str], what: str) -> str:
        word = self.word(value, at)
        if word not in known:
            raise self.bad(at, f"{word!r} n'est pas {what}")
        return word

    def unique(self, ids: list[str], at: str) -> None:
        if twice := sorted({x for x in ids if ids.count(x) > 1}):
            raise self.bad(at, f"{twice[0]} est déclaré deux fois")
