"""GET /api/host : la machine, échantillonnée à la demande (contract/host.ts). Rien n'est écrit.

Les mesures viennent du port `Host` du paquet guildery (Systemd sous Linux, Launchd sous macOS) ; le pool de sessions de
guildery.conf (POOL_MAX, dont IMPROVE_MAX réservés à improve-*) vient de `Settings`, jamais deviné.
"""
from __future__ import annotations

from datetime import datetime, timezone

from guildery.repository import host as host_port

from . import conf
from .paths import state_home
from .models import HostCpu, HostMem, HostSessions, HostView

GIB = 1024 ** 3


def sessions_view(running: int) -> HostSessions:
    """Le pool de Guildery (guildery.conf : POOL_MAX, dont IMPROVE_MAX réservés à improve-*), jamais deviné."""
    s = conf.settings()   # le guildery.conf du code, évalué pour l'état (operating/workers.json, budget.json)
    pool, reserved = int(s.get("POOL_MAX")), int(s.get("IMPROVE_MAX"))
    return HostSessions(running=running, shared=pool - reserved, reserved=reserved, max=pool)


_hosts: dict = {}   # un Host par état lu : il garde l'échantillon CPU précédent


def machine():
    """Le Host de cette machine pour l'état lu (systemd ou launchd), gardé : le même que celui de `host_view`."""
    home = state_home()
    return _hosts.setdefault(home, host_port.for_platform(home))


def host_view(running: int) -> HostView:
    m = machine().metrics()
    return HostView(
        at=datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        name=m.name, os=m.os, cores=m.cores,
        cpu=HostCpu(percent=m.cpu_percent, load=m.load),
        mem=HostMem(usedGb=round((m.mem_total - m.mem_available) / GIB, 1), totalGb=round(m.mem_total / GIB, 1),
                    swapGb=round((m.swap_total - m.swap_free) / GIB, 1) if m.swap_total is not None else None),
        diskFreeGb=round(m.disk_free / GIB, 1) if m.disk_free is not None else None,
        sessions=sessions_view(running),
    )
