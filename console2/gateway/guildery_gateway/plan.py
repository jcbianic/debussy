"""Le plan des releases : operating/release-plan.json (extension de la v2 ; la v1 ne le lit pas).

Écrit en place par la passerelle, comme la v1 écrit release-priorities.json : sous verrou (un verrou de processus et un flock, pour
qu'un second processus ne perde pas une écriture), par un fichier temporaire puis `os.replace` (jamais un fichier à moitié écrit).
Un fichier illisible n'est JAMAIS écrasé : l'écriture est refusée (503) et le fichier reste tel quel.
"""
from __future__ import annotations

import fcntl
import json
import os
import threading
from pathlib import Path
from typing import Callable

from .paths import state_home
from .commands import Refused, refusal

_lock = threading.Lock()


def plan_file() -> Path:
    return state_home() / "operating/release-plan.json"


def _load(p: Path) -> dict:
    try:
        text = p.read_text()
    except FileNotFoundError:
        return {}
    except OSError as e:
        raise Refused(503, refusal("unavailable", f"le plan des releases est illisible ({e.__class__.__name__}) : rien n'est écrit"))
    try:
        d = json.loads(text)
    except ValueError:
        d = None
    if not isinstance(d, dict):
        raise Refused(503, refusal("unavailable", "le plan des releases (operating/release-plan.json) n'est pas un JSON lisible : rien n'est écrit, corrige le fichier"))
    return d


def update_plan(mutate: Callable[[dict], None]) -> dict:
    """Lit le plan, applique `mutate(plan)` (qui peut lever Refused : alors rien n'est écrit), l'écrit atomiquement, et le rend."""
    p = plan_file()
    lock = state_home() / "runtime/release-plan.lock"
    with _lock:
        try:
            lock.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(lock, os.O_CREAT | os.O_RDWR, 0o644)
        except OSError as e:
            raise Refused(503, refusal("unavailable", f"le verrou du plan est inaccessible ({e.__class__.__name__}) : rien n'est écrit"))
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            plan = _load(p)
            mutate(plan)
            tmp = p.with_name(p.name + ".tmp")
            try:
                p.parent.mkdir(parents=True, exist_ok=True)
                tmp.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n")
                os.replace(tmp, p)
            except OSError as e:
                tmp.unlink(missing_ok=True)
                raise Refused(503, refusal("unavailable", f"le plan n'a pas pu être écrit ({e.__class__.__name__})"))
            return plan
        finally:
            os.close(fd)
