"""_tick_escalate — who hears the tick's escalations about an orchestrated card (SUP-14, design § 4, § 11; private to the
heartbeat's steps `_tick_cards` and `_tick_land`).

    escalate(p, x, kind, key, cid, mail) -> "governor" | "boardmaster"

`kind`: card-blocked, card-capped, card-budget (`from: cards`) or land (`from: land`, an orchestrated card with no run of
card-<id>); `key` the governor mail's slug; `mail` the governor's mail as it is written today. The route is
guildery.domain.escalation.route on SUP_BM, SUP_BM_ACTS, runtime/supervision/boardmaster-down.json, operating/PAUSE and the
supervision port: the governor gets `mail` in runtime/mailboxes/governor/ as before (p.post); the Board Master gets one
message in runtime/supervision/inbox/boardmaster/ (Supervision.post, sender cards or land, as_bm's body), which wakes it at
once. One place, never both. A dry run writes nothing (`act: post boardmaster <key>`).
"""
from __future__ import annotations

from guildery.domain import escalation
from guildery.service._tick_pass import Pass, Ports

BM = "boardmaster"
DOWN = "runtime/supervision/boardmaster-down.json"


def route_now(p: Pass, x: Ports, kind: str, orchestrated: bool = True) -> str:
    """Where an escalation of `kind` goes at this pass."""
    return escalation.route(kind, orchestrated, p.settings.get("SUP_BM") or "off", p.settings.get("SUP_BM_ACTS") or "off",
                            (p.home / DOWN).exists(), p.switches.on("PAUSE"), x.supervision is not None)


def escalate(p: Pass, x: Ports, kind: str, key: str, cid: str, mail: str) -> str:
    """`mail` for the governor, or its escalation in the Board Master's inbox: the route taken."""
    to = route_now(p, x, kind)
    if to != BM:
        p.post("governor", key, mail)
        return "governor"
    if p.dry:   # Supervision.post knows no dry run
        p.act("post", BM, key)
        return BM
    x.supervision.post(BM, escalation.as_bm(kind, key, cid, mail), sender="land" if kind == "land" else "cards")
    return BM
