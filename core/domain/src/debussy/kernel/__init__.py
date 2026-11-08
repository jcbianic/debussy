"""kernel: what every brick shares and no brick owns. Nothing here names a brick.

    caller.py    who asks: the director, a session, the engine (`Caller`); declared, never proven
    errors.py    `DomainError` and its three kinds (not found, invalid, refused), that the CLI and the gateway translate
    clock.py     the time stamps and the ids, injected into the bricks so a test can read them
    sqlite.py    `Ledger`: one SQLite file, its numbered migrations, its transactions; each brick's store is one
    settings.py  where Debussy keeps its state and how it runs, read from the environment (DEBUSSY_*)"""
