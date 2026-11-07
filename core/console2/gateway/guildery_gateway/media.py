"""Les démos d'une PR (bridge/review/...), servies en lecture par une route BORNÉE : le chemin vient de la fiche (relatif à HOME), jamais d'un
chemin libre. Liste blanche stricte : préfixe bridge/review/, caractères sûrs, extensions de média fixes, aucun segment `..`, `.` ni caché,
aucun lien symbolique sur le chemin (ni fichier, ni dossier), résolution sous bridge/review, dossiers `src-*`/`__*` exclus (comme demos() de
la v1), taille plafonnée. Les types de médias sont fixes (table ci-dessous), jamais devinés.
Les livrables d'une carte (`card-deliverables`, detail.deliverables_of) y ajoutent du texte (`text=True`, la route `artifact` de la carte
seule) : .md, .txt, .log servis en texte brut (text/plain, jamais HTML), sous la même liste blanche. Le rapport d'une étude
(departments/<dept>/<nom>.md, le champ `report` de la carte, jamais un chemin de la requête) a sa propre liste blanche, `resolve_report`."""
from __future__ import annotations

import os
import re
from pathlib import Path

from .paths import state_home

PREFIX = "bridge/review/"
# = DEMO_EXT de bin/console, sans .md (une note n'est pas un média).
MEDIA_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp",
               ".webm": "video/webm", ".mp4": "video/mp4"}
# Les livrables en texte (proposition 2026-11-04-d18) : lus en texte brut, jamais rendus en HTML. Ni PDF, ni SVG.
TEXT_TYPES = {".md": "text/plain; charset=utf-8", ".txt": "text/plain; charset=utf-8", ".log": "text/plain; charset=utf-8"}
SAFE = re.compile(r"^bridge/review/[A-Za-z0-9][A-Za-z0-9._-]*(/[A-Za-z0-9][A-Za-z0-9._-]*)*$")
# Le rapport d'une étude : un .md d'un département, ni sa charte ni sa feuille de route (REPORT_RE de bin/console).
REPORT = re.compile(r"^(?:instance/[a-z0-9][a-z0-9-]*/)?departments/[A-Za-z0-9][A-Za-z0-9._-]*/(?!(?:charter|roadmap)\.md$)[A-Za-z0-9][A-Za-z0-9._-]*\.md$")
MAX_BYTES = 200_000_000
TEXT_MAX_BYTES = 2_000_000
MAX_PATH = 300


def resolve(rel: str, text: bool = False) -> tuple[Path, str] | None:
    """(fichier, type de média) si `rel` est une démo servable, sinon None (la route répond 404, sans dire pourquoi). `text` : un .md, .txt
    ou .log de bridge/review l'est aussi, en texte brut (les livrables d'une carte)."""
    if not isinstance(rel, str) or len(rel) > MAX_PATH or not SAFE.fullmatch(rel):
        return None
    parts = rel.split("/")
    if any(p in (".", "..") or p.startswith(".") for p in parts) or any(p.startswith(("src-", "__")) for p in parts[2:-1]):
        return None
    ext = Path(rel).suffix.lower()
    ctype = MEDIA_TYPES.get(ext) or (TEXT_TYPES.get(ext) if text else None)
    if not ctype:
        return None
    return _under(rel, "bridge/review", ctype)


def resolve_report(rel: str) -> tuple[Path, str] | None:
    """(fichier, texte brut) si `rel` est le rapport d'une étude, departments/<dept>/<nom>.md (le champ `report` de la carte), sinon None."""
    if not isinstance(rel, str) or len(rel) > MAX_PATH or not REPORT.fullmatch(rel):
        return None
    if rel.startswith("departments/"):   # a card written before the instance had its own folder: the Guildery's
        rel = "instance/guildery/" + rel
    return _under(rel, rel.rsplit("/", 1)[0], TEXT_TYPES[".md"])


def _under(rel: str, base: str, ctype: str) -> tuple[Path, str] | None:
    """Le fichier `rel` (relatif à HOME), si aucun maillon n'est un lien symbolique, qu'il se résout sous `base` et tient sous le plafond."""
    parts = rel.split("/")
    if any(p in ("", ".", "..") or p.startswith(".") for p in parts):
        return None
    home = state_home()
    try:
        cur = home
        for p in parts:   # aucun maillon n'est un lien symbolique : on remonte de HOME vers le fichier, un à un
            cur = cur / p
            if cur.is_symlink():
                return None
        root = (home / base).resolve()
        real = cur.resolve(strict=True)
        st = os.stat(real)
    except (OSError, ValueError):
        return None
    if not real.is_file() or not real.is_relative_to(root) or st.st_size > (TEXT_MAX_BYTES if ctype.startswith("text/") else MAX_BYTES):
        return None
    return real, ctype
