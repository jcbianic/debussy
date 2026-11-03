"""F3 : les interrupteurs de la v1 (extension Guildery, contract-guildery/releases.ts) : pause, orchestre, Discord, Répétitions, les lignes de
production (l'auto-amélioration et chaque release ouverte), la relance du governor, la relecture du quota et de GitHub, la consigne de budget. Les
interrupteurs, la ligne `improve`, `wake` et le budget écrivent les mêmes fichiers-drapeaux de operating/ que la page de la v1 (les chemins sont
`guildery.domain.limits.FLAG_FILES`, l'écriture est atomique : `StateStore`), avec les mêmes textes et les mêmes refus ; la relance du tick passe par
le port `Host` (systemd ou launchd). La relecture de GitHub reste l'acte `/api/refresh` de la v1 (le cache des releases).

Ce qui lui est propre : la validation stricte de la commande, le sens unifié de `enabled` (la chose marche, la ligne tourne), le refus sans écriture
d'un geste déjà fait (pause déjà posée, orchestre déjà arrêté, auto-amélioration déjà à l'arrêt...), la garde de doublons de 30 s des gestes sans état
(wake, relectures, budget identique), et la garde de la v1 (page) « La Guildery est à l'arrêt » pour la relance du governor. L'arrêt dur du quota
(`runtime/quota.hardstop`) ne se pose pas d'ici (la v1 ne le fait pas non plus) : il se lit (switches.py), et « Reprendre » le lève avec la pause.
"""
from __future__ import annotations

import re
import subprocess
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from guildery.domain.limits import FLAG_FILES
from guildery.repository import host as host_port
from guildery.repository.state_store import PARIS, StateStore

from . import conf, mail, v1
from .commands import Refused, refusal
DUPLICATE_S = 30   # la même commande dans ce délai : double clic, refusée (conflict)

SWITCHES = ("pause", "build", "discord", "verify")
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
LINE_LABELS = {"improve": "Auto-amélioration"}
LINE_ALREADY = {("improve", True): "l'auto-amélioration est déjà en marche", ("improve", False): "l'auto-amélioration est déjà à l'arrêt"}
MODES = {"week": ("burn", "frugal", "normal"), "five_hour": ("burn", "frugal", "normal")}
MAX_NOTE = 1000   # clean(note, 1000) de la v1

_lock = threading.Lock()
_recent: dict[tuple, float] = {}


# nom -> le drapeau (chemin relatif à l'état) : `limits.FLAG_FILES`, sauf NO_VERIFY, que la limite ne connaît pas (le worker de bin/verify le lit seul)
FLAGS = {"pause": FLAG_FILES["PAUSE"], "build": FLAG_FILES["NO_BUILD"], "discord": FLAG_FILES["DISCORD_OFF"], "verify": "operating/NO_VERIFY",
         "improve": FLAG_FILES["NO_IMPROVE"]}
# Ce que la v1 y écrit quand on coupe (la première ligne du drapeau : qui, d'où, quand).
OFF_TEXT = {"pause": "paused by Director via console", "build": "concerts off by Director via console",
            "discord": "discord off by Director via console", "verify": "répétitions off by Director via console",
            "improve": "auto-amélioration en pause par le Director via la console"}
HOST: host_port.Host | None = None   # le Host de la machine, construit au premier besoin


def _home() -> Path:
    return v1.state_home()


def _flag(name: str) -> Path:
    return _home() / FLAGS[name]


def host() -> host_port.Host:
    global HOST
    if HOST is None:
        HOST = host_port.for_platform(_home())
    return HOST


def _wake() -> None:
    """Le tick maintenant, par son service (systemd ou launchd), sans attendre ; jamais une erreur pour l'écriture qui le demande."""
    host().start("guildery-tick.service")


def _write_flag(name: str, off: bool) -> None:
    if off:
        StateStore(_home()).write(FLAGS[name], f"{OFF_TEXT[name]} {datetime.now(PARIS).isoformat(timespec='seconds')}\n")
    else:
        _flag(name).unlink(missing_ok=True)


def enabled(name: str) -> bool:
    """La chose marche : pas de pause, orchestre / Discord / Répétitions non coupés."""
    return not _flag(name).exists()


def halted() -> str | None:
    """« en pause » ou « arrêt de quota » (la même lecture que halt() de la page de la v1), sinon None."""
    h = _home()
    return "en pause" if (h / FLAGS["pause"]).exists() else "arrêt de quota" if (h / FLAG_FILES["HARDSTOP"]).exists() else None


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


def _write(do: Callable[[], None]) -> None:
    """Une écriture de l'état : un refus de valeur est un 400, un disque qui refuse un 503."""
    try:
        do()
    except ValueError as e:
        raise Refused(400, refusal("invalid", str(e)))
    except OSError as e:
        raise Refused(503, refusal("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}"))


