"""Le ProposalFlow de la passerelle (guildery.service.proposal_flow) : un par état lu, construit sur les ports du dépôt.

`gh` est celui du PATH (GhCli) ; le réveil du tick (le Host de la passerelle) et le journal des contextes inutilisables sont ceux de la passerelle.
`reset()` oublie l'instance (les caches d'événements et de PR avec elle) : les tests.
"""
from __future__ import annotations

import os
import threading

from guildery.repository.git import Git
from guildery.repository.github import GhCli
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service.proposal_flow import ProposalFlow

from . import journal
from .paths import CODE_ROOT, state_home

GH_TIMEOUT_S = 30
_lock = threading.Lock()
_flow: ProposalFlow | None = None


def settings() -> Settings:
    """guildery.conf du code, évalué pour l'état (INSTANCE_DIR, ENGINE_REPO, workers.json…), relu à chaque appel."""
    return Settings.load(CODE_ROOT, environ={**os.environ, "GUILDERY_HOME": str(state_home())})


def wake() -> None:
    """Réveille le tick (l'enveloppe unique du réveil : launchctl kickstart ou systemctl --user start guildery-tick.service).
    Pour l'instant celui de la v1 ; repository/host.py la remplacera."""
    from . import release_cmd_switch   # à l'appel : release_cmd_switch importe des modules qui importent celui-ci
    release_cmd_switch.wake_tick()


def get() -> ProposalFlow:
    global _flow
    with _lock:
        if _flow is None:
            home = state_home()
            _flow = ProposalFlow(home, StateStore(home), settings(), Git(home), lambda repo: GhCli(repo, timeout=GH_TIMEOUT_S, ttl=0),
                                 wake=lambda: wake(), warn=lambda what, **f: journal.emit("warn", "production", what=what, **f))
        return _flow


def reset() -> None:
    global _flow
    with _lock:
        _flow = None
