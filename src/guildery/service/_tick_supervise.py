"""_tick_supervise — the supervision of the orchestrated cards (step 3''' supervise, right after `cards`; private to `heartbeat`).

SUP-2 (design § 12): each pass classifies every live orchestrated card (Supervision.scan) and keeps its episodes. Skipped
under --followup, while operating/NO_IMPROVE exists and while operating/PAUSE does.
"""
from __future__ import annotations

from guildery.service._tick_pass import Pass, Ports

STEP = "3''' supervise"


def supervise(p: Pass, x: Ports) -> None:
    if p.followup:
        return p.step(f"{STEP}: skipped (--followup)")
    if p.switches.on("NO_IMPROVE"):
        return p.step(f"{STEP}: skipped (operating/NO_IMPROVE)")
    if p.switches.on("PAUSE"):
        return p.step(f"{STEP}: skipped (operating/PAUSE)")
    scans = x.supervision.scan() if x.supervision is not None else []
    if not scans:
        return p.step(f"{STEP}: no orchestrated card")
    p.step(f"{STEP}: {len(scans)} orchestrated card(s)")
