"""debussy: the bricks of Debussy, with no CLI and no HTTP.

    kernel/    what every brick shares and no brick owns: who asks (caller), the errors, the clock, the ledger's machinery, the settings
    session/   the Session brick: its words and rules, its ledger, its runner, and `Sessions`, the one module callers talk to
    card/      the Card brick: a piece of work to deliver, its board, its state (a word), its journal; `Cards`, above `Sessions`
    schema.py  the one ledger: every brick's tables, its migrations in order across bricks
    build.py   the composition root: the bricks wired on the real adapters and the ledger (`Debussy`), the ledger made ready

A brick is reached from outside (the CLI, the gateway, another brick, an extension) only through its package (`debussy.session`);
its files are its own. `core/tests/test_architecture.py` holds that rule."""
