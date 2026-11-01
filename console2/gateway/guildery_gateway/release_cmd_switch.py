"""F3 : les interrupteurs de la v1 (extension Guildery, contract-guildery/releases.ts) : pause, orchestre, Discord, Répétitions, les lignes de
production (l'auto-amélioration et chaque release ouverte), la relance du governor, la relecture du quota et de GitHub, la consigne de budget. Chaque kind passe par l'acte de
la v1, en processus (`act("/api/pause")`, `/api/build`, `/api/discord`, `/api/verify`, `/api/improve`, `/api/wake`, `/api/quota/refresh`, `/api/refresh`,
`/api/release/line`, `/api/budget` de bin/console) : mêmes fichiers-drapeaux de operating/, mêmes écritures, mêmes refus. Cette passerelle ne copie aucune règle d'écriture.

Ce qui lui est propre : la validation stricte de la commande, le sens unifié de `enabled` (la chose marche, la ligne tourne), le refus sans écriture
d'un geste déjà fait (pause déjà posée, orchestre déjà arrêté, auto-amélioration déjà à l'arrêt...), la garde de doublons de 30 s des gestes sans état
(wake, relectures, budget identique), et la garde de la v1 (page) « La Guildery est à l'arrêt » pour la relance du governor. L'arrêt dur du quota
(`runtime/quota.hardstop`) ne se pose pas d'ici (la v1 ne le fait pas non plus) : il se lit (switches.py), et « Reprendre » le lève avec la pause.
"""
from __future__ import annotations

import threading
import time
from typing import Callable

from . import v1
from .commands import Refused, refusal
from .release_cmd_grill import DUPLICATE_S

SWITCHES = ("pause", "build", "discord", "verify")
# nom -> (acte de la v1, clé de l'acte : `on` pour la pause, `off` pour les autres, libellé « déjà … » quand on le redemande)
ACTS = {"pause": "/api/pause", "build": "/api/build", "discord": "/api/discord", "verify": "/api/verify"}
ALREADY = {
    ("pause", True): "déjà en marche : rien n'est en pause", ("pause", False): "déjà en pause",
    ("build", True): "l'orchestre est déjà en marche", ("build", False): "l'orchestre est déjà à l'arrêt",
    ("discord", True): "Discord est déjà allumé", ("discord", False): "Discord est déjà éteint",
    ("verify", True): "les Répétitions sont déjà en marche", ("verify", False): "les Répétitions sont déjà à l'arrêt",
}
# Les lignes de production (`line-set`) : `improve` (acte /api/improve, drapeau NO_IMPROVE) ou `release:<version>` d'une version ouverte (acte /api/release/line,
# drapeau operating/RELEASE_OFF/<version>) ; l'acte prend la clé `off` ; line_flag donne le drapeau, line_label le nom, line_already le refus « déjà … ».
LINE_PREFIX = "release:"
LINES = ("improve",)
LINE_ACTS = {"improve": "/api/improve"}
LINE_LABELS = {"improve": "Auto-amélioration"}
LINE_ALREADY = {("improve", True): "l'auto-amélioration est déjà en marche", ("improve", False): "l'auto-amélioration est déjà à l'arrêt"}
MODES = {"week": ("burn", "frugal", "normal"), "five_hour": ("burn", "frugal", "normal")}
MAX_NOTE = 1000   # clean(note, 1000) de la v1

_lock = threading.Lock()
_recent: dict[tuple, float] = {}


def _flag(m, name: str):
    return {"pause": m.PAUSE, "build": m.NO_BUILD, "discord": m.DISCORD_OFF, "verify": m.NO_VERIFY}[name]


def enabled(m, name: str) -> bool:
    """La chose marche : pas de pause, orchestre / Discord / Répétitions non coupés."""
    return not _flag(m, name).exists()


def halted(m) -> str | None:
    """« en pause » ou « arrêt de quota » (la même lecture que halt() de la page de la v1), sinon None."""
    return "en pause" if m.PAUSE.exists() else "arrêt de quota" if m.HARDSTOP.exists() else None


