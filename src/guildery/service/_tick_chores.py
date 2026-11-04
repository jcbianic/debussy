"""_tick_chores — the steps between the kill-switch and the drive that need no agent (private to `heartbeat`).

  instance-prs  3'  bin/instance-prs every INSTANCE_PRS_EVERY_MIN minutes (30 s slack, like the drive), regular ticks only;
                    after the kill-switch (a new PR is a message that wakes AIOps); skipped while operating/NO_IMPROVE exists,
                    its stamp left alone so the pass is due the moment the directive is lifted
  framing       3'' an idea AIOps left unanswered (no session of his on it for FRAMING_GRACE_S) is re-sent to him, at most
                    FRAMING_AUTO_TRIES times; a Go no session works on (GO_GRACE_S) is nudged to the maestro, at most GO_AUTO_TRIES
                    times, a production-context card only once operating/NO_BUILD is lifted (ProposalFlow.advance, auto); the
                    console's « play » does the same by hand, uncapped
  release-merge 3'  each approve waiting in the governor's box (`verdict: approve` + `pr:`) goes to the release merge first
                    (proposal 2026-10-08-d15): merged, one reply in its thread and the message to processed/; refused or
                    error, it stays for the governor's turn, one try per message (runtime/release-merge.tried)
  publish       3'  a release merged into main gets its images, its tag and its GitHub release as a draft by script
                    (`bin/publish scan`, in the background); what it refused or failed and the governor was not told is one
                    mail, `[@publish] publication <x.y.z> : …`. Module `publish`
  follow        4c  after the turns: a quota unknown stops here; a --followup goes on to a full tick only if agent mail
                    arrived while the governor ran (runtime/governor.pending is the mail it was woken for)
  sweep         5   bin/sweep: the stalled work of the open PRs becomes mail (dedup'd per trigger)
  disk          5   under DISK_WARN_GIB free GiB on /, one `from: disk` mail to the governor per 24 h (nothing is purged here)
  brief         5a  bin/brief scan: a reader session for each new open ask (the Director's decision cards)
"""
from __future__ import annotations

import json
import os
import re
from datetime import timezone
from pathlib import Path

from guildery.service._tick_pass import Pass, Ports, frontmatter


def _lines(path: Path) -> list[str]:
    try:
        return path.read_text(errors="replace").split("\n")
    except OSError:
        return []


def _body(path: Path) -> str:
    """bin/tick's `body`: the message without its frontmatter."""
    out, fm = [], False
    for i, line in enumerate(_lines(path)[:-1] if _lines(path)[-1:] == [""] else _lines(path)):
        if i == 0 and re.fullmatch(r"---[ \t]*", line):
            fm = True
        elif fm and re.fullmatch(r"---[ \t]*", line):
            fm = False
        elif not fm:
            out.append(line)
    return "\n".join(out)


def instance_prs(p: Pass, x: Ports) -> None:
    if not p.module_on("instance-prs"):
        p.step("3' instance-prs: module off")
        return p.log("no instance-prs: module off (MODULES_OFF)")   # the fork model is on ice (operating/ice.md)
    stamp = p.runtime / "instance-prs.last"
    every = int(p.settings.number("INSTANCE_PRS_EVERY_MIN"))
    seen = p.mtime(stamp)
    if p.followup:
        return p.step("3' instance-prs: skipped (--followup)")
    if p.switches.on("NO_IMPROVE"):
        return p.step("3' instance-prs: skipped (operating/NO_IMPROVE)")
    if seen is None or p.tick_at - seen >= every * 60 - 30:
        p.step(f"3' instance-prs: due (every {every} min)")
        p.touch(stamp, p.tick_at)
        if p.dry:
            return p.act(p.bin / "instance-prs")
        try:
            r = x.instance_prs()
            if r.out:
                p.out.write(r.out)
            if r.err:
                p.append_log(r.err)
        except Exception as e:
            p.log(f"instance-prs failed rc=1 ({e})")
    else:
        p.step(f"3' instance-prs: next pass within {every} min")


def framing(p: Pass, x: Ports) -> None:
    if p.followup:
        return p.step("3'' framing: skipped (--followup)")
    if p.dry:
        return p.step("3'' framing: stalled ideas re-sent to AIOps (not run under --dry-run)")
    sent = x.framing()
    p.step(f"3'' framing: {len(sent)} stalled card(s) restarted" if sent else "3'' framing: no stalled card")
    for pid in sent:
        p.log(f"framing: card {pid} restarted (idea re-sent to AIOps, or Go nudged to the maestro: no session on it)")


