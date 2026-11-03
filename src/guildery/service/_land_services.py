"""The real service manager of a landing: the units of this machine (service.units), one command per call."""
from __future__ import annotations

from guildery.service.units import NoManager, Units


class UnitsServices:
    def is_active(self, unit: str) -> bool:
        try:
            u = Units.open()
        except NoManager:
            return False
        u.quiet = True
        return u.state(unit).code == 0

    def restart(self, unit: str) -> None:
        try:
            Units.open().restart(unit)
        except NoManager:
            pass