def _kick_verify() -> None:
    """`bin/verify kick`, détaché, quand les Répétitions reviennent : le worker dans un service à lui, avec l'environnement de la Guildery ; un worker déjà
    vivant : rien ne démarre. Un échec de lancement n'est pas une erreur de l'écriture (le prochain tick le relance)."""
    try:
        log = _home() / "runtime/logs/verify.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "a") as out:
            subprocess.Popen([str(_home() / "bin/verify"), "kick"], stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True)
    except OSError:
        pass


def _usage_refresh() -> None:
    """« Actualiser » du quota : `bin/usage refresh`, au-delà du cache (un autre compte, une fenêtre qui vient de se réinitialiser)."""
    out = subprocess.run([str(_home() / "bin/usage"), "refresh"], capture_output=True, text=True, timeout=60)
    if out.returncode:
        raise ValueError(re.sub(r"\s+", " ", out.stderr or out.stdout).strip()[:300] or "bin/usage refresh a échoué")


def switch_set(raw: dict) -> dict:
    _only(raw, ("name", "enabled"))
    name, on = raw.get("name"), raw.get("enabled")
    if name not in SWITCHES:
        raise Refused(400, refusal("invalid", "name : pause, build, discord ou verify", "name"))
    if not isinstance(on, bool):
        raise Refused(400, refusal("invalid", "enabled : true ou false", "enabled"))
    with _lock:
        # Un geste déjà fait n'écrit rien (la v1 réécrirait le drapeau et son horodatage). « Reprendre » a un effet tant que l'arrêt de quota dure.
        if enabled(name) == on and not (name == "pause" and on and (_home() / FLAG_FILES["HARDSTOP"]).exists()):
            raise Refused(409, refusal("conflict", ALREADY[(name, on)]))
        _write(lambda: _set_switch(name, on))
    return {"task": name}


def _set_switch(name: str, on: bool) -> None:
    _write_flag(name, not on)
    if name == "pause" and on:   # « Reprendre » lève aussi l'arrêt dur du quota (bin/tick l'a posé)
        (_home() / FLAG_FILES["HARDSTOP"]).unlink(missing_ok=True)
        _wake()
    elif name == "verify" and on:
        _kick_verify()


def line_set(raw: dict) -> dict:
    """Arrêter ou relancer l'auto-amélioration : le même geste que les interrupteurs (refus « déjà … » sans écriture, puis l'acte de la v1).
    Les lignes `release:<version>` sont celles d'une release : ReleaseFlow (release_commands.line_set les lui envoie)."""
    _only(raw, ("line", "enabled"))
    line, on = raw.get("line"), raw.get("enabled")
    if line != "improve":
        raise Refused(400, refusal("invalid", "line : improve ou release:<version ouverte>", "line"))
    if not isinstance(on, bool):
        raise Refused(400, refusal("invalid", "enabled : true ou false", "enabled"))
    with _lock:
        if enabled(line) == on:
            raise Refused(409, refusal("conflict", line_already(line, on)))
        _write(lambda: _write_flag(line, not on))
    return {"task": line}


def wake(raw: dict) -> dict:
    """Une relance du drive à la demande : le même courrier que le tick écrit toutes les DRIVE_EVERY_MIN, puis le tick lui-même."""
    _only(raw, ())
    with _lock:
        if (why := halted()):   # la garde de la page : un wake à l'arrêt n'aurait aucun effet
            raise Refused(409, refusal("conflict", f"La Guildery est à l'arrêt ({why}) : reprends d'abord"))
        _duplicate(("wake",))
        _write(lambda: StateStore(_home()).post(
            "governor", "drive", "The Director asked for a wake from the console: put work in flight now "
            "(governor.md § Drive), within the worker cap, and tell him in one message what you started "
            "or why nothing could start.", "drive"))
        _wake()
        _recent[("wake",)] = time.monotonic()
    return {"task": "wake"}


def _refresh(task: str, label: str, run: Callable[[], None]) -> Callable[[dict], dict]:
    def handle(raw: dict) -> dict:
        _only(raw, ())
        with _lock:
            _duplicate((task,))
            try:
                run()
            except ValueError as e:
                raise Refused(409, refusal("conflict", str(e)))
            except Exception as e:   # la lecture du quota appelle le réseau : sa panne est une indisponibilité, pas un 500
                raise Refused(503, refusal("unavailable", f"{label} impossible : {getattr(e, 'strerror', None) or e}"))
            _recent[(task,)] = time.monotonic()
        return {"task": task}
    return handle


