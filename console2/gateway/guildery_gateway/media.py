"""Les démos d'une PR (bridge/review/...), servies en lecture par une route BORNÉE : le chemin vient de la fiche (relatif à HOME), jamais d'un
chemin libre. Liste blanche stricte : préfixe bridge/review/, caractères sûrs, extensions de média fixes, aucun segment `..`, `.` ni caché,
aucun lien symbolique sur le chemin (ni fichier, ni dossier), résolution sous bridge/review, dossiers `src-*`/`__*` exclus (comme demos() de
la v1), taille plafonnée. Les types de médias sont fixes (table ci-dessous), jamais devinés."""
from __future__ import annotations

import os
import re
from pathlib import Path

from .paths import state_home

PREFIX = "bridge/review/"
# = DEMO_EXT de bin/console, sans .md (une note n'est pas un média).
MEDIA_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp",
               ".webm": "video/webm", ".mp4": "video/mp4"}
SAFE = re.compile(r"^bridge/review/[A-Za-z0-9][A-Za-z0-9._-]*(/[A-Za-z0-9][A-Za-z0-9._-]*)*$")
MAX_BYTES = 200_000_000
MAX_PATH = 300


def resolve(rel: str) -> tuple[Path, str] | None:
    """(fichier, type de média) si `rel` est une démo servable, sinon None (la route répond 404, sans dire pourquoi)."""
    if not isinstance(rel, str) or len(rel) > MAX_PATH or not SAFE.fullmatch(rel):
        return None
    parts = rel.split("/")
    if any(p in (".", "..") or p.startswith(".") for p in parts) or any(p.startswith(("src-", "__")) for p in parts[2:-1]):
        return None
    ctype = MEDIA_TYPES.get(Path(rel).suffix.lower())
    if not ctype:
        return None
    home = state_home()
    try:
        cur = home
        for p in parts:   # aucun maillon n'est un lien symbolique : on remonte de HOME vers le fichier, un à un
            cur = cur / p
            if cur.is_symlink():
                return None
        root = (home / "bridge/review").resolve()
        real = cur.resolve(strict=True)
        st = os.stat(real)
    except (OSError, ValueError):
        return None
    if not real.is_file() or not real.is_relative_to(root) or st.st_size > MAX_BYTES:
        return None
    return real, ctype
