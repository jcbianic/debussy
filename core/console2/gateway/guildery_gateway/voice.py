"""L'extension Voix (core/etc/modules.json, id `voix`) servie par la passerelle : dictée et lecture à voix haute.

Tout le code est `guildery_voice.service` (extensions/voice/src) (workers Whisper et Piper, verrous, texte lisible, lexique) : la passerelle n'écrit que le
transport. Le service est celui de l'état lu : voix par défaut de guildery.conf, lexique de l'instance, événements voice.* dans son journal.
Rien d'un enregistrement ni de son texte n'est gardé ni journalisé (voice.transcribe et voice.speak ne portent que des durées).
"""
from __future__ import annotations

import os
import threading

from guildery.service.ledger import Ledger
from guildery.service.switches import Switches
from guildery.service.talk import Message
from guildery_voice.service import MAX_BYTES, Cut, Refused, Voice, parse_from  # noqa: F401  (Refused et Cut : ce que la route attrape)
from guildery_voice.service import turn as _turn
from guildery_voice.service import uninstall  # noqa: F401  (la route de désinstallation)

from .mail import service as talk_service
from .paths import CODE_ROOT, state_home

VOICE_BIN = CODE_ROOT / "bin/voice"
_lock = threading.Lock()
_voice: Voice | None = None


def present() -> bool:
    """bin/voice est dans le code lu : la page Extensions offre d'installer, de couper et de rallumer la voix. Installée ou non
    (`bin/voice setup`), c'est le premier appel qui le dit (503, « pas installé ») : la console n'a pas à le deviner."""
    return VOICE_BIN.is_file()


def available() -> bool:
    """Annoncée dans `Snapshot.features` (« voice ») : bin/voice est là ET la voix n'est pas coupée (VOICE_OFF). Coupée, la console
    masque le micro et la lecture ; `present()` garde pourtant « Rallumer » et « Installer » offerts."""
    return present() and not Switches(state_home()).on("VOICE_OFF")


def turn(enabled: bool) -> None:
    """Coupe (`enabled` faux) ou rallume la voix : le drapeau VOICE_OFF, les workers fermés, voice.off / voice.on au journal.
    Refused 409 si elle l'est déjà."""
    _turn(service(), Switches(state_home()), enabled)


def service() -> Voice:
    """Le service voix de ce processus, un seul : ses workers résidents et ses verrous (le GPU n'en sert qu'un) vivent avec lui."""
    global _voice
    with _lock:
        if _voice is None:
            _voice = Voice.open(CODE_ROOT, state_home(), log=Ledger.for_tree(CODE_ROOT, {**os.environ, "GUILDERY_HOME": str(state_home())}).record)
        return _voice


def message_body(thread: str, name: str) -> str | None:
    """Le texte d'un message de Guildery (fichier `name` de la conversation `thread`) tel que la console l'a sur disque, jamais un
    texte venu de la page ; None si ce n'est pas un message de Guildery."""
    m: Message | None = next((m for m in talk_service().messages() if m.thread == thread and m.file == name and m.who == "guildery"), None)
    return m.body if m else None
