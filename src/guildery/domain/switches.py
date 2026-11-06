"""switches: the Director's console switches and what turning one means. Pure: the names, the flag each one is, the line a flag
carries when it is cut, the sentence of a gesture already made, the effects a transition has. Time is a parameter.

The Director's console (v1 page, console v2) turns four switches (`SWITCHES`: pause, the orchestra's chantiers, Discord, the
Répétitions) and stops or restarts the production lines it knows (`LINES`: the self-improvement; a release's line is the
release flow's). Each is a flag file of operating/ (`FLAG_OF`: names of `limits.FLAG_FILES`, plus NO_VERIFY, which the limits do
not know: the verify worker reads it alone, `EXTRA_FILES`). Cutting writes the flag with its `OFF_TEXT` and the time; turning
back on removes it. `service/switches.Switches` does the writing; this module says what the gesture is.

  transition(name, on, running=, hardstop=) -> Transition   what the gesture does, or the sentence saying it is already done
  off_line(name, at) -> str                                  the first line of the flag when `name` is cut at `at`
  halt_reason(pause=, hardstop=) -> str | None               why the Guildery is halted, None when it is not
  halted_text(why) -> str                                    the refusal of a wake while halted
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from guildery.domain.moment import PARIS

SWITCHES = ("pause", "build", "discord", "verify")
LINES = ("improve",)
LINE_LABELS = {"improve": "Auto-amélioration"}
FLAG_OF = {"pause": "PAUSE", "build": "NO_BUILD", "discord": "DISCORD_OFF", "verify": "NO_VERIFY", "improve": "NO_IMPROVE",
           "voice": "VOICE_OFF",   # the voice has a flag and a gesture, but is no console switch (not in SWITCHES): the voice routes turn it
           "vpn": "REMOTE_HOLD"}   # same for the VPN (the remote access): no console switch, the extension row turns it
EXTRA_FILES = {"NO_VERIFY": "operating/NO_VERIFY", "VOICE_OFF": "operating/VOICE_OFF"}   # flags `limits.FLAG_FILES` does not know

# What the v1 writes when it cuts (the first line of the flag: who, from where, when).
OFF_TEXT = {"pause": "paused by Director via console", "build": "concerts off by Director via console",
            "discord": "discord off by Director via console", "verify": "répétitions off by Director via console",
            "improve": "auto-amélioration en pause par le Director via la console",
            "voice": "voix coupée par le Director via la console", "vpn": "remote off by Director via console"}
ALREADY = {
    ("pause", True): "déjà en marche : rien n'est en pause", ("pause", False): "déjà en pause",
    ("build", True): "l'orchestre est déjà en marche", ("build", False): "l'orchestre est déjà à l'arrêt",
    ("discord", True): "Discord est déjà allumé", ("discord", False): "Discord est déjà éteint",
    ("verify", True): "les Répétitions sont déjà en marche", ("verify", False): "les Répétitions sont déjà à l'arrêt",
    ("improve", True): "l'auto-amélioration est déjà en marche", ("improve", False): "l'auto-amélioration est déjà à l'arrêt",
    ("voice", True): "la voix est déjà allumée", ("voice", False): "la voix est déjà coupée",
    ("vpn", True): "l'accès distant est déjà ouvert", ("vpn", False): "l'accès distant est déjà coupé",
}
DRIVE_ASK = ("The Director asked for a wake from the console: put work in flight now (governor.md § Drive), within the "
             "worker cap, and tell him in one message what you started or why nothing could start.")


@dataclass(frozen=True)
class Transition:
    """What turning `name` to `on` does. `already`: the sentence saying there is nothing to do (nothing is written); else the
    flag is written or removed, then `lift_hardstop` (« Reprendre » lifts the quota's hard stop too), `wake_tick`, `kick_verify`
    (the Répétitions are back: start a worker) as flagged."""
    name: str
    on: bool
    already: str = ""
    lift_hardstop: bool = False
    wake_tick: bool = False
    kick_verify: bool = False


def transition(name: str, on: bool, *, running: bool, hardstop: bool) -> Transition:
    """`running`: the thing works (its flag is absent); `hardstop`: the quota's hard stop is held. A gesture already made does
    nothing (the v1 would rewrite the flag and its time) — except « Reprendre », which has an effect while the hard stop lasts."""
    if name not in FLAG_OF:
        raise ValueError(f"unknown switch: {name}")
    if running == on and not (name == "pause" and on and hardstop):
        return Transition(name, on, already=ALREADY[(name, on)])
    return Transition(name, on, lift_hardstop=name == "pause" and on, wake_tick=name == "pause" and on,
                      kick_verify=name == "verify" and on)


def off_line(name: str, at: datetime) -> str:
    """The flag's content when `name` is cut at `at` (an aware datetime): the v1's line and the time in Paris."""
    return f"{OFF_TEXT[name]} {at.astimezone(PARIS).isoformat(timespec='seconds')}\n"


def halt_reason(*, pause: bool, hardstop: bool) -> str | None:
    """« en pause » or « arrêt de quota » (the v1 page's halt()), else None."""
    return "en pause" if pause else "arrêt de quota" if hardstop else None


def halted_text(why: str) -> str:
    return f"La Guildery est à l'arrêt ({why}) : reprends d'abord"
