"""kernel: what every brick shares and no brick owns. No brick's rule lives here, and nothing here imports a brick.

caller.py    who asks: the director, a session (by its id), the engine (`Caller`); declared, never proven
signature.py the line a gesture's commit carries to say who wrote each file it touches (`signed`), read back
             (`signers`, `unsigned`), and a commit of a file as it is handed up (`Revision`) (card 677)
errors.py    `DomainError` and its three kinds (not found, invalid, refused), that the CLI and the gateway translate
clock.py     the time stamps and the ids, injected into the bricks so a test can read them
sqlite.py    `Ledger`: one SQLite file, its numbered migrations, its transactions (Debussy has one: `debussy.schema`), its mark;
             `Settled`, where a step of the pass last ran whole
media.py     where a brick keeps the files deposited on what it holds, in the runtime, outside any session's folder (`Media`)
settings.py  where Debussy keeps its state (home, the instance, runtime, the ledger's path, PAUSE) and the environment, for each
             brick to read its own variables when it wires itself
instance.py  the instance Debussy runs for, from its `debussy.toml`, and which Debussy runs (ADR 0015); not a brick
text.py      the shapes of text every brick shares: a title, one line of 120 characters at most; a duration in words
period.py    the periods a history of samples is read over, its slots and its buckets, for every brick that keeps one
views.py     `View`, the base of every brick's views: every field always there, as the OpenAPI schema says (ADR 0016)
usual.py     the usual range of a figure, Hampel over the values the caller hands over: a board's last 30 cards, an agent's window (`usual_range`, ADR 0078, D12)
draft.py     where a brick writes the instance's definition: the port `Draft` and `InPlace`, its adapter for a folder with no repository of its own (card 331)
work.py      the environment of the work launched for an agent: no context of the instance, its launcher first on the PATH (ADR 0075)
process.py   whether a group of processes still runs, its zombies aside: what stops a job or a server waits for (`runs`)
stamp.py     where some files stand, by `stat` alone: what a module adds to the ledger's mark for the files the console reads (`stat_stamp`)

`director.py`: the Directors' logins, in the instance's runtime, readable by their user alone (ADR 0027, 0107).
`dotenv.py`: the one reader and writer of a `.env` file's variable, as Vibe reads it (the last line that sets it wins, quotes
    and `export` dropped).
`extension.py`: the extensions an instance turns on, found by Python entry point and loaded at start (ADR 0057).
"""
