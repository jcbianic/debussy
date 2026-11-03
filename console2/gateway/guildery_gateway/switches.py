"""F3 : l'état des interrupteurs de la v1 (GET /api/switches, extension Guildery, contract-guildery/releases.ts `SwitchesView`), lu dans les mêmes
fichiers-drapeaux que la page de la v1 (`guildery.domain.limits.FLAG_FILES` : pause, arrêt dur, orchestre, Discord, auto-amélioration, plus NO_VERIFY ;
operating/budget.json), et les lignes de production (`lines` : l'auto-amélioration, operating/NO_IMPROVE, puis chaque release ouverte, operating/RELEASE_OFF/<version>). Lecture seule, sans appel réseau ; ce qu'un drapeau dit (`text`)
est la première ligne que la v1 y a écrite. Les commandes qui les basculent sont dans release_cmd_switch.py (et ReleaseFlow pour la ligne d'une release) ; `commands` n'annonce que celles qui
sont enregistrées."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal

from pydantic import StringConstraints

from guildery.repository.state_store import PARIS, StateStore
from guildery.service.switches import Switches

from . import release_cmd_switch as rcs
from . import releases
from .paths import state_home
from .clock import now_iso
from .models import View
from .release_cmd_switch import FLAG_FILES, LINE_LABELS, LINES, SWITCHES, enabled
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


def _utc(s) -> str | None:
    """Un instant (ISO avec ou sans fuseau ; sans, heure de Paris) en ISO UTC « Z »."""
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00")) if s else None
    except ValueError:
        return None
    if d is None:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=PARIS)).astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _stop(home: Path, rel: str) -> tuple[bool, str | None, str | None]:
    """(coupé, depuis, motif) du drapeau `rel` : la lecture des interrupteurs (`Switches`) quand `limits.FLAG_FILES` le connaît,
    le fichier lu à la main pour NO_VERIFY, que la limite ne connaît pas."""
    flag = next((n for n, r in FLAG_FILES.items() if r == rel), None)
    if flag is not None:
        h = Switches(home).held(flag)
        mtime, text = (h.since, h.motif[:300]) if h is not None else (None, "")
    else:
        try:
            mtime = (home / rel).stat().st_mtime
        except OSError:
            mtime = None
        try:
            text = ((home / rel).read_text(errors="replace").strip().splitlines() or [""])[0][:300] if mtime is not None else ""
        except OSError:
            text = ""
    if mtime is None:
        return False, None, None
    return True, _utc(datetime.fromtimestamp(mtime, timezone.utc).isoformat()), text or None


def _level(lv) -> BudgetLevelView | None:
    if not isinstance(lv, dict) or lv.get("mode") not in ("burn", "frugal", "normal"):
        return None
    cap = lv.get("cap_pct")
    return BudgetLevelView(mode=lv["mode"], until=_utc(lv.get("until")), capPct=cap if isinstance(cap, int) else None, active=bool(lv.get("active")))


def _budget(home: Path) -> BudgetView | None:
    """operating/budget.json, chaque niveau (week, five_hour) actif jusqu'à son échéance ; un niveau échu reste affiché comme expiré."""
    b = StateStore(home).read("operating/budget.json")
    if not isinstance(b, dict):
        return None
    now = datetime.now(PARIS)

    def level(k):
        lv = b.get(k)
        if not isinstance(lv, dict):
            return None
        try:
            until = datetime.fromisoformat(str(lv.get("until", "")).replace("Z", "+00:00"))
        except ValueError:
            until = None
        if until is not None and until.tzinfo is None:
            until = until.replace(tzinfo=PARIS)
        return _level(lv | {"active": bool(until and until > now)})
    mw = b.get("max_workers")
    return BudgetView(week=level("week"), fiveHour=level("five_hour"), maxWorkers=mw if isinstance(mw, int) else None,
                      note=b.get("note") or None, by=b.get("by") or None, at=_utc(b.get("at")))


def _release_lines() -> list[LineView]:
    """Les lignes des releases ouvertes : ReleaseFlow (le dernier cache GitHub de la v1, les drapeaux operating/RELEASE_OFF/<version>)."""
    return [LineView(line=r["line"], label=r["label"], enabled=r["enabled"], since=_utc(r["since"]), text=r["text"]) for r in releases.flow().lines()]


def view() -> SwitchesView:
    home = state_home()
    rows = []
    for name in SWITCHES:
        off, since, text = _stop(home, rcs.FLAGS[name])
        rows.append(SwitchView(name=name, enabled=enabled(name), since=since, text=text))
    hs = _stop(home, FLAG_FILES["HARDSTOP"])
    lines = []
    for line in LINES:
        off, since, text = _stop(home, rcs.FLAGS[line])
        lines.append(LineView(line=line, label=LINE_LABELS[line], enabled=not off, since=since, text=text))
    lines += _release_lines()
    body = SwitchesView(rev="", at=now_iso(), switches=rows, hardstop=StopView(on=hs[0], since=hs[1], text=hs[2]),
                        lines=lines, budget=_budget(home),
                        commands=[k for k in SWITCH_KINDS if k in HANDLERS] or None)
    body.rev = hashlib.sha1(json.dumps(body.model_dump(mode="json", exclude={"rev", "at"}), sort_keys=True, default=str).encode()).hexdigest()[:12]
    return body
