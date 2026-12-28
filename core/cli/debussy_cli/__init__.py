"""debussy_cli: the `debussy` command. Noun-verb grammar, identifiers are options, never positionals.

    app.py       the root: mounts a noun per brick, and the verbs of no brick (`start`, `stop`, `update`, `test`, `whoami`)
    session.py   `debussy session tell|show|list|stop|archive|sweep`
    start.py     `debussy start`: the ledger, then the gateway and the console together (stack.py: where and what it runs); `debussy stop`.
                 It writes the commands the CLI has, `commands()`, into `<runtime>/cli-commands.json`: the domain judges the commands cited
    _wait.py     what `debussy start` becomes while everything is up and nothing is asked: the waiter, the standard library alone
    checkout.py  `debussy update` (pull, sync, the console's build) and `debussy test` (every check before pushing)
    abreast.py   the steps of a `debussy test` that has the machine to itself, several at once
    common.py    what every noun shares: the exit codes (one mapping from a `DomainError`'s kind), printing, the derived caller
    wiring.py    where the CLI gets Debussy, the settings and the stack (tests replace them)

Adding a brick: its noun module here, its `add_typer` line in app.py.

`account.py`: the Account brick in the CLI, the account of the CLI of agent Debussy's sessions run under (`debussy.account`):
    Claude Code keeps its account, these verbs ask it; Mistral Vibe's is a key kept in the instance's folder; Debussy keeps the
    quota's history.
`agent.py`: the noun of the Agent brick.
`board.py`: the noun of the Board brick.
`brand.py`: the moon `debussy start` opens on, on a terminal.
`card.py`: the noun of the Card brick.
`director.py`: the Directors' logins in the CLI, `debussy director` (ADR 0027, 0107, `kernel.director`): invite, revoke, list and the
    image of each login, which the console's door asks in place of the key `debussy start` prints.
`runner.py`: this machine as a runner of a Hub, `debussy runner` (ADR 0106, card 300): join, serve its orders, and on the Hub list the runners.
`help.py`, `help.toml`: `debussy help`, what an agent reads to learn the CLI by intent (card 541): the topics are the toml's, the page is
    rendered on the card of the session that asks.
`host.py`: the Host brick in the CLI, `debussy host`.
`instance.py`: the instance Debussy runs for (ADR 0015; `debussy.instance`).
`instance_agents.py`: the agent templates Debussy carries, which the instance pulls (ADR 0032, D6 bis; `debussy instance
    agents`).
`instance_avatars.py`: the avatars a library offers, which the instance pulls (ADR 0088; `debussy instance avatars`).
`instance_personas.py`: the personas of the instance (ADR 0096; `debussy instance personas`): the personas a plugged library offers (the kind `persona`, ADR 0093; `cast.toml` is never opened by these).
`journal.py`: the module Journal in the CLI, `debussy journal` (ADR 0070).
`learning.py`: `debussy agent learn`, the one command of the noun `agent` that the Card brick serves (ADR 0042, D8, amended by
    card 168).
`library.py`: what the instance pulls from repositories, whatever the kind (ADR 0093, D9).
`plan.py`: the noun of the Plan brick.
`preflight.py`: what `debussy start` makes sure of before it starts anything, and what it shows the Director once it is up.
`relay.py`: every `debussy` command for an instance runs the Debussy that instance runs on this machine, whichever `debussy` it
    was started with.
`run.py`: the Queue brick in the CLI, `debussy run`.
`skill.py`: the skills of an agent, the instance's catalogue and the libraries they come from (ADR 0066, ADR 0077).
`timing.py`: the relevé in the CLI, `debussy timing`, for the agent that optimises (card 162).
"""
