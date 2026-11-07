"""switches: the Director's console switches and what turning one means. Pure: the names, the flag each one is, the line a flag
carries when it is cut, the sentence of a gesture already made, the effects a transition has. Time is a parameter.

The Director's console (v1 page, console v2) turns three switches (`SWITCHES`: pause, the orchestra's chantiers, the
Répétitions) and stops or restarts the production lines it knows (`LINES`: the self-improvement; a release's line is the
release flow's). Each is a flag file of operating/ (`FLAG_OF`: names of `limits.FLAG_FILES`, plus NO_VERIFY, which the limits do
not know: the verify worker reads it alone, `EXTRA_FILES`). Cutting writes the flag with its `OFF_TEXT` and the time; turning
back on removes it. `service/switches.Switches` does the writing; this module says what the gesture is.

  extension_flags(modules) -> ExtensionFlags                 the flags, files and sentences the extensions declare in modules.json
  transition(name, on, running=, hardstop=, ext=) -> Transition   what the gesture does, or the sentence saying it is already done
  off_line(name, at, ext=) -> str                            the first line of the flag when `name` is cut at `at`
  halt_reason(pause=, hardstop=) -> str | None               why the Guildery is halted, None when it is not
  halted_text(why) -> str                                    the refusal of a wake while halted
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from guildery.domain.moment import PARIS

SWITCHES = ("pause", "build", "verify")
LINES = ("improve",)
LINE_LABELS = {"improve": "Auto-amélioration"}
FLAG_OF = {"pause": "PAUSE", "build": "NO_BUILD", "verify": "NO_VERIFY", "improve": "NO_IMPROVE",
           "vpn": "REMOTE_HOLD"}   # same for the VPN (the remote access): no console switch, the extension row turns it
EXTRA_FILES = {"NO_VERIFY": "operating/NO_VERIFY"}   # flags `limits.FLAG_FILES` does not know

# What the v1 writes when it cuts (the first line of the flag: who, from where, when).
OFF_TEXT = {"pause": "paused by Director via console", "build": "concerts off by Director via console",
            "verify": "répétitions off by Director via console",
            "improve": "auto-amélioration en pause par le Director via la console",
            "vpn": "remote off by Director via console"}
ALREADY = {
    ("pause", True): "déjà en marche : rien n'est en pause", ("pause", False): "déjà en pause",
    ("build", True): "l'orchestre est déjà en marche", ("build", False): "l'orchestre est déjà à l'arrêt",
    ("verify", True): "les Répétitions sont déjà en marche", ("verify", False): "les Répétitions sont déjà à l'arrêt",
    ("improve", True): "l'auto-amélioration est déjà en marche", ("improve", False): "l'auto-amélioration est déjà à l'arrêt",
    ("vpn", True): "l'accès distant est déjà ouvert", ("vpn", False): "l'accès distant est déjà coupé",
}


@dataclass(frozen=True)
class ExtensionFlags:
    """What the extensions of modules.json declare: `flag_of` gesture name → flag, `files` flag → path (under operating/), `off_text` name →
    the first words of the flag, `already` (name, on) → the sentence of a gesture already made. The core's tables win over these."""
    flag_of: dict[str, str]
    files: dict[str, str]
    off_text: dict[str, str]
    already: dict[tuple[str, bool], str]


NO_EXTENSIONS = ExtensionFlags({}, {}, {}, {})


def extension_flags(modules: list) -> ExtensionFlags:
    """The gestures the extensions declare: a module whose `contract.turn` is `flag:<FLAG>` has a gesture named by its `switch`, else by
    `messages.name`, else by its id; the flag is operating/<FLAG>. `messages` {off, already_on, already_off} words it (neutral sentences
    when absent). A name the core already has (FLAG_OF), and a module without a flag turn, add nothing. Pure."""
    flag_of: dict[str, str] = {}
    files: dict[str, str] = {}
    off_text: dict[str, str] = {}
    already: dict[tuple[str, bool], str] = {}
    for m in modules:
        if not isinstance(m, dict) or not isinstance(m.get("id"), str):
            continue
        contract = m.get("contract")
        turn = contract.get("turn") if isinstance(contract, dict) else None
        if not (isinstance(turn, str) and turn.startswith("flag:") and turn[5:].strip()):
            continue
        msgs = m.get("messages") if isinstance(m.get("messages"), dict) else {}
        name = m["switch"] if isinstance(m.get("switch"), str) else msgs["name"] if isinstance(msgs.get("name"), str) else m["id"]
        flag = turn[5:].strip()
        if name in FLAG_OF or name in flag_of:
            continue
        flag_of[name] = flag
        if flag not in EXTRA_FILES and flag not in FLAG_OF.values():
            files[flag] = f"operating/{flag}"
        off_text[name] = str(msgs.get("off") or f"{name} off by Director via console")
        already[(name, True)] = str(msgs.get("already_on") or f"{name} est déjà allumé")
        already[(name, False)] = str(msgs.get("already_off") or f"{name} est déjà coupé")
    return ExtensionFlags(flag_of, files, off_text, already)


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


def transition(name: str, on: bool, *, running: bool, hardstop: bool, ext: ExtensionFlags = NO_EXTENSIONS) -> Transition:
    """`running`: the thing works (its flag is absent); `hardstop`: the quota's hard stop is held. A gesture already made does
    nothing (the v1 would rewrite the flag and its time) — except « Reprendre », which has an effect while the hard stop lasts."""
    if name not in FLAG_OF and name not in ext.flag_of:
        raise ValueError(f"unknown switch: {name}")
    if running == on and not (name == "pause" and on and hardstop):
        return Transition(name, on, already=ALREADY.get((name, on)) or ext.already[(name, on)])
    return Transition(name, on, lift_hardstop=name == "pause" and on, wake_tick=name == "pause" and on,
                      kick_verify=name == "verify" and on)


def off_line(name: str, at: datetime, ext: ExtensionFlags = NO_EXTENSIONS) -> str:
    """The flag's content when `name` is cut at `at` (an aware datetime): the v1's line and the time in Paris."""
    return f"{OFF_TEXT.get(name) or ext.off_text[name]} {at.astimezone(PARIS).isoformat(timespec='seconds')}\n"


def halt_reason(*, pause: bool, hardstop: bool) -> str | None:
    """« en pause » or « arrêt de quota » (the v1 page's halt()), else None."""
    return "en pause" if pause else "arrêt de quota" if hardstop else None


def halted_text(why: str) -> str:
    return f"La Guildery est à l'arrêt ({why}) : reprends d'abord"