def open_versions(m) -> dict[str, str]:
    """Les versions ouvertes (releases et lots, pas encore fusionnées dans main) du dernier cache GitHub de la v1 -> leur sorte (`release`, `auto`, `deps`)."""
    m.gh_cache_load()
    return {r["version"]: r.get("kind") or "release" for r in m.CACHE.get("gh") or [] if isinstance(r, dict) and isinstance(r.get("version"), str)}


def release_line(version: str) -> str:
    return LINE_PREFIX + version


def line_version(line: str) -> str | None:
    """La version d'une ligne `release:<version>`, None pour les autres lignes."""
    return line[len(LINE_PREFIX):] if line.startswith(LINE_PREFIX) else None


def line_flag(m, line: str):
    return m.RELEASE_OFF / v if (v := line_version(line)) is not None else {"improve": m.NO_IMPROVE}[line]


def line_label(m, line: str, kind: str = "release") -> str:
    v = line_version(line)
    return LINE_LABELS[line] if v is None else f"{'Lot' if kind in m.LOT_KINDS else 'Release'} {v}"


def line_already(line: str, on: bool) -> str:
    v = line_version(line)
    if v is None:
        return LINE_ALREADY[(line, on)]
    return f"la release {v} tourne déjà" if on else f"la release {v} est déjà en pause"


def line_running(m, line: str) -> bool:
    """La ligne tourne : son drapeau d'arrêt n'est pas posé."""
    return not line_flag(m, line).exists()


def _only(raw: dict, fields: tuple[str, ...]) -> None:
    extra = sorted(set(raw) - {"kind", *fields})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))


def _duplicate(sig: tuple, window: int = DUPLICATE_S) -> None:
    """Sous le verrou : 409 si la même commande vient de passer ; sinon rien (l'appelant marque `_recent[sig]` une fois l'acte fait)."""
    now = time.monotonic()
    for k in [k for k, t in _recent.items() if now - t >= DUPLICATE_S]:
        del _recent[k]
    if sig in _recent:
        raise Refused(409, refusal("conflict", "cette commande vient d'être envoyée : elle est prise en compte"))


def _act(m, path: str, body: dict) -> dict:
    try:
        return m.act(path, body)
    except ValueError as e:
        raise Refused(400, refusal("invalid", str(e)))
    except OSError as e:
        raise Refused(503, refusal("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}"))


def switch_set(raw: dict) -> dict:
    _only(raw, ("name", "enabled"))
    name, on = raw.get("name"), raw.get("enabled")
    if name not in SWITCHES:
        raise Refused(400, refusal("invalid", "name : pause, build, discord ou verify", "name"))
    if not isinstance(on, bool):
        raise Refused(400, refusal("invalid", "enabled : true ou false", "enabled"))
    m = v1.load()
    with _lock:
        # Un geste déjà fait n'écrit rien (la v1 réécrirait le drapeau et son horodatage). « Reprendre » a un effet tant que l'arrêt de quota dure.
        if enabled(m, name) == on and not (name == "pause" and on and m.HARDSTOP.exists()):
            raise Refused(409, refusal("conflict", ALREADY[(name, on)]))
        _act(m, ACTS[name], {"on": not on} if name == "pause" else {"off": not on})
    return {"task": name}


def line_set(raw: dict) -> dict:
    """Arrêter ou relancer une ligne de production : le même geste que les interrupteurs (refus « déjà … » sans écriture, puis l'acte de la v1)."""
    _only(raw, ("line", "enabled"))
    line, on = raw.get("line"), raw.get("enabled")
    m = v1.load()
    v = line_version(line) if isinstance(line, str) else None
    if line != "improve" and (v is None or v not in open_versions(m)):
        raise Refused(400, refusal("invalid", "line : improve ou release:<version ouverte>", "line"))
    if not isinstance(on, bool):
        raise Refused(400, refusal("invalid", "enabled : true ou false", "enabled"))
    with _lock:
        if line_running(m, line) == on:
            raise Refused(409, refusal("conflict", line_already(line, on)))
        _act(m, LINE_ACTS[line] if v is None else "/api/release/line", {"off": not on} if v is None else {"version": v, "off": not on})
    return {"task": line}


