"""Les fichiers qui définissent un board, en lecture seule (extension Guildery, MAPPING.md) : la liste fermée et le contenu brut d'un seul fichier de cette liste.
Tout se délègue au service board_files (liste fermée, liens symboliques, plafond, secrets) : ici, seulement la forme des réponses. None = 404, sans dire pourquoi."""
from __future__ import annotations

from guildery.service.board_files import BoardFiles

from .models import BoardFilesView, BoardFileView, BoardFlowView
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


def flow(kind: str) -> BoardFlowView | None:
    """Le board `kind` tel que son fichier le décrit (étapes, colonnes, entrées et sorties), ou None (autre board que « self », fichier absent ou refusé, YAML invalide)."""
    f = BoardFiles.open(state_home()).flow(kind)
    if f is None:
        return None
    return BoardFlowView(kind=kind, mode="orchestrated", columns=[{"id": c.id, "label": c.label, "steps": list(c.steps)} for c in f.columns], steps=[
        {"id": s.id, "label": s.label, "column": s.column, "optional": s.optional,
         "enters": [{"from": e.source, "when": e.when} for e in s.enters],
         "exits": [{"to": x.target, "when": x.when, "verdict": x.verdict} for x in s.exits]} for s in f.steps])
