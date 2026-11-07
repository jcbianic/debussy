"""_tick_escalate — who hears the tick's escalations about an orchestrated card (SUP-14, design § 4, § 11; private to the
heartbeat's steps `_tick_cards` and `_tick_land`).

    escalate(p, x, kind, key, cid, mail) -> "governor" | the Board Master's role (boardmaster, boardmaster-<board>)
    sweep(p, x, now) -> int     the pending escalations of every Board Master's inbox forwarded to the governor this pass
    hand_over(p, names, bm) -> int  the escalations among `names` (a stopped wake of `bm`) forwarded to the governor at once

`kind`: card-blocked, card-capped, card-budget (`from: cards`) or land (`from: land`, an orchestrated card with no run of
card-<id>); `key` the governor mail's slug; `mail` the governor's mail as it is written today. The route is
guildery.domain.escalation.route on SUP_BM, SUP_BM_ACTS, runtime/supervision/<bm>-down.json, operating/PAUSE and the
supervision port, `bm` being the Board Master of the card's board (journal context: none is self, boardmaster; inklyne,
boardmaster-inklyne; a board with no Board Master, the governor): the governor gets `mail` in runtime/mailboxes/governor/ as
before (p.post); the Board Master gets one message in runtime/supervision/inbox/<bm>/ (Supervision.post, sender cards or land, as_bm's body), which wakes it at
once. One place, never both. A dry run writes nothing (`act: post boardmaster <key>`).

sweep, each cards pass (before its « no orchestrated card » return: the supervise step is skipped then): every file of each
Board Master's inbox that from_bm reads as an escalation (from cards or land; a task-master's or the Director's message is
never touched) is forwarded when escalation.forward_due says so: the route went back to the governor (SUP_BM or its acts off,
down, PAUSE), or it is SUP_BM_ESCALATE_MIN (30) minutes old, unless the Board Master's last wake (wakes/<bm>.json) listed
it and is running or ended done (consumed: Supervision.settle moves it to done/). A wake that ends done consumes it; one that
ends stopped hands it to the governor: hand_over, called by a Board Master's liveness before Supervision.settle, forwards
the escalations that wake listed at once (the Director stopped it: nobody acted on them), settle moves only the rest.
Forwarded: the governor's mail as it was plus a `forwarded: boardmaster` line, posted first, then the file moved to
inbox/<bm>/forwarded/: a crash between the two may say it twice, never lose it.
"""
from __future__ import annotations

from datetime import datetime

from guildery.domain import escalation, moment, supervise_caps
from guildery.service._tick_pass import Pass, Ports

DOWN = "runtime/supervision/{}-down.json"
INBOX = "runtime/supervision/inbox/{}"
WAKE = "runtime/supervision/wakes/{}.json"


def route_now(p: Pass, x: Ports, kind: str, bm: str, orchestrated: bool = True) -> str:
    """Where an escalation of `kind` for the Board Master `bm` goes at this pass."""
    return escalation.route(kind, orchestrated, p.settings.get("SUP_BM") or "off", p.settings.get("SUP_BM_ACTS") or "off",
                            (p.home / DOWN.format(bm)).exists(), p.switches.on("PAUSE"), x.supervision is not None)


def escalate(p: Pass, x: Ports, kind: str, key: str, cid: str, mail: str) -> str:
    """`mail` for the governor, or its escalation in the inbox of the Board Master of the card's board: the route taken."""
    j = x.cards.journals().get(cid)
    board = (j.context if j else "") or "self"
    bm = supervise_caps.bm_of(board)
    if board not in supervise_caps.BM_BOARDS or route_now(p, x, kind, bm) == "governor":
        p.post("governor", key, mail)
        return "governor"
    if p.dry:   # Supervision.post knows no dry run
        p.act("post", bm, key)
        return bm
    x.supervision.post(bm, escalation.as_bm(kind, key, cid, mail), sender="land" if kind == "land" else "cards")
    return bm


def sweep(p: Pass, x: Ports, now: datetime) -> int:
    """The pending escalations of the Board Masters' inboxes that are due, forwarded to the governor (the module's doc)."""
    n = 0
    for bm in map(supervise_caps.bm_of, supervise_caps.BM_BOARDS):
        folder = p.home / INBOX.format(bm)
        if p.dry or not folder.is_dir():
            continue
        seen = _seen(p, x, bm)
        min_s = p.settings.number("SUP_BM_ESCALATE_MIN", 30) * 60
        for f in sorted(folder.glob("*.md")):
            try:
                e = escalation.from_bm(f.read_text(errors="replace"))
            except OSError:
                continue
            if e is None:
                continue
            at = moment.parse(e.at)
            age = (now - at).total_seconds() if at is not None else now.timestamp() - (p.mtime(f) or now.timestamp())
            if not escalation.forward_due(age, f.name in seen, route_now(p, x, e.kind, bm), min_s):
                continue
            _forward(p, f, e, bm)
            n += 1
    return n


def hand_over(p: Pass, names, bm: str) -> int:
    """The escalations among the inbox files `names` (a stopped wake of `bm`'s list), forwarded to the governor now; the others left."""
    folder = p.home / INBOX.format(bm)
    if p.dry:
        return 0
    n = 0
    for name in names:
        f = folder / str(name)
        if f.name != name or not f.is_file():
            continue
        try:
            e = escalation.from_bm(f.read_text(errors="replace"))
        except OSError:
            continue
        if e is not None:
            _forward(p, f, e, bm)
            n += 1
    return n


def _forward(p: Pass, f, e, bm: str) -> None:
    p.post("governor", e.key, escalation.forwarded(e.mail))   # first: a crash before the move says it twice, never loses it
    p.move(f, f.parent / "forwarded")
    p.log(f"cards: {e.cid} {e.kind}, forwarded from the {bm} to the governor")


def _seen(p: Pass, x: Ports, bm: str) -> set[str]:
    """The inbox files the Board Master `bm`'s last wake listed, while that run goes or once it ended done (consumed)."""
    doc = p.store.read(p.home / WAKE.format(bm))
    run = doc.get("run") if isinstance(doc, dict) else None
    names = doc.get("inbox") if isinstance(doc, dict) else None
    if not isinstance(run, str) or not isinstance(names, list):
        return set()
    rec = next((s for s in x.sessions.list(settle=False) if s.id == run), None)
    if rec is None or not (rec.running or rec.status == "done"):
        return set()
    return {str(n) for n in names}
