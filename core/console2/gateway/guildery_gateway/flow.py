"""Le ProposalFlow de la passerelle (guildery.service.proposal_flow) : un par état lu, construit par `ProposalFlow.for_tree` (git et `gh` réels).

`gh` est celui du PATH (délai GH_TIMEOUT_S) ; le réveil du tick (le Host de la passerelle) et le journal des contextes inutilisables sont ceux de la passerelle.
`reset()` oublie l'instance (les caches d'événements et de PR avec elle) : les tests.
"""
from __future__ import annotations

import threading

from guildery.repository.state_store import StateStore
from guildery.service.proposal_flow import ProposalFlow

from . import journal
from .conf import settings   # noqa: F401 (re-exported: callers say flow.settings())
from .paths import state_home

GH_TIMEOUT_S = 30
_lock = threading.Lock()
_flow: ProposalFlow | None = None


def wake() -> None:
    """Réveille le tick (l'enveloppe unique du réveil : launchctl kickstart ou systemctl --user start guildery-tick.service).
    Celui du Host de la passerelle (release_cmd_switch)."""
    from . import release_cmd_switch   # à l'appel : release_cmd_switch importe des modules qui importent celui-ci
    release_cmd_switch.wake_tick()


def get() -> ProposalFlow:
    global _flow
    with _lock:
        if _flow is None:
            home = state_home()
            _flow = ProposalFlow.for_tree(home, StateStore(home), settings(), wake=lambda: wake(), gh_timeout_s=GH_TIMEOUT_S,
                                          warn=lambda what, **f: journal.emit("warn", "production", what=what, **f))
        return _flow


def reset() -> None:
    global _flow
    with _lock:
        _flow = None
