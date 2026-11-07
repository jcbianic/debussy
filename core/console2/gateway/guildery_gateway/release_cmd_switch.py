"""F3 : les interrupteurs de la v1 (extension Guildery, contract-guildery/releases.ts) : pause, orchestre, Discord, Répétitions, les lignes de
production (l'auto-amélioration et chaque release ouverte), la relance du governor, la relecture du quota et de GitHub, la consigne de budget.

La passerelle ne garde ici que la traduction du contrat : la validation stricte de la commande (champs connus, types), les refus HTTP (400 un refus de
valeur, 409 un geste déjà fait ou un doublon, 503 un disque ou un réseau qui refuse), et la garde de doublons de 30 s des gestes sans état (wake,
relectures, budget identique : le double clic). Ce que les gestes font est `guildery.service.switches.Switches` (les drapeaux de operating/ : écriture
atomique, la pause qui lève l'arrêt dur du quota, le worker des Répétitions, le tick par le port `Host`), `guildery.service.budget.Budget` (operating/budget.json
et la consigne au governor) et les règles `guildery.domain.switches` et `guildery.domain.budget_order`. La relecture de GitHub reste l'acte `/api/refresh`
de la v1 (le cache des releases) ; celle du quota, `bin/usage refresh`. L'arrêt dur du quota (`runtime/quota.hardstop`) ne se pose pas d'ici (la v1 ne le fait
pas non plus) : il se lit (switches.py), et « Reprendre » le lève avec la pause.
"""
from __future__ import annotations

import re
import subprocess
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Callable

from guildery.domain import budget_order, moment
from guildery.domain.switches import FLAG_OF, LINES, SWITCHES
from guildery.repository.state_store import StateStore
from guildery.service.budget import Budget
from guildery.service.switches import Already, Halted, Switches

from . import conf, mail, pool, releases
from .paths import state_home
from .commands import Refused, refusal
DUPLICATE_S = 30   # la même commande dans ce délai : double clic, refusée (conflict)

_lock = threading.Lock()
_recent: dict[tuple, float] = {}

HOST = None   # un Host de test (FakeHost) ; None : celui de la machine (systemd ou launchd), que `Switches` construit au premier besoin


def _home():
    return state_home()


def switches() -> Switches:
    """Les interrupteurs de l'état lu : relus à chaque appel (le service ne garde rien)."""
    return Switches(_home(), host=HOST)


def _wake() -> None:
    """Le tick maintenant, par son service (systemd ou launchd), sans attendre ; jamais une erreur pour l'écriture qui le demande."""
    switches().wake(drive=False)


def wake_tick() -> None:
    """Le tick maintenant, pour les autres modules de la passerelle (releases, flow, loops) : le même Host que les interrupteurs."""
    _wake()


def enabled(name: str) -> bool:
    """La chose marche : pas de pause, orchestre / Discord / Répétitions / auto-amélioration non coupés."""
    return not switches().on(FLAG_OF[name])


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
    """Une écriture de l'état : un refus de valeur est un 400, un geste déjà fait ou un arrêt un 409, un disque qui refuse un 503."""
    try:
        do()
    except budget_order.Invalid as e:
        raise Refused(400, refusal("invalid", e.message, e.field))
    except ValueError as e:   # le message d'un refus de valeur d'un service (TalkError : le destinataire n'existe pas)
        raise Refused(400, refusal("invalid", str(e)))
    except (Already, Halted) as e:
        raise Refused(409, refusal("conflict", str(e)))
    except OSError as e:
        raise Refused(503, refusal("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}"))


def _usage_refresh() -> None:
    """« Actualiser » du quota : `bin/usage refresh`, au-delà du cache (un autre compte, une fenêtre qui vient de se réinitialiser)."""
    out = subprocess.run([str(_home() / "bin/usage"), "refresh"], capture_output=True, text=True, timeout=60)
    if out.returncode:
        raise ValueError(re.sub(r"\s+", " ", out.stderr or out.stdout).strip()[:300] or "bin/usage refresh a échoué")


