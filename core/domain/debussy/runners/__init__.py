"""The module Runners (ADR 0106): the register of the places where runs happen. A module of the domain, not a brick: it has no command,
no route and no screen of its own yet, and it names no brick: a runner is a Director's login and a name, and it reads nothing else.
In French, a runner is an *atelier*, and the Hub is the *siège*.

    runners = Runners(ledger, folder)            # its table, `runners` (SCHEMA_V1): the Hub's runner is its first row, `''`, shared
    runners.list()                               # every runner (`RunnerView`), the Hub's and those retired
    runners.of("jc")                             # the id of the runner the Director works at, `HUB` (`''`) when they have none
    runners.join("jc", "laptop", id=…, token=…)  # a machine joins: its token renewed from its own folder, else a new runner and the old retired

    serve(hub, {"run": performer}, folder).turn()   # a runner's half: it takes its Hub's orders once each, in order, and entrusts each to its family's `Performer`

Behind it: model.py (`HUB`, `PROTOCOL`, `renews`: pure), store.py (its table), service.py (`Runners`), views.py (`RunnerView`, `Joined`, `Order`,
`Report`, `Taken`), hub.py (`Hub`, what a runner asks of its Hub, and `HubInMemory`, its adapter in the Hub's own process), http.py (`HubHttp`, its adapter across the network, pinned by the door's fingerprint) and serve.py (`serve`,
`Performer`: the runner's turn)."""

from pathlib import Path

from debussy.kernel.sqlite import Ledger
from debussy.runners.http import HubHttp
from debussy.runners.hub import Hub, HubInMemory
from debussy.runners.model import HUB, PROTOCOL
from debussy.runners.serve import Performer, Serve, serve
from debussy.runners.service import Runners
from debussy.runners.store import SCHEMA_V1, SCHEMA_V2
from debussy.runners.views import Joined, Order, Report, RunnerView, Taken

__all__ = [
    "HUB",
    "PROTOCOL",
    "SCHEMA_V1",
    "SCHEMA_V2",
    "Hub",
    "HubHttp",
    "HubInMemory",
    "Joined",
    "Order",
    "Performer",
    "Report",
    "RunnerView",
    "Runners",
    "Serve",
    "Taken",
    "serve",
    "wire",
]


def wire(ledger: Ledger, folder: Path) -> Runners:
    """The module on the ledger, its streams under `folder`."""
    return Runners(ledger, folder)
