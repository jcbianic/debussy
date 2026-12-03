"""views: what the module Runners answers. A view is pure: the service reads, the view shows."""

from __future__ import annotations

from debussy.kernel.views import View


class RunnerView(View):
    id: str  # `''` for the Hub's; never shown to a person (its name is)
    director: str  # the login of its Director, `''` for the Hub's: the shared work
    name: str
    joined_at: str
    seen_at: str
    retired_at: str
    protocol: int
    absent: str  # why no work goes there now (`silencieux depuis …`, `retiré depuis …`), `''` when it may: the rule is the register's, the console shows it


class Joined(View):
    """What a join gives back: the runner's id and its token, in clear this once (only its hash is kept)."""

    id: str
    token: str


class Order(View):
    """An order written for a runner: what to do (`kind`, `body`, both opaque here), for whom (`ref`, its writer's key), and where it stands."""

    id: int
    runner: str
    kind: str
    body: str
    ref: str
    at: str
    taken_at: str
    cancelled_at: str
    ended_at: str
    report: Report | None


class Report(View):
    """How a runner says an order ended: its code, why, and what it knows of it (`native`, `transcript`: opaque here)."""

    code: int | None  # `None`: the run is gone with no exit code (killed)
    why: str = ""
    native: str = ""
    transcript: str = ""


class Taken(View):
    """What a take gives back: the order and the secret of this take, in clear this once (only its hash is kept)."""

    order: Order
    secret: str
