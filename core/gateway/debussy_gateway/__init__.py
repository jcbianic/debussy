"""debussy_gateway: Debussy over HTTP, for the console. The console holds no rule: it relays these routes.

    app.py       `create_app(debussy)`: /health, the translation of a `DomainError` into HTTP, the engine's pass, a router per brick
    __init__.py  `Who`, the Director who asks: the one name an extension's route takes from this package (card 446)
    session.py   the Session brick's routes, /sessions/…
    director.py  the Director's door before every route: a session of a day, opened by their login or key (ADR 0027)

Adding a brick: its router module here, its line in `app.ROUTERS`.

`account.py`: the Account brick over HTTP, the Claude Code account the sessions run under (`debussy.account`).
`agent.py`: the Agent brick over HTTP.
`board.py`: the Board brick over HTTP.
`card.py`: the Card brick over HTTP.
`changes.py`: the stream that tells the console the ledger changed (ADR 0087), so that it reads again what it shows when there
    is something new rather than every 2 s.
`cli.py`: the CLI of a run's work, run by the gateway as the session its run token proves, `POST /cli` (card 221, ADR 0075).
`door.py`: the door of the runners as a service of its own, in TLS: `/runners/*`, `/cli` and `/health`, nothing else (card 300, ADR 0106 D6).
`extension.py`: the routes the instance's extensions add to the gateway, found by entry point (ADR 0057, D7).
`plan.py`: the Plan brick over HTTP.
`host.py`: the Host brick over HTTP.
`instance.py`: the instance Debussy runs for, over HTTP (ADR 0015).
`journal.py`: the module Journal over HTTP (ADR 0070).
`kept.py`: the answers given again while the ledger's mark stands (ADR 0126): what the console asks again and again, read once a mark.
`lanes.py`: the turns the reads take: a GET of the ledger one at a time in the readers' lane, a slow one beside it after a lease, a
    read outside the ledger beside them (ADR 0095 D4), each sync route in one hop of the threadpool, and a few that cost less than
    their hop on the loop (`AT_ONCE`).
`limits.py`: the most a person may type where the console asks it, each brick's own numbers, served so the console never copies
    them.
`openapi.py`: the gateway's contract, its OpenAPI document as JSON, printed.
`queue.py`: the Queue brick over HTTP.
`runners.py`: the door of the runners, `/runners/*`: their join, their orders, their streams and the files they fetch, a runner's token its key (card 300, ADR 0106).
"""

from debussy_gateway.director import Who

__all__ = ["Who"]  # the one name an extension takes from here (ADR 0057 D7): `from debussy_gateway import Who`, in its `gateway` module