def switch_set(raw: dict) -> dict:
    _only(raw, ("name", "enabled"))
    name, on = raw.get("name"), raw.get("enabled")
    if name not in SWITCHES and name != "vpn":   # le VPN : le drapeau REMOTE_HOLD, sans rejoindre la page des interrupteurs
        raise Refused(400, refusal("invalid", "name : pause, build, discord, verify ou vpn", "name"))
    if not isinstance(on, bool):
        raise Refused(400, refusal("invalid", "enabled : true ou false", "enabled"))
    with _lock:
        _write(lambda: switches().turn(name, on))   # un geste déjà fait n'écrit rien : 409
    return {"task": name}


def line_set(raw: dict) -> dict:
    """Arrêter ou relancer l'auto-amélioration : le même geste que les interrupteurs (refus « déjà … » sans écriture, puis l'acte de la v1).
    Les lignes `release:<version>` sont celles d'une release : ReleaseFlow (release_commands.line_set les lui envoie)."""
    _only(raw, ("line", "enabled"))
    line, on = raw.get("line"), raw.get("enabled")
    if line not in LINES:
        raise Refused(400, refusal("invalid", "line : improve ou release:<version ouverte>", "line"))
    if not isinstance(on, bool):
        raise Refused(400, refusal("invalid", "enabled : true ou false", "enabled"))
    with _lock:
        _write(lambda: switches().turn(line, on))
    return {"task": line}


def wake(raw: dict) -> dict:
    """Une relance du drive à la demande : le même courrier que le tick écrit toutes les DRIVE_EVERY_MIN, puis le tick lui-même."""
    _only(raw, ())
    with _lock:
        _duplicate(("wake",))
        _write(lambda: switches().wake())   # la garde de la page : un wake à l'arrêt n'aurait aucun effet, 409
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
    """La relecture de GitHub : ReleaseFlow.refresh (le cache des releases), en fil détaché ; une lecture déjà en cours la laisse muette, comme dans la v1."""
    threading.Thread(target=lambda: releases.refresh(wait=False), daemon=True).start()


def budget_set(raw: dict) -> dict:
    """La consigne de budget de l'instance (deux niveaux indépendants, chacun avec son échéance). Un niveau absent est « normal » : comme la page de la v1
    (qui envoie les deux), la commande dit tout l'état voulu ; tout à « normal » efface operating/budget.json. Les règles (modes, échéances, plafonds) sont
    `domain.budget_order`, l'écriture et le message au governor `service.budget.Budget`."""
    _only(raw, ("week", "fiveHour", "maxWorkers", "note"))
    sw = switches()
    with _lock:
        try:
            order = budget_order.parse(raw.get("week"), raw.get("fiveHour"), raw.get("maxWorkers"), raw.get("note", ""), datetime.now(timezone.utc))
        except budget_order.Invalid as e:
            raise Refused(400, refusal("invalid", e.message, e.field))
        sig = ("budget-set", order)
        _duplicate(sig)
        _write(lambda: Budget(_home(), settings=conf.settings(), post=mail.service().post, switches=sw).set(order))
        _recent[sig] = time.monotonic()
    return {"task": "budget"}


def pool_set(raw: dict) -> dict:
    """Les places d'auto-amélioration (IMPROVE_MAX) : operating/workers.json, comme le geste de la v1 (POST /api/workers) réduit à cette clé. Les règles et
    l'écriture sont `pool.set_improve` ; le tick relit la conf à chaque tour, il n'y a rien à lui dire."""
    _only(raw, ("improve",))
    improve = raw.get("improve")
    def do() -> None:
        try:
            pool.set_improve(improve)
        except ValueError as e:   # un refus de valeur : le champ qui le porte
            raise Refused(400, refusal("invalid", str(e), "improve"))
    with _lock:
        _write(do)
    return {"task": "pool"}


# ── le sélecteur du header (proposition 2026-11-02-d1) : Pause, Lecture, Avance rapide, un geste sur PAUSE et operating/budget.json ──
PACES = ("pause", "play", "ff")
PACE_ALREADY = {"pause": "déjà en pause", "play": "déjà en lecture : en marche, au rythme normal",
                "ff": "déjà en avance rapide : semaine et fenêtre de 5 h en « Tout consommer »"}


def _levels() -> dict[str, budget_order.Level]:
    """{niveau: sa consigne en vigueur} de operating/budget.json ; un niveau absent ou échu est « normal »."""
    standing = Budget(_home()).read()
    return {k: lv if standing and (lv := getattr(standing, k)) and lv.active else budget_order.Level() for k in budget_order.LEVELS}


