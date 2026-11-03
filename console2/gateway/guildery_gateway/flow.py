"""Le ProposalFlow de la passerelle (guildery.service.proposal_flow) : un par état lu, construit sur les ports du dépôt.

`gh` est celui du PATH (GhCli) ; le réveil du tick et le journal des contextes inutilisables sont ceux de la passerelle.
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

from . import journal, v1

GH_TIMEOUT_S = 30
_lock = threading.Lock()
_flow: ProposalFlow | None = None


def get() -> ProposalFlow:
    global _flow
    with _lock:
        if _flow is None:
            home = v1.state_home()
            # guildery.conf du code, évalué pour l'état (comme v1.conf) : INSTANCE_DIR, ENGINE_REPO.
            settings = Settings.load(v1.CODE_ROOT, environ={**os.environ, "GUILDERY_HOME": str(home)})
            _flow = ProposalFlow(home, StateStore(home), settings, Git(home), lambda repo: GhCli(repo, timeout=GH_TIMEOUT_S, ttl=0),
                                 wake=lambda: v1.load().wake(), warn=lambda what, **f: journal.emit("warn", "production", what=what, **f))
        return _flow


def reset() -> None:
    global _flow
    with _lock:
        _flow = None