def _gh_refresh() -> None:
    """La relecture de GitHub : l'acte de la v1 (le cache des releases, en fil détaché)."""
    v1.load().act("/api/refresh", {})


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
    sig = ("budget-set", repr(sorted(body.items())))
    with _lock:
        _duplicate(sig)
        _write(lambda: _apply_budget(body))   # l'échéance dans le futur (8 jours au plus), le mode : les refus de la v1, tels quels
        _recent[sig] = time.monotonic()
    return {"task": "budget"}


BUDGET_LABELS = {"week": {"burn": "on consomme la semaine (plus de rythme hebdo, arrêt à 99 %)",
                          "frugal": "économe : pas de drive, seulement répondre", "normal": "rythme normal"},
                 "five_hour": {"burn": "on consomme la fenêtre", "frugal": "on garde la fenêtre", "normal": "règles normales"}}
BUDGET_NAMES = {"week": "Semaine", "five_hour": "Fenêtre de 5 h"}
BUDGET_MAX_DAYS = 8


def _ts(s) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=PARIS)
    except ValueError:
        return None


def _apply_budget(d: dict) -> None:
    """La consigne de budget, comme l'acte /api/budget de la v1 : operating/budget.json (lu par guildery.conf, les mêmes chiffres pour chaque script),
    écrit tel quel ; le governor reçoit aussi la consigne en message, pour piloter en conséquence et confirmer ; tout à « normal » efface le fichier."""
    store, now = StateStore(_home()), datetime.now(PARIS)
    note = d.get("note", "")
    doc, lines = {}, []
    for k in ("week", "five_hour"):
        lv = d.get(k) if isinstance(d.get(k), dict) else {}
        mode = lv.get("mode") or "normal"
        if mode not in BUDGET_LABELS[k]:
            raise ValueError("mode inconnu")
        name = BUDGET_NAMES[k]
        if mode == "normal":
            lines.append(f"- {name} : {BUDGET_LABELS[k][mode]}.")
            continue
        until = _ts(str(lv.get("until") or "").strip()[:40])
        if not until or until <= now or until > now + timedelta(days=BUDGET_MAX_DAYS):
            raise ValueError(f"échéance invalide pour « {name} » (dans le futur, {BUDGET_MAX_DAYS} jours au plus)")
        doc[k] = {"mode": mode, "until": until.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        if mode == "frugal" and str(lv.get("cap_pct") or "").isdigit():
            doc[k]["cap_pct"] = max(1, min(int(lv["cap_pct"]), 99))
        cap = f", plafond {doc[k]['cap_pct']} %" if "cap_pct" in doc[k] else ""
        lines.append(f"- {name} jusqu'à {until.astimezone(PARIS).strftime('%a %d %H:%M')} (Paris) : {BUDGET_LABELS[k][mode]}{cap}.")
    burn = any(v["mode"] == "burn" for v in doc.values())
    if burn and str(d.get("max_workers") or "").isdigit():
        doc["max_workers"] = max(1, min(int(d["max_workers"]), 24))
    if doc:
        store.write("operating/budget.json", doc | {"note": note, "by": "director via console", "at": now.isoformat(timespec="seconds")})
        body = "**Consigne budget** (guildery.conf) :\n" + "\n".join(lines)
    else:
        (_home() / "operating/budget.json").unlink(missing_ok=True)
        body = "**Budget : retour au rythme normal** (guildery.conf), semaine et fenêtre de 5 h."
    week = doc.get("week", {}).get("mode", "normal")
    if burn and week != "frugal":
        cfg = conf.settings()
        pool = doc.get("max_workers", int(cfg.get("POOL_SET") or 0))
        body += (f"\n\nDrive à chaque battement, pool global de {pool} sessions (chantiers et auto-amélioration,"
                 f" dont {min(int(cfg.get('IMPROVE_SET') or 0), pool - 1)} réservées à l'auto-amélioration)"
                 + ("" if week == "burn" else ", tant que la semaine reste dans le rythme") + "."
                 " Mets du travail en route dès maintenant (governor.md § Drive) et dis-moi ce que tu lances.")
    elif week == "frugal":
        body += "\n\nPas de nouveau chantier de toi-même ; réponds seulement à mes messages."
    if note:
        body += f"\n\nNote : {note}"
    mail.service().post(body, meta={"budget": " ".join(f"{k}={doc.get(k, {}).get('mode', 'normal')}" for k in ("week", "five_hour"))})
    _wake()


HANDLERS: dict[str, Callable[[dict], dict]] = {
    "switch-set": switch_set, "line-set": line_set, "wake": wake, "budget-set": budget_set,
    "quota-reread": _refresh("quota-reread", "la lecture du quota", lambda: _usage_refresh()),
    "gh-refresh": _refresh("gh-refresh", "la relecture de GitHub", lambda: _gh_refresh()),
}
