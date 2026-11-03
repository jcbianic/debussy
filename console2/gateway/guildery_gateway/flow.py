"""Le ProposalFlow de la passerelle (guildery.service.proposal_flow) : un par état lu, construit sur les ports du dépôt.

`gh` est celui du PATH (GhCli) ; le réveil du tick (le Host de la passerelle) et le journal des contextes inutilisables sont ceux de la passerelle.
`reset()` oublie l'instance (les caches d'événements et de PR avec elle) : les tests.
"""
from __future__ import annotations

import os
import re
import threading
from pathlib import Path

from guildery.repository.channel import Discord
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


def _env_file(path: str) -> dict[str, str]:
    """KEY=value of a shell env file (`export` and one pair of quotes tolerated), {} when absent: the bot's env file and the secrets file, which bin/notify sources."""
    out: dict[str, str] = {}
    try:
        text = Path(path).read_text() if path else ""
    except OSError:
        return out
    for line in text.splitlines():
        if m := re.fullmatch(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*?)\s*", line):
            v = m[2]
            out[m[1]] = v[1:-1] if len(v) > 1 and v[0] == v[-1] and v[0] in "\"'" else v
    return out


def channel() -> Discord:
    """The Director's Discord channel (what bin/notify posts to), built from guildery.conf, the bot's env file and the secrets file: relu à chaque appel."""
    s, home = settings(), state_home()
    bot, secrets = _env_file(s.get("DISCORD_BOT_ENV")), _env_file(s.get("SECRETS_FILE"))
    return Discord(log=Path(s.get("LOGS") or home / "runtime/logs") / "notify.log", off=s.get("DISCORD_OFF_FILE"), modules_off=tuple(s.words("MODULES_OFF")),
                   bot_token=bot.get("DISCORD_BOT_TOKEN", ""), channel=s.get("DISCORD_CHANNEL_ID"), director=s.get("DISCORD_DIRECTOR_ID"),
                   webhook=os.environ.get("DISCORD_WEBHOOK_URL") or secrets.get("DISCORD_WEBHOOK_URL", ""))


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
            _flow = ProposalFlow(home, StateStore(home), settings(), Git(home), lambda repo: GhCli(repo, timeout=GH_TIMEOUT_S, ttl=0),
                                 wake=lambda: wake(), warn=lambda what, **f: journal.emit("warn", "production", what=what, **f))
        return _flow


def reset() -> None:
    global _flow
    with _lock:
        _flow = None
