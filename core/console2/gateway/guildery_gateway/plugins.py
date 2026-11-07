"""Les extensions que la passerelle sert : le cœur ne sait rien d'elles, elles se déclarent.

Une extension qui sert des routes les met dans `extensions/<nom>/src/guildery_<nom>/gateway.py`, qui expose `register(ctx) -> Plugin`.
`load` découvre ces modules, dans l'ordre de core/etc/modules.json, et ne garde que :
  - les extensions déclarées dans modules.json (un module dont les `files` sont sous extensions/<nom>/) ;
  - qui ne sont pas coupées par MODULES_OFF de guildery.conf (par id du module, par interrupteur ou par nom de dossier) : coupée, elle n'est ni
    importée ni montée (404) ; un drapeau (VOICE_OFF…) n'est pas une coupure de conf : l'extension reste montée et répond « coupée » elle-même ;
  - qui ont un gateway.py : sans lui l'extension est simplement absente, ce n'est pas une faute.
Un import ou un `register` qui échoue, une route déjà prise (par le cœur ou par une autre extension) : l'extension n'est pas montée, l'erreur est
une faute (`Loaded.faults`, id → texte) que GET /api/extensions montre sur sa ligne ; la passerelle ne tombe jamais.

Un plugin n'importe jamais guildery_gateway.app : tout ce qu'il lui faut du cœur (gardes d'écriture, lecture du corps, réponse JSON, service de
conversation, journal, interrupteurs, état lu) lui est remis par `Ctx`. `app.py` monte les routeurs ; `state.py` réunit les `features()` ;
`extensions.py` met `view()` sur la ligne de l'extension (sous `key`) et les `commands()` dans la liste des commandes.
"""
from __future__ import annotations

import importlib
import json
import sys
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

from fastapi import APIRouter

from .paths import CODE_ROOT, state_home


@dataclass(frozen=True)
class Ctx:
    """Ce que le cœur remet à une extension. `state_home()` : le checkout dont on lit l'état ; `code_root` : l'arbre du code ; `guard_write(request,
    content_type=…)`, `read_body(request, limit, too_big)` et `respond(body, status)` : ceux de /api/command ; `refused` : l'exception des
    gardes ; `talk()` : le service de conversation ; `ledger` : la classe du journal ; `switches` : la classe des drapeaux ; `refresh()` : recalculer
    tout de suite l'état annoncé par /api/state (les `features`)."""
    code_root: Path
    state_home: Callable[[], Path]
    guard_write: Callable
    read_body: Callable
    respond: Callable
    refused: type
    talk: Callable
    ledger: Any
    switches: Any
    refresh: Callable[[], Any]


def _none() -> list:
    return []


@dataclass(frozen=True)
class Plugin:
    """Une extension servie. `id` : celui du module de modules.json ; `router` : ses routes ; `features()` : ce qu'elle ajoute à
    `Snapshot.features` ; `view()` : ce que la ligne de GET /api/extensions porte sous `key` (None : rien) ; `commands()` : les commandes qu'elle
    sait déclencher."""
    id: str
    router: APIRouter
    features: Callable[[], list[str]] = _none
    view: Callable[[], Any] | None = None
    key: str = ""
    commands: Callable[[], list[str]] = _none


@dataclass
class Loaded:
    plugins: list[Plugin] = field(default_factory=list)
    faults: dict[str, str] = field(default_factory=dict)


CURRENT = Loaded()   # ce que app.py a chargé ; state.py et extensions.py le lisent, sans jamais importer app


def modules() -> list[dict]:
    """Les modules déclarés (core/etc/modules.json de l'état lu, à défaut du code), [] si le fichier manque ou est invalide."""
    for root in (state_home(), CODE_ROOT):
        try:
            doc = json.loads((root / "core/etc/modules.json").read_text())
        except (OSError, ValueError):
            continue
        return [m for m in doc.get("modules", []) if isinstance(m, dict) and isinstance(m.get("id"), str)] if isinstance(doc, dict) else []
    return []


def dirs_of(module: dict) -> list[str]:
    """Les dossiers extensions/<nom>/ où se trouvent les fichiers d'un module : leur nom."""
    files = module.get("files") if isinstance(module.get("files"), list) else []
    return sorted({f.split("/")[1] for f in files if isinstance(f, str) and f.startswith("extensions/") and f.count("/") >= 2})


def words_of(module: dict) -> set[str]:
    """Les mots par lesquels MODULES_OFF peut couper un module : son id, son interrupteur, le nom de son dossier."""
    sw = module.get("switch")
    return {module["id"], *([sw] if isinstance(sw, str) else []), *dirs_of(module)}


def is_off(module: dict, off: Iterable[str]) -> bool:
    return bool(words_of(module) & set(off))


def _routes(router: APIRouter) -> set[tuple[str, str]]:
    return {(m, r.path) for r in router.routes for m in (getattr(r, "methods", None) or ())}


def _import(name: str, src: Path):
    if str(src) not in sys.path:
        sys.path.append(str(src))   # PYTHONPATH le porte déjà en production ; ici pour un arbre qui ne l'a pas
    return importlib.import_module(f"guildery_{name}.gateway")


def load(ctx: Ctx, *, modules: list[dict] | None = None, off: Iterable[str] | None = None, reserved: Iterable[tuple[str, str]] = ()) -> Loaded:
    """Charge les extensions servies. `modules` et `off` : par défaut modules.json et MODULES_OFF ; `reserved` : (méthode, chemin) déjà pris par le cœur."""
    if modules is None:
        modules = globals()["modules"]()
    if off is None:
        from .conf import settings
        off = settings().words("MODULES_OFF")
    taken = set(reserved)
    out = Loaded()
    for m in modules:
        if is_off(m, off):
            continue
        for name in dirs_of(m):
            src = ctx.code_root / "extensions" / name / "src"
            if not (src / f"guildery_{name}" / "gateway.py").is_file():
                continue
            try:
                mod = _import(name, src)
                register = getattr(mod, "register", None)
                if not callable(register):
                    raise AttributeError(f"guildery_{name}.gateway n'a pas de register(ctx)")
                plugin = register(ctx)
                clash = sorted(f"{meth} {path}" for meth, path in _routes(plugin.router) & taken)
                if clash:
                    raise ValueError(f"route déjà prise : {', '.join(clash)}")
            except Exception as e:   # une extension cassée ne fait jamais tomber la passerelle
                out.faults[m["id"]] = f"{type(e).__name__}: {e}"
                print(f"gateway: l'extension {m['id']} n'est pas montée : {''.join(traceback.format_exception_only(type(e), e)).strip()}", file=sys.stderr)
                continue
            taken |= _routes(plugin.router)
            out.plugins.append(plugin)
    return out
