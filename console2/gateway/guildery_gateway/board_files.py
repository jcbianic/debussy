"""Les fichiers qui définissent un board, en lecture seule (extension Guildery, MAPPING.md) : la liste fermée et le contenu brut d'un seul fichier de cette liste.
Tout se délègue au service board_files (liste fermée, liens symboliques, plafond, secrets) : ici, seulement la forme des réponses. None = 404, sans dire pourquoi."""
from __future__ import annotations

from guildery.service.board_files import BoardFiles

from .models import BoardFilesView, BoardFileView
from .paths import state_home


def listing(kind: str) -> BoardFilesView | None:
    """Les fichiers du board `kind` présents dans le home ; None pour un board sans liste (autre que « self »)."""
    files = BoardFiles.open(state_home()).listing(kind)
    if not files:
        return None
    return BoardFilesView(kind=kind, files=[{"path": f.path, "label": f.label, "format": f.format, "bytes": f.size} for f in files])


def content(kind: str, path: str) -> BoardFileView | None:
    """Le texte brut du fichier `path` du board `kind`, ou None (hors liste, lien symbolique, trop gros, secret, absent)."""
    c = BoardFiles.open(state_home()).read(kind, path)
    return None if c is None else BoardFileView(kind=kind, path=c.path, format=c.format, bytes=c.bytes, text=c.text)
