"""kernel: what every brick shares and no brick owns. No brick's rule lives here, and nothing here imports a brick.

caller.py    who asks: the director, a session (by its id), the engine (`Caller`); declared, never proven
errors.py    `DomainError` and its three kinds (not found, invalid, refused), that the CLI and the gateway translate
clock.py     the time stamps and the ids, injected into the bricks so a test can read them
sqlite.py    `Ledger`: one SQLite file, its numbered migrations, its transactions (Debussy has one: `debussy.schema`)
media.py     where a brick keeps the files deposited on what it holds, in the runtime, outside any session's folder (`Media`)
settings.py  where Debussy keeps its state (home, the instance, runtime, the ledger's path, PAUSE) and the environment, for each
             brick to read its own variables when it wires itself
instance.py  the instance Debussy runs for, from its `debussy.toml`, and which Debussy runs (ADR 0015); not a brick
text.py      the shapes of text every brick shares: a title, one line of 120 characters at most
views.py     `View`, the base of every brick's views: every field always there, as the OpenAPI schema says (ADR 0016)
work.py      the environment of the work launched for an agent: no context of the instance, its launcher first on the PATH (ADR 0073)"""
