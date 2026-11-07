"""_tick_chores — the steps between the kill-switch and the drive that need no agent (private to `heartbeat`).

  follow        4c  after the turns: a quota unknown stops here; a --followup goes on to a full tick only if agent mail
                    arrived while the governor ran (runtime/governor.pending is the mail it was woken for)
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

