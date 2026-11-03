"""switches: what the flag files say, read in one place.

A switch is a flag file (domain/limits.FLAG_FILES: PAUSE, HARDSTOP, NO_BUILD, NO_IMPROVE, DISCORD_OFF,
REMOTE_HOLD). Every caller used to redo the existence test, the guildery.conf path override (PAUSE_FILE,
HARDSTOP_FILE), the motif (the file's first non-empty line) and the refusal text. They ask here instead:

  on(flag) -> bool                 the file exists
  held(flag) -> Held | None        None when absent; else the motif and the file's mtime
  refusal(flag) -> str             the line a caller logs or answers while the flag holds, "" when it does not
  path(flag) -> Path               where the flag lives (the override applied), for the one who writes or reads it whole
  flags() -> {name: motif}         every flag present: the `flags` of a limits.Snapshot

The refusal text is domain/limits.flag_refusal's: one rule, not a copy. Files are read from the disk of `home`
(a temporary folder is the fake in a test).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from guildery.domain import limits

_OVERRIDES = {"PAUSE": "PAUSE_FILE", "HARDSTOP": "HARDSTOP_FILE"}   # guildery.conf keys that move a flag file


@dataclass(frozen=True)
class Held:
    """A flag that holds: `motif` is the file's first non-empty line ("" when empty), `since` its mtime (epoch s)."""
    motif: str
    since: float


class Switches:
    def __init__(self, home: Path | str, settings=None, runtime: Path | str | None = None):
        self._home = Path(home)
        self._settings = settings
        self._runtime = Path(runtime) if runtime is not None else None

    def path(self, flag: str) -> Path:
        key = _OVERRIDES.get(flag)
        over = self._settings.get(key) if key and self._settings is not None else None
        if over:
            return Path(over)
        if flag == "HARDSTOP" and self._runtime is not None:
            return self._runtime / "quota.hardstop"
        return self._home / limits.FLAG_FILES[flag]

    def on(self, flag: str) -> bool:
        return self.path(flag).exists()

    def held(self, flag: str) -> Optional[Held]:
        p = self.path(flag)
        try:
            since = p.stat().st_mtime
        except OSError:
            return None
        try:
            motif = _first_line(p.read_text(errors="replace"))
        except OSError:
            motif = ""
        return Held(motif, since)

    def refusal(self, flag: str) -> str:
        h = self.held(flag)
        return limits.flag_refusal(flag, h.motif).reason if h is not None else ""

    def flags(self) -> dict[str, str]:
        out = {}
        for name in limits.FLAG_FILES:
            h = self.held(name)
            if h is not None:
                out[name] = h.motif
        return out


def _first_line(text: str) -> str:
    return next((l.strip() for l in text.splitlines() if l.strip()), "")