def release_merge(p: Pass, x: Ports) -> None:
    box = p.inbox / "to-governor"
    tried, taken = p.runtime / "release-merge.tried", p.runtime / "to-governor.spawned"
    tried_names, taken_paths = set(_lines(tried)), set(_lines(taken))
    todo: list[Path] = []
    keep: list[str] = []
    for f in sorted(box.glob("*.md")):
        meta = frontmatter(f)
        if meta.get("verdict") != "approve" or not re.fullmatch(r"[0-9]+", meta.get("pr", "")):
            continue
        if f.name in tried_names:
            keep.append(f.name)
            continue
        if any(line.startswith("Note : ") for line in _body(f).split("\n")):
            continue
        if str(f) in taken_paths:
            continue
        todo.append(f)
    p.step(f"3' release-merge: {len(todo)} approve(s) for bin/release-merge, {len(keep)} refused already (the governor's)")
    for f in todo:
        meta = frontmatter(f)
        pr = meta["pr"]
        if p.dry:
            p.act(p.bin / "release-merge", pr)
            keep.append(f.name)
            continue
        try:
            r = x.merge(int(pr))
            status, base, sha, reasons, error = r.status, r.base, r.sha, r.reasons, r.error
        except Exception as e:
            status, base, sha, reasons, error = "error", "", "", (), str(e)
        if status == "error":
            code, last = 2, error or ""
        elif status == "refused":
            code, last = 1, f"refused #{pr} → {base}: " + "; ".join(reasons)
        else:
            code, last = 0, f"merged #{pr} → {base} ({sha[:8]})"
        if code == 0 and status not in ("holds",):
            ch = meta.get("channel", "")
            stamp = p.clock().astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S")
            p.write(p.outbox / f"{stamp}-release-merge-{pr}.md",
                    f"---\nfrom: governor\nthread: {meta.get('thread', '')}\nreply_to: {meta.get('message_id', '')}\nmodel: bin/release-merge\n"
                    + (f"channel: {ch}\n" if ch else "") + f"---\n#{pr} intégrée dans {base} ({sha[:8]}).\n")
            p.move(f, p.inbox / "processed")
            p.log(f"release-merge: #{pr} merged into {base} ({sha[:8]}), {f.name} processed")
        else:
            keep.append(f.name)
            p.log(f"release-merge: #{pr} left to the governor (exit {code}): {last}")
    if keep:
        p.write(tried, "".join(f"{n}\n" for n in keep))
    elif tried.exists():
        p.remove(tried)


def publish(p: Pass, x: Ports) -> None:
    if not p.module_on("publish"):
        p.step("3' publish: module off")
        return p.log("no publish: module off (MODULES_OFF)")
    p.step("3' publish: module on")
    d = p.runtime / "publish"
    for st in sorted(d.glob("*.json")):
        try:
            doc = json.loads(st.read_text())
            v, status, at = str(doc.get("version") or ""), str(doc.get("status") or ""), str(doc.get("at") or "")
        except (OSError, ValueError, AttributeError):
            continue
        if status not in ("refused", "failed"):
            continue
        told = d / f"{v}.told"
        if (told.read_text().rstrip("\n") if told.exists() else "") == at:
            continue
        text = (f"---\nfrom: publish\nrelease: {v}\nat: {p.iso()}\n---\n"
                f"[@publish] publication {doc.get('version')} : {doc.get('status')} sur {(doc.get('sha') or '')[:8]} : "
                f"{' ; '.join(str(r) for r in (doc.get('reasons') or []))}")
        tail = doc.get("tail") or []
        if tail:
            text += "\n\nFin du log (runtime/logs/publish.log) :\n```\n" + "\n".join(str(t) for t in tail) + "\n```"
        p.post("governor", f"publish-{v}", text + "\n")
        p.write(told, f"{at}\n")
        p.log(f"publish: {v} {status}, told to the governor")
    argv = ["nohup", str(p.bin / "publish"), "scan"]
    if p.dry:
        return p.act(*argv, "&")
    x.background(argv, p.logs / "publish.log")


def follow(p: Pass, x: Ports) -> bool:
    """4c. True when the pass ends here."""
    if p.var("quota_unknown"):
        p.step("4c quota-unknown: stop after the turns")
        return True
    if p.followup:
        mailbox = p.mailboxes / "governor"
        now = sorted(f.name for f in mailbox.glob("*.md") if f.is_file()) if mailbox.is_dir() else []
        known = set(_lines(p.runtime / "governor.pending"))
        if not [n for n in now if n not in known]:
            p.step("4c followup: no new agent mail: stop")
            return True
        p.step("4c followup: new agent mail: full tick")
        p.log("followup: new agent mail while the governor ran")
    return False


