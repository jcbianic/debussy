"""debussy_gateway: Debussy over HTTP, for the console. The console holds no rule: it relays these routes.

    app.py       `create_app(debussy)`: /health, the translation of a `DomainError` into HTTP, the engine's pass, a router per brick
    session.py   the Session brick's routes, /sessions/…
    director.py  the Director's door before every route: a session of a day, opened by their login or key (ADR 0027)

Adding a brick: its router module here, its line in `app.ROUTERS`."""
