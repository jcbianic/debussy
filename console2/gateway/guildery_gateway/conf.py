"""guildery.conf du code, évalué pour l'état lu (ce que faisait `v1.conf` : le bash de la v1, GUILDERY_HOME = l'état, l'environnement de la passerelle)."""
from __future__ import annotations

import os

from guildery.repository.settings import Settings

from . import v1


def settings() -> Settings:
    """Relu à chaque appel : la conf bouge (operating/workers.json, budget.json). Les modules qui la lisent à chaque requête la gardent."""
    return Settings.load(v1.CODE_ROOT, {**os.environ, "GUILDERY_HOME": str(v1.state_home())})
