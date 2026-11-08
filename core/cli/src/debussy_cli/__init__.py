"""debussy_cli: the `debussy` command. Noun-verb grammar, identifiers are options, never positionals.

    app.py      the root: mounts a noun per brick, `whoami`, `start`
    session.py  `debussy session tell|show|list|stop|archive|sweep`
    start.py    `debussy start`: the ledger, then the gateway and the console together (stack.py: where and what it runs)
    common.py   what every noun shares: the exit codes (one mapping from a `DomainError`'s kind), printing, the derived caller
    wiring.py   where the CLI gets Debussy, the settings and the stack (tests replace them)

Adding a brick: its noun module here, its `add_typer` line in app.py."""