def sweep(p: Pass, x: Ports) -> None:
    p.step("5 sweep: always")
    if p.dry:
        return p.act(p.bin / "sweep")
    try:
        rc = x.sweep()
    except Exception as e:
        p.append_log(f"sweep: {e}")
        rc = 1
    if rc:
        p.log(f"sweep failed rc={rc}")


_DF = ["df", "-B1", "--output=avail", "/"]


def free_gib(x: Ports) -> str:
    """Whole GiB free on /, rounded down; "" when df does not say."""
    code, out = x.run(_DF, None)
    rows = out.strip().split("\n")
    if code or len(rows) < 2 or not rows[1].strip().isdigit():
        return ""
    return str(int(rows[1].strip()) // 1073741824)


def _human(size: str) -> float:
    m = re.fullmatch(r"([0-9.]+)([KMGTP]?)", size.strip())
    return float(m[1]) * 1024 ** ("KMGTP".index(m[2]) + 1 if m[2] else 0) if m else 0.0


def _fillers(x: Ports) -> str:
    """The fillers that sit on /, biggest first (du -sx). ~/.cache spelled out: guildery.conf points XDG_CACHE_HOME and the
    yarn/Playwright caches at GUILDERY_CACHE, while the Director's own installs still fill ~/.cache (ask 60046c8ef5)."""
    root = os.stat("/").st_dev
    out = []
    for d in ("~/.cache/yarn", "~/.cache/ms-playwright", "/tmp", "~/.local/share"):
        d = os.path.expanduser(d)
        try:
            if not (os.path.isdir(d) and os.stat(d).st_dev == root):
                continue
        except OSError:
            continue
        code, text = x.run(["du", "-sxh", d], None)
        if text.strip():
            out.append(text.strip().split("\n")[0])
    out.sort(key=lambda line: _human(line.split("\t")[0].split()[0]), reverse=True)
    return "\n".join("    " + line for line in out)


def disk(p: Pass, x: Ports) -> None:
    g = p.settings.get
    free, warn = free_gib(x), int(p.settings.number("DISK_WARN_GIB"))
    warned = p.runtime / "disk.warned"
    seen = p.mtime(warned)
    if not free:
        return p.step("5 disk: free GiB on / unknown (df)")
    if int(free) >= warn:
        return p.step(f"5 disk: {free} GiB free on /, warning under {warn}")
    if seen is not None and p.tick_at - seen < 86400:
        return p.step(f"5 disk: {free} GiB free on /, under {warn}, governor warned less than 24 h ago")
    p.step(f"5 disk: {free} GiB free on /, under {warn}: mail the governor")
    fillers = "" if p.dry else _fillers(x)   # a dry run writes the mail to /dev/null: no du
    p.post("governor", "disk",
           f"from: disk\n\n/ has {free} GiB free, under DISK_WARN_GIB ({g('DISK_WARN_GIB')}). At MIN_FREE_GIB ({g('MIN_FREE_GIB')}) "
           "bin/verify starts no run (ci-fast, make ci) and the tick sends no auto mail (norms/L5-quality.md § « Norms from the "
           "1.3.11 review », 2).\n\n"
           "Put the purge to the Director as an ask now, before the floor stops the verifications (as ask 60046c8ef5 did on "
           "2026-10-17, once it had). What to purge is his call: nothing is purged by the tick. Next mail in 24 h if / stays "
           f"under {warn} GiB.\n\n"
           "The usual fillers of / outside the system (du -sx):\n" + (fillers or "    (none of them on /)") + "\n")
    p.touch(warned, p.tick_at)
    p.log(f"disk: {free} GiB free on /, under {warn}: governor mailed")


def brief(p: Pass, x: Ports) -> None:
    p.step("5a brief: always")
    if p.dry:
        return p.act(p.bin / "brief", "scan")
    from guildery.service.converse import ConverseError
    try:
        for line in x.converse.brief(""):
            p.append_log(str(line))
    except ConverseError as e:
        p.append_log(e.reason)
        p.log(f"brief scan failed rc={e.code}")
    except Exception as e:
        p.append_log(f"brief: {e}")
        p.log("brief scan failed rc=1")

