"""_tick_quota — steps 3 and 4 of the heartbeat: what stops a pass, and the weekly pace (private to `heartbeat`).

  pause   3   the kill-switch (operating/PAUSE) and the weekly quota's hard stop (runtime/quota.hardstop): both stay until
              the Director resumes (console « Reprendre », Discord RESUME)
  build   3'  the factory switch (operating/NO_BUILD): the steps that follow run, but no release-step scan, no drive mail
  quota   4   the weekly pacing on the real quota (`Ledger.usage`): ≥ WEEKLY_HARD_PCT writes runtime/quota.hardstop and
              stops; the 5-hour window over its hold threshold holds; a quota unknown (no reading, or one over an hour
              old) starts nothing autonomous, one notice an hour, and only what QUOTA_UNKNOWN_ALLOW admits goes on (the
              conversation turns)

A step that ends the pass returns True after writing the factory view (runtime/drive/state.json: what this tick decided and
why, so that the console never has to guess from tick.log why nothing moves).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from guildery.service._tick_pass import Pass, Ports


def drive_state(p: Pass, x: Ports, decision: str, reason: str, drive: str = "", *, pace: str = "", rc: int | None = None) -> None:
    """runtime/drive/state.json, the factory view (bin/tick's `drive_state`; a dry run prints the call)."""
    if p.dry:
        return p.act("drive_state", decision, reason, *([drive] if drive else []))
    d = p.runtime / "drive"
    g = p.settings.get
    last = p.mtime(d / "drive.last") or 0
    check = p.mtime(d / "drive.check")
    check = last if check is None else check
    every = int(p.settings.number("DRIVE_EVERY_MIN"))

    def date(epoch: int) -> str:
        return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    mailbox = p.mailboxes / "governor"
    state = {
        "at": p.iso(), "decision": decision, "reason": reason, "drive": drive, "pace": pace, "pace_rc": rc,
        "workers": len(x.sessions.list(settle=False, status="running", workers=True)),
        "cap": int(p.settings.number("DRIVE_MAX_WORKERS")),
        "mail": sum(1 for f in mailbox.glob("*.md") if f.is_file()) if mailbox.is_dir() else 0,
        "drive_every_min": every, "last_drive": date(last) if last > 0 else None,
        "next_drive": date(check + every * 60) if check > 0 else None,
        "budget": {"week": {"mode": g("BUDGET_WEEK") or "normal", "until": g("BUDGET_WEEK_UNTIL")},
                   "five_hour": {"mode": g("BUDGET_5H") or "normal", "until": g("BUDGET_5H_UNTIL")}},
    }
    p.store.write(d / "state.json", json.dumps(state, indent=2, ensure_ascii=False) + "\n")


def pause(p: Pass, x: Ports) -> bool:
    pause_file = Path(p.settings.get("PAUSE_FILE") or p.home / "operating/PAUSE")
    hardstop = Path(p.settings.get("HARDSTOP_FILE") or p.runtime / "quota.hardstop")
    if pause_file.exists():
        p.step("3 pause: operating/PAUSE present")
        p.log("paused")
        drive_state(p, x, "paused", p.head(pause_file))
        return True
    if hardstop.exists():
        p.step("3 pause: runtime/quota.hardstop present")
        p.log("stopped: quota hard-stop")
        drive_state(p, x, "hard-stop", p.head(hardstop))
        return True
    p.step("3 pause: no operating/PAUSE")
    return False


def build(p: Pass, x: Ports) -> None:
    if (p.home / "operating/NO_BUILD").exists():
        p.export(no_build=1)
        return p.step("3' build: operating/NO_BUILD present (no release-step scan, no drive mail)")
    p.step("3' build: no operating/NO_BUILD")


def quota(p: Pass, x: Ports) -> bool:
    r = x.usage()
    pace = r.summary if r.data is not None else "quota unknown (no credentials or endpoint unreachable)"
    # One line: a failed fetch's curl error stays beside the summary on the snapshot's first line (2026-10-29-d1).
    pace = pace.replace("\n", " · ")
    rc = r.rc
    x.state["rc"] = rc
    p.export(pace=pace, rc=rc)
    p.step(f"4 quota: usage check rc={rc} ({pace})")
    hard_pct = p.settings.get("WEEKLY_HARD_PCT")
    if rc == 3:
        p.write(Path(p.settings.get("HARDSTOP_FILE") or p.runtime / "quota.hardstop"), f"quota hard-stop: {pace}\n")
        _notify(p, x, f"⛔ Guildery stopped — weekly quota ≥ {hard_pct}%: nothing starts until you resume "
                      f"(console « Reprendre », or RESUME). {pace}", "hard-stop: notify failed")
        p.log(f"hard-stop {pace}")
        drive_state(p, x, "hard-stop", f"weekly quota ≥ {hard_pct}%", pace=pace, rc=rc)
        return True
    if rc == 2:
        p.log(f"hold: 5h window over its hold threshold ({pace})")
        drive_state(p, x, "hold", "5-hour window over its hold threshold: no new session until it rolls", pace=pace, rc=rc)
        return True
    if rc == 4:
        allow = p.settings.get("QUOTA_UNKNOWN_ALLOW")
        p.log(f"quota unknown: no autonomous start ({pace})")
        drive_state(p, x, "quota-unknown",
                    "quota unknown (bin/usage check rc=4): nothing starts until a reading comes back"
                    + (f"; allowed: {allow}" if allow else ""), pace=pace, rc=rc)
        stamp = p.runtime / "drive" / "quota-unknown.notified"
        seen = p.mtime(stamp)
        if seen is None or p.tick_at - seen >= 3600:
            p.touch(stamp, p.tick_at)
            _notify(p, x, f"⏸ Guildery à l'arrêt — quota inconnu (bin/usage check rc=4) : rien ne démarre tant qu'un relevé ne "
                          f"revient pas. {pace}", "quota unknown: notify failed")
        if not allow:
            p.step("4 quota-unknown: QUOTA_UNKNOWN_ALLOW empty: stop")
            return True
        p.step(f"4 quota-unknown: QUOTA_UNKNOWN_ALLOW={allow}: conversation turns only")
        p.export(quota_unknown=1)
    return False


def _notify(p: Pass, x: Ports, text: str, failed: str) -> None:
    if p.dry:
        return p.act(p.bin / "notify", text)
    try:
        ok = x.notify(text)
    except Exception:
        ok = False
    if not ok:
        p.log(failed)
