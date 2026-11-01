"""F3 : l'état des interrupteurs de la v1 (GET /api/switches, extension Guildery, contract-guildery/releases.ts `SwitchesView`), lu dans les mêmes
fichiers-drapeaux que la page de la v1 (`state()` de bin/console : paused, hardstop, discord_off, build_off, improve_off, verify_off, budget), et
les lignes de production (`lines` : l'auto-amélioration, operating/NO_IMPROVE, puis chaque release ouverte, operating/RELEASE_OFF/<version>). Lecture seule, sans appel réseau ; ce qu'un drapeau dit (`text`)
est la première ligne que la v1 y a écrite. Les commandes qui les basculent sont dans release_cmd_switch.py ; `commands` n'annonce que celles qui
sont enregistrées."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import StringConstraints

from . import v1
from .clock import now_iso, utc
from .models import View
from .release_cmd_switch import LINES, SWITCHES, enabled, line_flag, line_label, open_versions, release_line
from .release_commands import HANDLERS

SwitchName = Literal["pause", "build", "discord", "verify"]
LineName = Annotated[str, StringConstraints(pattern=r"^(improve|release:.+)$")]   # improve, ou release:<version ouverte>
SWITCH_KINDS = ("switch-set", "line-set", "wake", "quota-reread", "gh-refresh", "budget-set")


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
    commands: list[str] | None = None


def _stop(path) -> tuple[bool, str | None, str | None]:
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return False, None, None
    since = utc(datetime.fromtimestamp(mtime, timezone.utc).isoformat())
    try:
        text = (v1.load().read(path).strip().splitlines() or [""])[0][:300]
    except OSError:
        text = ""
    return True, since, text or None


def _level(lv) -> BudgetLevelView | None:
    if not isinstance(lv, dict) or lv.get("mode") not in ("burn", "frugal", "normal"):
        return None
    cap = lv.get("cap_pct")
    return BudgetLevelView(mode=lv["mode"], until=utc(lv.get("until")), capPct=cap if isinstance(cap, int) else None, active=bool(lv.get("active")))


def _budget(m) -> BudgetView | None:
    b = m.budget()
    if b is None:
        return None
    mw = b.get("max_workers")
    return BudgetView(week=_level(b.get("week")), fiveHour=_level(b.get("five_hour")), maxWorkers=mw if isinstance(mw, int) else None,
                      note=b.get("note") or None, by=b.get("by") or None, at=utc(b.get("at")))


def view() -> SwitchesView:
    m = v1.load()
    rows = []
    for name in SWITCHES:
        flag = {"pause": m.PAUSE, "build": m.NO_BUILD, "discord": m.DISCORD_OFF, "verify": m.NO_VERIFY}[name]
        off, since, text = _stop(flag)
        rows.append(SwitchView(name=name, enabled=enabled(m, name), since=since, text=text))
    hs = _stop(m.HARDSTOP)
    lines = []
    for line in LINES:
        off, since, text = _stop(line_flag(m, line))
        lines.append(LineView(line=line, label=line_label(m, line), enabled=not off, since=since, text=text))
    for version, kind in open_versions(m).items():
        line = release_line(version)
        off, since, text = _stop(line_flag(m, line))
        lines.append(LineView(line=line, label=line_label(m, line, kind), enabled=not off, since=since, text=text))
    body = SwitchesView(rev="", at=now_iso(), switches=rows, hardstop=StopView(on=hs[0], since=hs[1], text=hs[2]),
                        lines=lines, budget=_budget(m),
                        commands=[k for k in SWITCH_KINDS if k in HANDLERS] or None)
    body.rev = hashlib.sha1(json.dumps(body.model_dump(mode="json", exclude={"rev", "at"}), sort_keys=True, default=str).encode()).hexdigest()[:12]
    return body