def wake(raw: dict) -> dict:
    _only(raw, ())
    m = v1.load()
    with _lock:
        if (why := halted(m)):   # la garde de la page : un wake à l'arrêt n'aurait aucun effet
            raise Refused(409, refusal("conflict", f"La Guildery est à l'arrêt ({why}) : reprends d'abord"))
        _duplicate(("wake",))
        _act(m, "/api/wake", {})
        _recent[("wake",)] = time.monotonic()
    return {"task": "wake"}


def _refresh(path: str, task: str, label: str) -> Callable[[dict], dict]:
    def handle(raw: dict) -> dict:
        _only(raw, ())
        m = v1.load()
        with _lock:
            _duplicate((task,))
            try:
                m.act(path, {})
            except ValueError as e:
                raise Refused(409, refusal("conflict", str(e)))
            except Exception as e:   # la lecture du quota appelle le réseau : sa panne est une indisponibilité, pas un 500
                raise Refused(503, refusal("unavailable", f"{label} impossible : {getattr(e, 'strerror', None) or e}"))
            _recent[(task,)] = time.monotonic()
        return {"task": task}
    return handle


def _level(raw, key: str) -> dict:
    if raw is None:
        return {"mode": "normal"}
    if not isinstance(raw, dict):
        raise Refused(400, refusal("invalid", f"{key} : un objet {{mode, until, capPct}}", key))
    extra = sorted(set(raw) - {"mode", "until", "capPct"})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {key}.{extra[0]}", key))
    mode = raw.get("mode", "normal")
    if mode not in MODES[key]:
        raise Refused(400, refusal("invalid", f"{key}.mode : burn, frugal ou normal", key))
    if mode == "normal":
        if len(raw) > 1:
            raise Refused(400, refusal("invalid", f"{key} : normal n'a ni échéance ni plafond", key))
        return {"mode": "normal"}
    until = raw.get("until")
    if not isinstance(until, str) or not until.strip() or len(until) > 40:
        raise Refused(400, refusal("invalid", f"{key}.until : une échéance (date ISO) est requise", key))
    out = {"mode": mode, "until": until.strip()}
    cap = raw.get("capPct")
    if cap is not None:
        if mode != "frugal":
            raise Refused(400, refusal("invalid", f"{key}.capPct : seulement pour « économe »", key))
        if isinstance(cap, bool) or not isinstance(cap, int) or not 1 <= cap <= 99:
            raise Refused(400, refusal("invalid", f"{key}.capPct : un entier de 1 à 99", key))
        out["cap_pct"] = cap
    return out


def budget_set(raw: dict) -> dict:
    """La consigne de budget de l'instance (deux niveaux indépendants, chacun avec son échéance). Un niveau absent est « normal » : comme la page de la v1
    (qui envoie les deux), la commande dit tout l'état voulu ; tout à « normal » efface operating/budget.json."""
    _only(raw, ("week", "fiveHour", "maxWorkers", "note"))
    body = {"week": _level(raw.get("week"), "week"), "five_hour": _level(raw.get("fiveHour"), "five_hour")}
    note = raw.get("note", "")
    if not isinstance(note, str) or len(note.strip()) > MAX_NOTE:
        raise Refused(400, refusal("invalid", f"note : {MAX_NOTE} caractères au plus", "note"))
    body["note"] = note.strip()
    workers = raw.get("maxWorkers")
    if workers is not None:
        if isinstance(workers, bool) or not isinstance(workers, int) or not 1 <= workers <= 24:
            raise Refused(400, refusal("invalid", "maxWorkers : un entier de 1 à 24", "maxWorkers"))
        body["max_workers"] = str(workers)
    m = v1.load()
    sig = ("budget-set", repr(sorted(body.items())))
    with _lock:
        _duplicate(sig)
        _act(m, "/api/budget", body)   # l'échéance dans le futur (8 jours au plus), le mode : les refus de la v1, tels quels
        _recent[sig] = time.monotonic()
    return {"task": "budget"}


HANDLERS: dict[str, Callable[[dict], dict]] = {
    "switch-set": switch_set, "line-set": line_set, "wake": wake, "budget-set": budget_set,
    "quota-reread": _refresh("/api/quota/refresh", "quota-reread", "la lecture du quota"),
    "gh-refresh": _refresh("/api/refresh", "gh-refresh", "la relecture de GitHub"),
}
