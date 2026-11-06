"""extension: the common contract of an extension (domain, pure, stdlib only), declared as the `contract` key of its
operating/modules.json entry.
Six verbs: install, uninstall, turn (allumer/couper), configure, diagnose, status. Each is null (« sans objet ») or
"<how>:<what>". The hows: flag = a flag file of operating/, conf = guildery.conf keys, command = a bin/ command,
file = a state file the extension writes. `faults(module)` lists what a module's contract gets wrong; [] is a sound one.
`state(module, off=, flags=, ...)` is the one state shown for any extension; two off levels, « non activée » (its `switch` is in
MODULES_OFF, only guildery.conf lights it) wins over « coupée » (the flag of its `turn` verb is set, the console lights it).
"""
from __future__ import annotations

VERBS = ("install", "uninstall", "turn", "configure", "diagnose", "status")
HOWS = ("flag", "conf", "command", "file")


def faults(module: dict) -> list[str]:
    """What the contract of `module` gets wrong, one line each."""
    contract = module.get("contract")
    if not isinstance(contract, dict):
        return ["contract: absent"]
    out = [f"contract: verb {v} is missing" for v in VERBS if v not in contract]
    for verb, value in contract.items():
        if verb not in VERBS:
            out.append(f"contract: verb {verb} is unknown")
        elif value is None:
            continue
        else:
            how, _, what = str(value).partition(":")
            if how not in HOWS:
                out.append(f"contract: {verb} has an unknown way {how}")
            elif not what.strip():
                out.append(f"contract: {verb} says how but not what")
    return out


def state(module: dict, *, off: set[str], flags: set[str], installed: bool | None = None, diagnosis: list[str] | None = None) -> dict:
    """The facts a caller read (`off` MODULES_OFF words, `flags` flag names set, `installed` (default: the module has files), `diagnosis` = faults found, None = not run) in, one state out."""
    contract = module.get("contract")
    if installed is None:
        installed = bool(module.get("files"))
    turn = str((contract or {}).get("turn") or "")
    cut = "conf" if module.get("switch") in off else "flag" if turn.startswith("flag:") and turn[5:].strip() in flags else None
    return {"declared": isinstance(contract, dict), "installed": installed, "on": installed and cut is None, "cut": cut,
            "health": None if diagnosis is None else diagnosis or "ok"}
