"""Où lire : l'arbre du code et le checkout dont on lit l'état (deux variables d'environnement, rien d'autre)."""
from __future__ import annotations

import os
from pathlib import Path

CODE_ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[3])   # l'arbre dont on lit le code (bin/, src/, guildery.conf)


def state_home() -> Path:
    """Le checkout dont on lit l'état : GUILDERY_STATE_HOME, à défaut GUILDERY_HOME, à défaut l'arbre du code."""
    return Path(os.environ.get("GUILDERY_STATE_HOME") or os.environ.get("GUILDERY_HOME") or CODE_ROOT).resolve()
