"""guildery.conf du code, évalué pour l'état lu (GUILDERY_HOME = l'état, l'environnement de la passerelle)."""
from __future__ import annotations

import os

from guildery.repository.settings import Settings

from .paths import CODE_ROOT, state_home


def settings() -> Settings:
    """Relu à chaque appel : la conf bouge (operating/workers.json, budget.json). Les modules qui la lisent à chaque requête la gardent."""
    return Settings.load(CODE_ROOT, {**os.environ, "GUILDERY_HOME": str(state_home())})
