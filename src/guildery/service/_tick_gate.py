"""_tick_gate — step 6 of the heartbeat: does agent mail wait for the governor's ops run? (private to `heartbeat`).

The Director's messages are conversation turns (step 4b); both are the `governor` role: the ops run waits for no governor
session at all, and no turn starts while it runs. A turn may have ended during steps 5: the Director goes first (`dispatch-again`).

  gate  6   no agent mail: idle (the pass ends, drive_state says why). A governor run going: busy. A launch outage (proposal
            2026-10-31-d7: omp dies at launch, the governor's last 3 sessions failed in ≤ 10 s with one error; bin/lib/launch_watch.py
            reads it from the records): the wake waits for the next try (5, 10, then 15 min after the last death) and the Director
            gets one notice per outage (stamp runtime/drive/launch-outage.notified, again after 6 h). Else the ops run starts,
            blank: the clock, the main chat so far and the mail are its prompt (runtime/governor.prompt.md), the model of
            operating/model-policy.json's `governor-ops` (proposal 2026-10-19-d1), else the Director's default for the governor
            (console), but ahead of pace (1) → scout; the effort his default, if any.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from guildery.service._tick_pass import Pass, Ports
from guildery.service._tick_quota import drive_state

PARIS = ZoneInfo("Europe/Paris")


def _doc(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def _hm(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, PARIS).strftime("%H:%M")


def gate(p: Pass, x: Ports) -> bool:
    """True when the pass ends here."""
    pace, rc, note = p.var("pace"), p.var("rc"), p.var("drive_note")
    mailbox = p.mailboxes / "governor"
    mail = sum(1 for f in mailbox.glob("*.md") if f.is_file()) if mailbox.is_dir() else 0
    running = sum(1 for s in x.sessions.list(settle=False, status="running") if s.role == "governor")
    p.step(f"6 gate: {mail} agent mail for the governor, {running} governor run")
    reason = f"mail={mail}" if mail > 0 else ""
    if not reason:
        p.log(f"idle ({pace})")
        if p.var("no_build"):
            drive_state(p, x, "build-off", "chantiers off (operating/NO_BUILD): no chantier starts", note, pace=pace, rc=_rc(rc))
        else:
            drive_state(p, x, "idle", "no agent mail for the governor", note, pace=pace, rc=_rc(rc))
        return True
    if running > 0:
        p.log(f"busy: governor running ({reason})")
        drive_state(p, x, "busy", f"governor already running ({reason})", note, pace=pace, rc=_rc(rc))
        return True
    stamp = p.runtime / "drive" / "launch-outage.notified"
    _, out, err = x.child([sys.executable, str(p.code / "bin/lib/launch_watch.py"), "--role", "governor", "--now", str(p.tick_at)])
    if err:
        p.append_log(err)
    lo = out.strip()
    info = json.loads(lo) if lo else None
    if info and p.tick_at < int(info["next_try"]):
        n, since, nxt = info["deaths"], _hm(int(info["since"])), _hm(int(info["next_try"]))
        p.step(f"6 launch-outage: governor, {n} launch deaths since {since} ({info['error']}), next try {nxt} Paris")
        p.log(f"launch outage: {info['error']}, {n} governor launch deaths since {since}, next try {nxt} ({reason})")
        seen = p.mtime(stamp)
        if seen is None or p.tick_at - seen >= 21600:
            p.touch(stamp, p.tick_at)
            touched = ", ".join(f"{t['role']} ×{t['deaths']}" for t in info.get("touched") or [])
            text = (f"⏸ Guildery : omp ne démarre plus — {info['error']} {info.get('help', '')} · {n} démarrages du gouverneur morts au "
                    f"lancement depuis {since} ; rôles touchés : {touched} ; prochain réveil ops à {nxt} (Paris).")
            if p.dry:
                p.act(p.bin / "notify", text)
            elif not x.notify(text):
                p.log("launch outage: notify failed")
        drive_state(p, x, "launch-outage", f"{info['error']} : {n} morts depuis {since}, prochain essai {nxt}", note, pace=pace, rc=_rc(rc))
        return True
    if not info and stamp.exists():
        p.remove(stamp)
        p.log("launch outage over")
    # Agent mail only: the model of governor-ops, else the Director's default for the governor, but ahead of pace → scout.
    model = ((_doc(p.home / "operating/model-policy.json") or {}).get("governor-ops") or {}).get("model") or ""
    defaults = (_doc(Path(p.settings.get("DEPT_DEFAULTS"))) or {}).get("governor") or {}
    if not model:
        model = defaults.get("model") or "default"
    effort = defaults.get("effort") or ""
    if rc == "1":
        model = "scout"
    prompt = p.runtime / "governor.prompt.md"
    if p.dry:
        p.act("governor_prompt")
    else:
        _prompt(p, x, prompt)
    snapshot = p.runtime / "governor.pending"
    names = sorted(f.name for f in mailbox.glob("*.md") if f.is_file()) if mailbox.is_dir() else []
    p.write(snapshot, "".join(f"{n}\n" for n in names))
    argv = ["spawn", "governor", "--dept", "governor", "--force", "--model", model, *(["--effort", effort] if effort else []),
            "--prompt-file", str(prompt)]
    sid = ""
    if p.dry:
        p.act(p.bin / "guildery", *argv)
    else:
        code, sid, err = x.child([str(p.bin / "guildery"), *argv])
        if err:
            p.append_log(err)
        sid = sid.rstrip("\n")
        if code:
            p.log(f"wake governor failed rc={code} ({reason})")
            return True
    p.log(f"wake governor {sid} ({reason}) model={model} ({pace})")
    drive_state(p, x, "wake", f"governor woken ({reason}, model {model})", note, pace=pace, rc=_rc(rc))
    return True


def _rc(rc: str):
    return int(rc) if rc.isdigit() else None


def _prompt(p: Pass, x: Ports, path: Path) -> None:
    g = p.settings.get
    instance = Path(g("INSTANCE_DIR") or p.home)
    mine = instance / "operating/prompts/governor.md"
    persona = mine if mine.is_file() else p.home / "operating/prompts/governor.md"
    now = p.clock()
    journals = sorted((p.home / "memory/journal").glob("*.md"))
    latest = str(journals[-1].relative_to(p.home)) if journals else ""
    cv = x.converse
    text = (persona.read_text(errors="replace")
            + f"\n## Now\n{now.astimezone(timezone.utc).strftime('%F %H:%M')} UTC · {now.astimezone(PARIS).strftime('%a %F %H:%M')} Paris\n"
            + f"- Release branch: `{g('RELEASE_BRANCH')}` · product repo: `{g('INKLYNE_REPO')}` (`gh -R {g('INKLYNE_REPO')} …`), checkout `{g('INKLYNE_DIR')}`\n"
            + f"- Latest journal: `{latest}`\n"
            + "\n## Main chat so far (oldest first, already answered)\n\n"
            + cv.history(cv.current("dept-governor"), last=12)
            + "\n## Agent mail to handle (ops run)\n\n"
            + cv.pending())
    path.write_text(text)
