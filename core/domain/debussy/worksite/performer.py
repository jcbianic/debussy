"""performer: the chantier of an atelier, done at the atelier (ADR 0106, D1: the family `site`). `SitePerformer(folder)` performs the orders
`site.open`, `site.clear` and `site.clone` that `Worksites` wrote at the Hub, with a `Worksites` of its own on `<folder>/sites`: the same code,
the same rules (a work folder whose work is not pushed is never removed). It never clones: the default clone of a repository, `<folder>/clones/<name>`,
is its owner's to make (ADR 0063), and `site.clone` only says whether it is there.

Interface: `SitePerformer`; its orders are `perform`ed once, each ends at once (nothing goes on, `pump` does nothing)."""

from __future__ import annotations

import json
from pathlib import Path

from debussy import git
from debussy.runners import Hub, Order, Report
from debussy.worksite.model import SITE_CLEAR, SITE_CLONE, SITE_DIR, SITE_OPEN
from debussy.worksite.service import Worksites


class SitePerformer:
    def __init__(self, folder: Path):
        self._folder, self._sites = folder, Worksites(folder / SITE_DIR)

    def perform(self, order: Order, secret: str, hub: Hub) -> Report | None:
        body = json.loads(order.body)
        if order.kind == SITE_OPEN:
            # no repository: the folder alone is wanted, and `open` makes it with one empty work folder
            made = self._sites.open(str(body["key"]), list(body["repositories"]) or [""])
            return Report(code=0) if made else Report(code=1, why="le chantier ne s'ouvre pas ici")
        if order.kind == SITE_CLEAR:
            kept = self._sites.clear(str(body["key"]))
            return Report(code=0, why=("gardés : " + ", ".join(Path(k).name for k in kept)) if kept else "")
        if order.kind == SITE_CLONE:
            name = str(body["name"])
            there = "/" not in name and name not in ("", "..") and git.is_repository(self._folder / "clones" / name)
            return Report(code=0) if there else Report(code=1, why=f"pas de clone {name!r} à l'atelier")
        return Report(code=1, why=f"pas de cette sorte ici : {order.kind}")

    def pump(self, hub: Hub) -> None:
        pass
