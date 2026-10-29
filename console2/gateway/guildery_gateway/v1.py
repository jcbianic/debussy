"""La logique de la v1 (bin/console), importée sans serveur et pointée sur l'état à lire.

bin/console n'a pas d'extension .py : chargé par SourceFileLoader (comme tests/support.py load_script),
son `main()` ne tourne pas (`__name__` n'est pas "__main__"). À l'import il fixe `HOME` d'après son propre
emplacement, lit guildery.conf par un sous-processus bash et pose ses chemins : on les ramène ensuite sur
GUILDERY_STATE_HOME. Rien n'est écrit (vérifié à strace, voir MAPPING.md § 8), hors les `mkdir -p` des caches
de guildery.conf, idempotents et hors de l'état.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import threading
from pathlib import Path

CODE_ROOT = Path(__file__).resolve().parents[3]   # l'arbre dont on lit le code (bin/console, bin/lib)


def state_home() -> Path:
    """Le checkout dont on lit l'état : GUILDERY_STATE_HOME, à défaut GUILDERY_HOME, à défaut l'arbre du code."""
    return Path(os.environ.get("GUILDERY_STATE_HOME") or os.environ.get("GUILDERY_HOME") or CODE_ROOT).resolve()


_lock = threading.Lock()
_mod = None


def _rebase(mod, old: Path, new: Path) -> list[str]:
    """Les globales Path de `mod` sous `old` (hors bin/, scripts jamais lancés ici) passent sous `new`."""
    moved = []
    for k, v in list(vars(mod).items()):
        if isinstance(v, Path) and v.is_relative_to(old) and not v.is_relative_to(old / "bin"):
            setattr(mod, k, new / v.relative_to(old))
            moved.append(k)
    return moved


def conf(*names: str) -> dict:
    """Variables de guildery.conf du code, évaluées pour l'état (il y lit operating/workers.json, budget.json)."""
    script = f'. "{CODE_ROOT}/guildery.conf"; ' + "; ".join(f'printf "%s\\0" "${n}"' for n in names)
    out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env={**os.environ, "GUILDERY_HOME": str(state_home())}).stdout
    return dict(zip(names, out.split("\0")))


def load():
    """Le module bin/console, chargé une fois, ses chemins sous state_home(). Idempotent, sûr entre threads."""
    global _mod
    with _lock:
        if _mod is not None:
            return _mod
        new = state_home()
        # guildery.conf (lu par le sous-processus de conf()) résout GUILDERY_HOME : l'état, pas le code.
        os.environ["GUILDERY_HOME"] = str(new)
        sys.dont_write_bytecode = True
        loader = importlib.machinery.SourceFileLoader("guildery_console_v1", str(CODE_ROOT / "bin/console"))
        spec = importlib.util.spec_from_loader("guildery_console_v1", loader)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["guildery_console_v1"] = mod
        loader.exec_module(mod)
        old = mod.HOME
        for m in [mod, *(sys.modules.get(n) for n in ("asks", "factory", "release_steps", "ux", "host", "auto_scope", "remote", "roster", "usage_split", "copy_lexicon"))]:
            if m is not None:
                _rebase(m, old, new)
        mod.HOME = new
        mod.WF = mod.load_workflows()   # lu à l'import depuis l'arbre du code : relu dans l'état
        _mod = mod
        return mod


def improvements() -> list[dict]:
    """Les cartes de la v1, telles que le board les compte : la même fonction sur le même état."""
    v1 = load()
    return v1.improvements(v1.messages(), v1.sessions())
