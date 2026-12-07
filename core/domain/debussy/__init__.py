"""debussy: the bricks of Debussy, with no CLI and no HTTP.

    kernel/    what every brick shares and no brick owns: who asks (caller), the errors, the clock, the ledger's machinery, the settings
    session/   the Session brick: its words and rules, its ledger, its runner, and `Sessions`, the one module callers talk to
    agent/     the Agent brick, above Library: a role held for an owner, played by sessions (ADR 0028); `Assignments`
    host/      the Host brick, beside Session: the machine's measures now and their history; `Host`
    queue/     the Queue brick, beside Session: the line of the long commands sessions ask to run (ADR 0052); `Queue`
    artifact/  the module Artefact, beside Session (ADR 0060; a module, not a brick: it names none): what may be deposited, in which form
    journal/   the module Journal, beside Session (ADR 0062; a module, not a brick: it names none): an owner's append-only lines; `Journal`
    ids/       the module Ids, beside Session (ADR 0076; a module, not a brick: it names none): the registry of the ids the system emits; `Ids`
    git/       the module Git, beside Session (ADR 0063; a module, not a brick: it names none): all the core still asks of git and GitHub
    cycle/     the module Cycle, beside Agent (ADR 0065; a module, not a brick: it names none): a board's rules, in its file's words
    worksite/  the module Chantier, beside Agent (ADR 0083; a module, not a brick: it names none): where an owner works apart; `Worksites`
    library/   the module Library, between Agent and Session (ADR 0093; a module, not a brick: it names none): what the instance pulls from a repository; `Upstream`
    documents/ the module Documents, beside Artefact and Journal (card 385; a module, not a brick: it names none): the documents an agent keeps, read and edited from its page; `Documents`
    runners/   the module Runners, above the kernel (ADR 0106; a module, not a brick: it names none): the register of the places where runs happen; `Runners`
    board/     the Board brick, above Agent: the states a card may enter, read from `boards/<id>.toml`; `Boards`
    card/      the Card brick: a piece of work to deliver, its board, its state (a word), its journal; `Cards`, above `Boards`
    plan/      the Plan brick, above Board and Card, beside the instance's module (ADR 0110): what the Director means to do before a card is born; `Plan`
    instance/  what Debussy does for the instance (ADR 0015; a module, not a brick: no table): its files, sessions; `Keeper`
    runtime/   the Debussy that runs for the instance on this host (ADR 0064; a module: it names none): its versions, its cycle; `Runtime`
    account/   the Account brick, beside Board: the Claude Code account the sessions run under, its quota (ADR 0020); `Accounts`
    schema.py  the one ledger: every brick's tables, its migrations in order across bricks
    build.py   the composition root: the bricks wired on the real adapters and the ledger (`Debussy`), the ledger made ready

A brick is reached from outside (the CLI, the gateway, another brick, an extension) only through its package (`debussy.session`);
its files are its own. `core/tests/test_architecture.py` holds that rule."""
