"""GET /api/services (extension Guildery) : le commit sur lequel tourne chaque pièce et la pointe de origin/main, pour Instance › Machine › Services.

    gateway  le commit de CODE_ROOT lu UNE fois au démarrage du processus (GATEWAY_COMMIT) : un atterrissage qui n'a pas encore relancé la passerelle
             ne montre pas le nouveau commit (journal.version() relit à chaque appel, ce n'est pas ça qu'on veut ici) ;
    core     la tête du checkout de l'état (le tick et le cœur lisent le code du checkout à chaque passage) au moment de la lecture ;
    console  le commit de son build, que la console envoie (`?console=<sha>`, CONSOLE_BUILD_ID) : la passerelle ne peut pas le lire, elle le situe seulement ;
    remote   la pointe de origin/main : un fetch de origin main dans la ref privée refs/guildery/remote-main (30 s au plus), gardée TTL_S et refait hors de la
             requête (un fil, un seul à la fois : ouvrir la page n'attend jamais le réseau). Sans réponse (panne, délai) : cette ref privée puis la ref locale
             refs/remotes/origin/main, `source: "fetched"` (le dernier fetch, pas le direct) ; aucune des deux : `source: "none"`.

`console.stale` dit si le build de la console est en retard sur son code : vrai quand HEAD (le checkout de l'état) porte, depuis le commit du build (son ancêtre),
au moins un commit qui touche `core/console2/` hors `core/console2/gateway/` et hors `*.md` (`git rev-list --count <build>..HEAD -- core/console2 ':(exclude)core/console2/gateway'
':(exclude)*.md'`) ; faux sinon ; absent quand on ne sait pas (buildId « dev » ou autre qu'un sha, sha inconnu du dépôt, build qui n'est pas un ancêtre de HEAD).
C'est la règle de `needs_build` de bin/land (core/src/guildery/service/_land_deploy.py), qui décide de reconstruire à l'atterrissage : si l'une change, l'autre aussi.
`build` est le contenu de runtime/console2-build.json ({state, sha, at[, error]}, écrit par `bin/console2 rebuild`), tel quel ; absent ou illisible : absent.

La relation de chaque commit avec la pointe se lit aux objets locaux seulement (jamais le réseau) : `same`, `ahead` (la pointe est un ancêtre : N commits en avance,
l'état normal ici, les atterrissages ne sont pas poussés), `behind` (le commit est un ancêtre de la pointe, dont l'objet est connu : N en retard), sinon `unknown`.
`missing` compte les commits de la pointe que la pièce n'a pas (`rev-list <commit>..<pointe>`) : ses propres commits ne comptent pas, donc « ahead » donne 0 et une
divergence donne N ; absent quand le commit ou la pointe ne sont pas des objets locaux. `remote.local` dit si l'objet de la pointe est connu ici (faux : en retard sans compte).
Un seul fetch, en fond, dans une ref privée : jamais dans la requête, jamais origin/main (à bin/sync) ni FETCH_HEAD.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable, Literal

from .models import View
from .paths import CODE_ROOT, state_home

TTL_S = 600          # la pointe de origin/main est gardée 10 min
FAIL_TTL_S = 60      # un échec (réseau, délai) est retenté plus tôt
FETCH_TIMEOUT_S = 30
REMOTE_REF = "refs/guildery/remote-main"   # privée : ni origin/main ni FETCH_HEAD ne bougent
GIT_TIMEOUT_S = 5
HASH = re.compile(r"[0-9a-f]{7,40}")
clock = time.monotonic


class RelationView(View):
    kind: Literal["same", "ahead", "behind", "unknown"]
    count: int | None = None


class CommitView(View):
    sha: str | None = None   # 7 caractères ; absent hors d'un dépôt git
    relation: RelationView
    stale: bool | None = None   # la console seulement : son build est en retard sur son code (voir plus haut) ; None : inconnu
    missing: int | None = None   # les commits de origin/main que cette pièce n'a pas ; absent quand le commit ou la pointe ne sont pas des objets locaux


class RemoteView(View):
    sha: str | None = None
    local: bool | None = None   # l'objet de la pointe est-il connu ici ; absent sans pointe
    source: Literal["live", "fetched", "none"]   # live : fetch en fond ; fetched : le dernier fetch (ref locale) ; none : ni l'un ni l'autre


class BuildView(View):
    state: Literal["building", "ok", "failed"]
    sha: str
    at: str
    error: str | None = None


class ServicesVersionsView(View):
    remote: RemoteView
    gateway: CommitView
    core: CommitView
    console: CommitView | None = None   # absent quand la console n'a pas dit de quel commit elle est faite
    build: BuildView | None = None      # runtime/console2-build.json ; absent quand il manque ou ne se lit pas


def _git(home: Path, *args: str, timeout: float = GIT_TIMEOUT_S, env: dict[str, str] | None = None) -> subprocess.CompletedProcess | None:
    """Une commande git en lecture sur `home` ; None si git manque ou dépasse le délai."""
    try:
        return subprocess.run(["git", "-C", str(home), *args], capture_output=True, text=True, timeout=timeout,
                              env={**os.environ, "GIT_TERMINAL_PROMPT": "0", **(env or {})})
    except (OSError, subprocess.TimeoutExpired):
        return None


def _out(home: Path, *args: str, **kw) -> str | None:
    r = _git(home, *args, **kw)
    return r.stdout.strip() or None if r is not None and r.returncode == 0 else None


def _capture(root: Path) -> str | None:
    """Le commit complet de `root`, `None` hors d'un dépôt."""
    return _out(root, "rev-parse", "HEAD")