def pace() -> str:
    """Où en est le sélecteur : pause tant que PAUSE (ou l'arrêt dur du quota) est là, ff quand les deux niveaux brûlent, play quand aucune consigne n'est en
    vigueur, custom sinon (un niveau économe, un seul niveau qui brûle : Réglages › Interrupteurs dit lequel)."""
    sw = switches()
    if sw.on("PAUSE") or sw.on("HARDSTOP"):
        return "pause"
    modes = {lv.mode for lv in _levels().values()}
    return "ff" if modes == {"burn"} else "play" if modes == {"normal"} else "custom"


def _ff_until(key: str, kept: datetime | None, usage: dict, now: datetime) -> datetime:
    """L'échéance d'un niveau mis à « Tout consommer » : celle que budget.json lui donne déjà (gardée), sinon sa propre remise à zéro (runtime/usage.json),
    sinon celle de la fenêtre de 5 h, sinon maintenant + 5 h ; jamais au-delà de budget_order.MAX_DAYS."""
    if kept:
        return kept
    def reset(k: str) -> datetime | None:
        d = moment.parse((usage.get(k) or {}).get("resets_at") or "") if isinstance(usage.get(k), dict) else None
        return d if d and now < d <= now + timedelta(days=budget_order.MAX_DAYS) else None
    return reset("seven_day" if key == "week" else "five_hour") or reset("five_hour") or now + timedelta(hours=5)


def pace_set(raw: dict) -> dict:
    """Le sélecteur du header, un seul geste sur les deux fichiers : pause = operating/PAUSE (le budget reste) ; play = ni PAUSE ni arrêt dur (comme
    « Reprendre ») et budget.json au rythme normal ; ff = ni PAUSE ni arrêt dur, semaine et fenêtre de 5 h en burn, chacune avec l'échéance que budget.json
    lui donne déjà, sinon sa remise à zéro. Un niveau déjà où il doit être n'est pas réécrit : le governor n'apprend qu'un changement. Chaque bascule est un
    événement `pace` (from, to) de memory/log/events, où se lit l'effet de la proposition."""
    _only(raw, ("pace",))
    to = raw.get("pace")
    if to not in PACES:
        raise Refused(400, refusal("invalid", "pace : pause, play ou ff", "pace"))
    with _lock:
        was = pace()
        if was == to:
            raise Refused(409, refusal("conflict", PACE_ALREADY[to]))
        _write(lambda: _set_pace(to))
        StateStore(_home()).log("pace", **{"from": was, "to": pace(), "by": "director via console2"})
    return {"task": "pace"}


def _set_pace(to: str) -> None:
    sw = switches()
    if to == "pause":
        sw.turn("pause", False)
        return
    sw.path("PAUSE").unlink(missing_ok=True)   # ni `turn` (son réveil du tick s'ajouterait à celui du courrier) : le même geste que « Reprendre »
    sw.path("HARDSTOP").unlink(missing_ok=True)
    levels = _levels()
    if to == "play" and any(lv.mode != "normal" for lv in levels.values()):
        order = budget_order.Order(note="Lecture (header) : rythme normal")
    elif to == "ff" and any(lv.mode != "burn" for lv in levels.values()):
        now, store = datetime.now(timezone.utc), StateStore(_home())
        usage, doc = store.read("runtime/usage.json"), store.read("operating/budget.json")
        usage = usage if isinstance(usage, dict) else {}
        mw = Budget(_home()).read().max_workers if isinstance(doc, dict) else None
        order = budget_order.Order(*(budget_order.Level("burn", _ff_until(k, lv.until, usage, now)) for k, lv in levels.items()),
                                   max_workers=mw, note="Avance rapide (header) : semaine et fenêtre de 5 h en burn")
    else:
        _wake()
        return
    Budget(_home(), settings=conf.settings(), post=mail.service().post, switches=sw).set(order)


HANDLERS: dict[str, Callable[[dict], dict]] = {
    "switch-set": switch_set, "line-set": line_set, "wake": wake, "budget-set": budget_set, "pace-set": pace_set, "pool-set": pool_set,
    "quota-reread": _refresh("quota-reread", "la lecture du quota", lambda: _usage_refresh()),
    "gh-refresh": _refresh("gh-refresh", "la relecture de GitHub", lambda: _gh_refresh()),
}
