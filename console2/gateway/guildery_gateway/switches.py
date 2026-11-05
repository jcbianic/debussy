"""F3 : l'état des interrupteurs de la v1 (GET /api/switches, extension Guildery, contract-guildery/releases.ts `SwitchesView`), lu par `guildery.service.switches.Switches` et `guildery.service.budget.Budget` (la même lecture que l'écriture), dans les mêmes
fichiers-drapeaux que la page de la v1 (`guildery.domain.limits.FLAG_FILES` : pause, arrêt dur, orchestre, Discord, auto-amélioration, plus NO_VERIFY ;
operating/budget.json), et les lignes de production (`lines` : l'auto-amélioration, operating/NO_IMPROVE, puis chaque release ouverte, operating/RELEASE_OFF/<version>). Lecture seule, sans appel réseau ; ce qu'un drapeau dit (`text`)
est la première ligne que la v1 y a écrite. Les commandes qui les basculent sont dans release_cmd_switch.py (et ReleaseFlow pour la ligne d'une release) ; `commands` n'annonce que celles qui
sont enregistrées."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import StringConstraints

from guildery.domain import budget_order
from guildery.domain.switches import FLAG_OF, LINE_LABELS, LINES, SWITCHES
from guildery.service.budget import Budget
from guildery.service.switches import Switches

from . import pool as pool_mod, release_cmd_switch as rcs, releases
from .clock import iso, now_iso, utc
from .models import View
from .paths import state_home
from .release_commands import HANDLERS

SwitchName = Literal["pause", "build", "discord", "verify"]
LineName = Annotated[str, StringConstraints(pattern=r"^(improve|release:.+)$")]   # improve, ou release:<version ouverte>
SWITCH_KINDS = ("switch-set", "line-set", "wake", "quota-reread", "gh-refresh", "budget-set", "pace-set", "pool-set", "services-restart")


class SwitchView(View):
    name: SwitchName
    enabled: bool              # la chose marche (pas en pause, orchestre / Discord / Répétitions non coupés)
    since: str | None = None   # depuis quand elle est coupée
    text: str | None = None    # ce que la v1 a écrit dans le drapeau (qui, d'où, quand)


class StopView(View):
    on: bool
    since: str | None = None
    text: str | None = None


class LineView(View):
    line: LineName
    label: str
    enabled: bool              # la ligne tourne
    since: str | None = None   # depuis quand elle est arrêtée (mtime du drapeau)
    text: str | None = None    # le motif : la première ligne du drapeau


class BudgetLevelView(View):
    mode: Literal["burn", "frugal", "normal"]
    until: str | None = None
    capPct: int | None = None
    active: bool               # faux : l'échéance est passée, le niveau reste affiché comme expiré


class PoolView(View):
    """Le pool de sessions en vigueur : `improve` places d'auto-amélioration sur `max` (réglées par pool-set), `running` y tournent (improve-*), `workers` chantiers tournent à côté."""
    max: int
    improve: int
    running: int
    queued: int
    workers: int
    full: bool                 # la règle de bin/guildery.bash : un improve-* ne démarre pas


class BudgetView(View):
    week: BudgetLevelView | None = None
    fiveHour: BudgetLevelView | None = None
    maxWorkers: int | None = None
    note: str | None = None
    by: str | None = None
    at: str | None = None


class SwitchesView(View):
    rev: str
    at: str
    switches: list[SwitchView]
    hardstop: StopView         # l'arrêt dur du quota hebdomadaire (bin/tick) : « Reprendre » le lève avec la pause
    lines: list[LineView]      # les lignes de production, arrêtées et relancées par line-set
    budget: BudgetView | None = None
    pool: PoolView | None = None   # le pool en vigueur et sa part d'auto-amélioration (pool-set)
    pace: Literal["pause", "play", "ff", "custom"] = "play"   # le sélecteur du header (pace-set) : où il en est, lu des mêmes fichiers
    commands: list[str] | None = None


def _stop(sw: Switches, flag: str) -> tuple[bool, str | None, str | None]:
    """(coupé, depuis, motif) du drapeau `flag` : la lecture des interrupteurs (`Switches.held`)."""
    h = sw.held(flag)
    if h is None:
        return False, None, None
    return True, iso(datetime.fromtimestamp(h.since, timezone.utc)), h.motif[:300] or None


def _level(lv: budget_order.Level | None) -> BudgetLevelView | None:
    if lv is None:
        return None
    return BudgetLevelView(mode=lv.mode, until=iso(lv.until) if lv.until else None, capPct=lv.cap_pct, active=lv.active)


def _budget(home) -> BudgetView | None:
    """operating/budget.json (`Budget.read`), chaque niveau (week, five_hour) actif jusqu'à son échéance ; un niveau échu reste affiché comme expiré."""
    b = Budget(home).read()
    if b is None:
        return None
    return BudgetView(week=_level(b.week), fiveHour=_level(b.five_hour), maxWorkers=b.max_workers, note=b.note, by=b.by, at=iso(b.at) if b.at else None)


def _release_lines() -> list[LineView]:
    """Les lignes des releases ouvertes : ReleaseFlow (le dernier cache GitHub de la v1, les drapeaux operating/RELEASE_OFF/<version>)."""
    return [LineView(line=r["line"], label=r["label"], enabled=r["enabled"], since=utc(r["since"]), text=r["text"]) for r in releases.flow().lines()]


def view() -> SwitchesView:
    home = state_home()
    sw = Switches(home)
    rows = []
    for name in SWITCHES:
        off, since, text = _stop(sw, FLAG_OF[name])
        rows.append(SwitchView(name=name, enabled=not off, since=since, text=text))
    hs = _stop(sw, "HARDSTOP")
    lines = []
    for line in LINES:
        off, since, text = _stop(sw, FLAG_OF[line])
        lines.append(LineView(line=line, label=LINE_LABELS[line], enabled=not off, since=since, text=text))
    lines += _release_lines()
    body = SwitchesView(rev="", at=now_iso(), switches=rows, hardstop=StopView(on=hs[0], since=hs[1], text=hs[2]),
                        lines=lines, budget=_budget(home), pool=PoolView(**pool_mod.counts()), pace=rcs.pace(),
                        commands=[k for k in SWITCH_KINDS if k in HANDLERS] or None)
    body.rev = hashlib.sha1(json.dumps(body.model_dump(mode="json", exclude={"rev", "at"}), sort_keys=True, default=str).encode()).hexdigest()[:12]
    return body
