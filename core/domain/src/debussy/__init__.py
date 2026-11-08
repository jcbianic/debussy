"""debussy: the bricks of Debussy, with no CLI and no HTTP.

    kernel/    what every brick shares and no brick owns: who asks (caller), the errors, the clock, the ledger's machinery, the settings
    session/   the Session brick: its words and rules, its ledger, its runner, and `Sessions`, the one module callers talk to
    build.py   the composition root: the bricks wired on the real adapters (`Debussy`), and their ledgers made ready

A brick is reached from outside (the CLI, the gateway, another brick, an extension) only through its package (`debussy.session`);
its files are its own. `core/tests/test_architecture.py` holds that rule."""
