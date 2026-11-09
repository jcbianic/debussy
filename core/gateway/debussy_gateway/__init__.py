"""debussy_gateway: Debussy over HTTP, for the console. The console holds no rule: it relays these routes.

    app.py       `create_app(debussy)`: /health, the translation of a `DomainError` into HTTP, the engine's pass, a router per brick
    session.py   the Session brick's routes, /sessions/…
    director.py  the Director's key: the door before every route, and where the console's browser gives the key (ADR 0023)

Adding a brick: its router module here, its line in `app.ROUTERS`."""