GATEWAY_COMMIT = _capture(CODE_ROOT)   # une fois, à l'import : le code que ce processus a chargé


def _resolve(home: Path, rev: str) -> str | None:
    return _out(home, "rev-parse", "--verify", "-q", f"{rev}^{{commit}}")


def _commit(home: Path, rev: str) -> str | None:
    """Le commit complet d'un SHA (7 à 40 hexa : jamais une option, jamais une plage) connu du dépôt ; None sinon."""
    return _resolve(home, rev) if HASH.fullmatch(rev) else None


def _is_ancestor(home: Path, old: str, new: str) -> bool:
    r = _git(home, "merge-base", "--is-ancestor", old, new)
    return r is not None and r.returncode == 0


def _count(home: Path, since: str, to: str) -> int | None:
    n = _out(home, "rev-list", "--count", f"{since}..{to}")
    return int(n) if n and n.isdigit() else None


def _missing(home: Path, running: str | None, tip: str | None) -> int | None:
    run = _commit(home, running) if running else None
    top = _commit(home, tip) if tip else None
    if not run or not top:
        return None
    return 0 if run == top else _count(home, run, top)


def relation(home: Path, running: str | None, tip: str | None) -> RelationView:
    run = _commit(home, running) if running else None
    top = _commit(home, tip) if tip else None
    if not run or not top:
        return RelationView(kind="unknown")
    if run == top:
        return RelationView(kind="same")
    for kind, old, new in (("ahead", top, run), ("behind", run, top)):
        if _is_ancestor(home, old, new) and (n := _count(home, old, new)):
            return RelationView(kind=kind, count=n)
    return RelationView(kind="unknown")


def _stale(home: Path, build: str) -> bool | None:
    """Vrai si le code de la console a bougé depuis son build (règle de needs_build, bin/land) ; None si le build n'est pas un ancêtre connu de HEAD."""
    sha, head = _commit(home, build), _capture(home)
    if not sha or not head or not _is_ancestor(home, sha, head):
        return None
    n = _out(home, "rev-list", "--count", f"{sha}..{head}", "--", "core/console2", ":(exclude)core/console2/gateway", ":(exclude)*.md")
    return int(n) > 0 if n and n.isdigit() else None


def _build_state(home: Path) -> BuildView | None:
    try:
        return BuildView.model_validate(json.loads((home / "runtime/console2-build.json").read_text()))
    except (OSError, ValueError):   # absent, illisible, pas du json, forme inattendue (ValidationError en est une)
        return None


# ── la pointe de origin/main : lue hors de la requête, gardée ──
_lock = threading.Lock()
_cache: dict[str, tuple[str | None, float]] = {}   # checkout -> (pointe lue en direct ou None, jusqu'à quand elle vaut)
_inflight: set[str] = set()


def _spawn(fn: Callable[[], None]) -> None:
    threading.Thread(target=fn, daemon=True, name="services-remote-fetch").start()


def reset() -> None:
    with _lock:
        _cache.clear()
        _inflight.clear()


def _live_tip(home: Path) -> str | None:
    # BatchMode : une phrase secrète SSH ne se demande jamais (le fil resterait pendu) ; le GIT_SSH_COMMAND de l'utilisateur, s'il y en a un, reste le sien
    ssh = {} if "GIT_SSH_COMMAND" in os.environ else {"GIT_SSH_COMMAND": "ssh -o BatchMode=yes -o ConnectTimeout=8"}
    r = _git(home, "-c", "gc.auto=0", "fetch", "-q", "--no-tags", "--no-write-fetch-head", "--refmap=", "origin", f"+refs/heads/main:{REMOTE_REF}", timeout=FETCH_TIMEOUT_S, env=ssh)
    return _resolve(home, REMOTE_REF) if r is not None and r.returncode == 0 else None


def _refresh(home: Path) -> None:
    try:
        tip = _live_tip(home)
        until = clock() + (TTL_S if tip else FAIL_TTL_S)
        with _lock:
            _cache[str(home)] = (tip, until)
    finally:
        with _lock:
            _inflight.discard(str(home))


def _remote(home: Path) -> tuple[str | None, str]:
    """(la pointe, sa source) : la lecture en direct gardée si elle est là, sinon la ref locale pendant que la lecture se fait."""
    key = str(home)
    with _lock:
        entry = _cache.get(key)
        start = (entry is None or entry[1] <= clock()) and key not in _inflight
        if start:
            _inflight.add(key)
    if start:
        _spawn(lambda: _refresh(home))
    with _lock:
        entry = _cache.get(key)
    if entry and entry[0]:
        return entry[0], "live"
    local = _resolve(home, REMOTE_REF) or _resolve(home, "refs/remotes/origin/main")
    return (local, "fetched") if local else (None, "none")


def _piece(home: Path, sha: str | None, tip: str | None) -> CommitView:
    return CommitView(sha=sha[:7] if sha else None, relation=relation(home, sha, tip), missing=_missing(home, sha, tip))


def view(console: str | None = None) -> ServicesVersionsView:
    home = state_home()
    tip, source = _remote(home)
    return ServicesVersionsView(
        remote=RemoteView(sha=tip[:7] if tip else None, local=bool(_commit(home, tip)) if tip else None, source=source),   # type: ignore[arg-type]
        gateway=_piece(home, GATEWAY_COMMIT, tip),
        core=_piece(home, _capture(home), tip),
        console=_piece(home, console, tip).model_copy(update={"stale": _stale(home, console)}) if console and HASH.fullmatch(console) else None,
        build=_build_state(home))
