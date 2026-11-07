"""_tick_drive — step 5c of the heartbeat: the drive (private to `heartbeat`).

The governor's job is to move releases, not only to answer (Director 2026-09-27). Self-generated wakes, as governor mail:

  digest  once per meeting slot (DIGEST_HOURS, Paris), a status update (`from: digest`);
  drive   every DRIVE_EVERY_MIN while the week is on pace, fewer than DRIVE_MAX_WORKERS chantiers (worker sessions) run and the
          machine keeps up: put budget to work (`from: drive`). A drive on an unchanged pipeline only wakes the governor to write
          « nothing changed »: the hash leaves out the snapshot's first line and adds the open issues on release milestones; an
          unchanged pipeline still gets a drive every 4 h, every hour under a burn instruction (BUDGET_EAGER). A console wake
          (its drive mail waiting) skips the check. The period runs from the last due check (runtime/drive/drive.check), so an
          unchanged pipeline costs its two gh calls once per DRIVE_EVERY_MIN; slack: a quarter of the period, 30 s at most;
  auto    on the same due drives, an `auto` mail while the week is set to end with at least AUTO_MIN_LOST_PCT unused (or runs
          AUTO_MIN_BEHIND_PCT points behind the straight line): one objective of core/etc/routines.json on the lot of the week
          (auto/<reset day>, fewer auto chantiers than AUTO_MAX, no auto mail waiting, a state that differs from the last auto
          mail's or that mail drive_cap_h old: runtime/drive/auto.key). AUTO_MODE off sends none, idle none while the free slots
          are at most AUTO_IDLE_KEEP. A lot with AUTO_LOT_MAX_PRS merged PRs is closed (runtime/auto-lots/auto-<lot>.closed) and
          the governor told to open its PR into main;
  deps    on the same due drives, while a Dependabot frontend or backend PR is open onto main, no PR carries the `deps` label, no
          deps-* session runs and no deps mail waits, one `from: deps` mail listing them, once per lot (runtime/drive/deps.last).

The step ends with its note on the pass (« drive: … »), which the factory view (drive_state) repeats.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from guildery.service._tick_pass import Pass, Ports

PARIS = ZoneInfo("Europe/Paris")
_FLAGS = "number,title,baseRefName,isDraft,mergeable,comments"
_ACT_PRS = ("gh pr list -R {repo} --state open --limit 100 --json number,title,baseRefName,isDraft,mergeable,comments "
            "--jq .[] | select(.baseRefName | startswith(\"release/\") or startswith(\"auto/\"))\n"
            "      | ([if .isDraft then \"draft\" else empty end, if .mergeable == \"CONFLICTING\" then \"CONFLICTS: rebase owed\" else empty end,\n"
            "          if (.isDraft | not) and ([.comments[].body | select(test(\"^\\\\s*#*\\\\s*Guildery review\"; \"i\"))] | length) == 0\n"
            "          then \"NEVER REVIEWED\" else empty end] | join(\", \")) as $f\n"
            "      | \"- #\\(.number) → \\(.baseRefName)\\(if $f != \"\" then \" (\\($f))\" else \"\" end): \\(.title)\"")
_ACT_ISSUES = ("gh issue list -R {repo} --state open --limit 200 --json number,milestone --jq [.[] | select(.milestone != null) | .number]"
               " | sort | map(tostring) | join(\" \")")


def _routines_file(p) -> Path:
    """The objectives: the instance's own operating/routines.json when it has one, else the engine's default (core/etc)."""
    own = Path(p.settings.get("INSTANCE_DIR") or p.home) / "operating/routines.json"
    return own if own.is_file() else Path(p.home) / "core/etc/routines.json"


def _jq(x) -> str:
    """A number as `jq -r` prints it."""
    if isinstance(x, bool) or x is None:
        return ""
    if isinstance(x, float) and x == int(x) and abs(x) < 1e17:
        return str(int(x))
    return str(x)


def _round1(x: float) -> float:
    """jq's `(x * 10 | round) / 10` (half away from zero)."""
    v = x * 10
    r = int(v + 0.5) if v >= 0 else -int(-v + 0.5)
    return r / 10


def _hm(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, PARIS).strftime("%H:%M")


def _read(path: Path) -> str:
    try:
        return path.read_text().rstrip("\n")
    except OSError:
        return ""


def _workers(x: Ports) -> int:
    return len(x.sessions.list(settle=False, status="running", workers=True))


def snapshot_body(p: Pass, x: Ports, workers: int, pace: str) -> str:
    """What the governor is handed with a digest, a drive or an auto mail (without its trailing newline)."""
    repo = p.settings.get("PRODUCT_REPO")
    cap = p.settings.get("DRIVE_MAX_WORKERS")
    out = [f"Snapshot (bash, {p.clock().astimezone(timezone.utc).strftime('%F %H:%M')} UTC): {workers} chantiers running (cap {cap}). Quota: {pace}.\n"]
    out += [f"    {line}\n" for line in x.sessions.ps(workers=True)]
    out.append("\nOpen PRs on release and auto branches:\n")
    # Conflicts and "never reviewed" are drive level 1 (Unblock): name them here, the governor doesn't look them up by itself
    # (#1996, #1999 on 2026-10-01).
    if p.dry:
        p.act(_ACT_PRS.format(repo=repo))
    else:
        try:
            for pr in x.github.prs(state="open", limit=100, fields=_FLAGS):
                base = str(pr.get("baseRefName") or "")
                if not base.startswith(("release/", "auto/")):
                    continue
                flags = []
                if pr.get("isDraft"):
                    flags.append("draft")
                if pr.get("mergeable") == "CONFLICTING":
                    flags.append("CONFLICTS: rebase owed")
                reviewed = any(re.match(r"\s*#*\s*Guildery review", str(c.get("body") or ""), re.I) for c in pr.get("comments") or [])
                if not pr.get("isDraft") and not reviewed:
                    flags.append("NEVER REVIEWED")
                tag = f" ({', '.join(flags)})" if flags else ""
                out.append(f"- #{pr.get('number')} → {base}{tag}: {pr.get('title')}\n")
        except Exception:
            out.append("- (gh unavailable)\n")
    asks = p.home / "bridge/asks.md"
    n = str(sum(1 for line in asks.read_text(errors="replace").split("\n") if line.startswith("- [ ]"))) if asks.exists() else ""
    out.append(f"\nOpen asks for the Director: {n} (bridge/asks.md)\n")
    out.append("\nLive stacks:\n")
    if p.dry:
        p.act(p.bin / "stack", "ls")
    else:
        try:
            out += [f"    {line}\n" for line in x.stack_listing().split("\n") if line != ""]
        except Exception:
            pass
    return "".join(out).rstrip("\n")


# ------------------------------------------------------------------ auto

def _sessions(p: Pass) -> list[dict]:
    out = []
    for f in sorted(Path(p.settings.get("SESSIONS") or p.runtime / "sessions").glob("*.json")):
        try:
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(d, dict):
            out.append(d)
    return out


def _auto_running(p: Pass) -> tuple[int, int]:
    """(n, k): the auto chantiers, k of them a start waiting in the queue."""
    try:
        s = sum(1 for r in _sessions(p) if r.get("status") == "running" and str(r.get("release") or "").startswith("auto/"))
        k = 0
        for f in Path(p.settings.get("SPAWN_QUEUE_DIR") or p.runtime / "spawn-queue").glob("*.json"):
            try:
                a = json.loads(f.read_text()).get("args") or []
            except (OSError, ValueError, AttributeError):
                continue
            if any(a[i - 1] == "--release" and isinstance(a[i], str) and a[i].startswith("auto/") for i in range(1, len(a))):
                k += 1
        return s + k, k
    except Exception:
        return 0, 0


def _auto_key(p: Pass, branch: str, pick: dict) -> str:
    sessions = " ".join(sorted(f"{r.get('id')}:{r.get('status')}" for r in _sessions(p) if r.get("release") == branch))
    stamps = [str(int(f.stat().st_mtime)) for f in (Path(p.settings.get("WORKERS_FILE")), _routines_file(p)) if f.exists()]
    text = branch + "\n" + json.dumps(pick, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n" + sessions + "\n" + "".join(s + "\n" for s in stamps)
    return hashlib.sha256(text.encode()).hexdigest()


def _catalogue(p: Pass) -> list | None:
    f = _routines_file(p)
    if not f.exists():
        return []
    try:
        doc = json.loads(f.read_text())
        routines = doc["routines"]
        return routines if isinstance(routines, list) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _auto_lots(p: Pass, day: str) -> list | None:
    """The open lots of the week as dicts {lot, direction, routines, branch, running}, in the order the next auto chantier takes
    them: the fewest auto chantiers running on the lot first, then the oldest (date, then n; auto/<day> is 1)."""
    cat = _catalogue(p)
    if cat is None:
        return None
    lots = p.runtime / "auto-lots"
    directed = []
    files = sorted([lots / f"auto-{day}.json", *lots.glob(f"auto-{day}-*.json")], key=lambda f: f.name)
    for f in files:
        if not f.exists():
            continue
        ident = f.name.removeprefix("auto-").removesuffix(".json")
        if not re.fullmatch(rf"{re.escape(day)}(-[0-9]+)?", ident) or (lots / f"auto-{ident}.closed").exists():
            continue
        try:
            d = json.loads(f.read_text())
            direction = d.get("direction") if isinstance(d.get("direction"), str) else ""
            routines = [r for r in (d.get("routines") or []) if isinstance(r, str)]
        except (OSError, ValueError, AttributeError, TypeError):
            direction, routines = "", []
        directed.append({"lot": ident, "direction": direction, "routines": routines})
    n, ident = 1, day
    while (lots / f"auto-{ident}.closed").exists() or (lots / f"auto-{ident}.json").exists():
        n += 1
        ident = f"{day}-{n}"
    running = [r.get("release") for r in _sessions(p) if r.get("status") == "running" and isinstance(r.get("release"), str)]
    on = [r.get("id") for r in cat if isinstance(r, dict) and r.get("enabled") is True]
    held = [r for d in directed for r in d["routines"]]
    out = [{**d, "routines": [r for r in d["routines"] if r in on]} for d in directed]
    out.append({"lot": ident, "direction": "", "routines": [r for r in on if r not in held]})
    for d in out:
        d["branch"] = "auto/" + d["lot"]
        d["running"] = sum(1 for r in running if r == d["branch"])

    def order(d: dict):
        tail = d["lot"][11:]
        return d["running"], d["lot"][:10], 1 if tail == "" else int(tail)

    return sorted(out, key=order)


def _auto_pick(p: Pass, ids: list | None) -> dict | None:
    """The auto objective to work on: among the enabled ones (those of `ids` when given) the fewest runs over 7 days per weight
    of its priority (haute 3, normale 2, basse 1), ties to the least recently run. None: none enabled."""
    cat = _catalogue(p)
    if cat is None:
        raise ValueError("routines.json unreadable")
    since = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    runs = []
    try:
        for line in (p.home / "memory/log/routines.jsonl").read_text(errors="replace").split("\n"):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if isinstance(d, dict) and d.get("date") and d.get("routine"):
                runs.append(d)
    except OSError:
        pass
    picks = []
    for o in cat:
        if not (isinstance(o, dict) and o.get("enabled") is True and (ids is None or o.get("id") in ids)):
            continue
        mine = [r for r in runs if r.get("routine") == o.get("id")]
        week = sum(1 for r in mine if str(r.get("date")) >= since)
        last = max((str(r["date"]) for r in mine), default="")
        weight = {"haute": 3, "normale": 2, "basse": 1}.get(o.get("priority"), 2)
        picks.append({"id": o.get("id"), "title": o.get("title"), "goal": o.get("goal"), "priority": o.get("priority"), "week": week,
                      "last": last, "recent": mine[-5:], "score": week / weight})
    return min(picks, key=lambda d: (d["score"], d["last"])) if picks else None


def _lot_close(p: Pass, branch: str, merged: int) -> None:
    lot = branch.removeprefix("auto/")
    p.mkdir(p.runtime / "auto-lots")
    p.write(p.runtime / "auto-lots" / f"auto-{lot}.closed",
            json.dumps({"by": "seuil", "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}, indent=2) + "\n")
    p.post("governor", f"lot-{lot}",
           f"from: auto\n\nlot {branch} clos ({merged} PR) : ouvre sa PR vers main dès qu'il n'a plus de PR ouverte (governor.md § Drive, "
           "level 6 « Auto » ; norms/L5-quality.md § « Branches auto/<date> » 5).\n")


def _auto_wake(p: Pass, x: Ports, workers: int, cap_h: int, body: str) -> str:
    """The auto mail, or why none: returns the note."""
    g, drive = p.settings.get, p.runtime / "drive"
    mode = g("AUTO_MODE")
    if mode == "off":
        return "no auto: coupé (Réglages › Chantiers)"
    try:
        pick = _auto_pick(p, None)
    except ValueError:
        return "no auto: core/etc/routines.json illisible"
    if pick is None:
        return "no auto: aucune routine active"
    from guildery.service._tick_chores import free_gib
    free = free_gib(x)
    min_free = int(p.settings.number("MIN_FREE_GIB"))
    if int(free or 0) < min_free:
        return f"no auto: {free or '?'} GiB free on /, under {min_free}"
    r = x.usage()
    u = r.data
    if u is None:
        return "no auto: quota unknown"
    lost, resets = u.get("lost_at_reset"), u.get("resets_at")
    if lost is None or lost is False or lost == "" or resets is None or resets is False or resets == "":
        return "no auto: pace unknown (under 1 h of readings)"
    behind = _round1((u["elapsed_h"] / u["pace_h"] * 100 - u["week_used"]))
    if lost >= p.settings.number("AUTO_MIN_LOST_PCT"):
        why = f"~{_jq(lost)} % perdus au reset"
    elif behind >= p.settings.number("AUTO_MIN_BEHIND_PCT"):
        why = f"{_jq(behind)} points de retard sur la ligne droite"
    else:
        return (f"no auto: ~{_jq(lost)} % perdus, {_jq(behind)} points de retard (seuils {g('AUTO_MIN_LOST_PCT')} %, "
                f"{g('AUTO_MIN_BEHIND_PCT')} points)")
    n, k = _auto_running(p)
    auto_max = int(p.settings.number("AUTO_MAX"))
    if n >= auto_max:
        return f"no auto: {n}/{auto_max} auto chantiers (dont {k} en file)"
    if list((p.mailboxes / "governor").glob("*-auto.md")):
        return "no auto: an auto mail is already waiting"
    if mode == "idle":
        keep, cap = g("AUTO_IDLE_KEEP"), g("DRIVE_MAX_WORKERS")
        if not (re.fullmatch(r"[0-9]+", cap) and re.fullmatch(r"[0-9]+", keep)):
            return "no auto: slots inconnus"
        slots = int(cap) - workers
        if slots <= int(keep):
            return f"no auto: {slots} slot(s) libre(s), {keep} gardé(s) pour la release"
    day = datetime.fromisoformat(str(resets).replace("Z", "+00:00")).astimezone(PARIS).strftime("%F")
    # The lot: the first with an active objective; one that reached AUTO_LOT_MAX_PRS merged PRs is closed and the choice made again.
    while True:
        lots = _auto_lots(p, day)
        if lots is None:
            return "no auto: core/etc/routines.json illisible"
        lot = next((d for d in lots if d["routines"]), None)
        if lot is None:
            return "no auto: aucun lot n'a d'objectif actif"
        branch = lot["branch"]
        if p.dry:
            break
        try:
            merged = len(x.github.prs(base=branch, state="merged", limit=200, fields="number"))
        except Exception:
            return f"no auto: merged PRs of {branch} unknown (gh)"
        if merged < p.settings.number("AUTO_LOT_MAX_PRS"):
            break
        _lot_close(p, branch, merged)
        if not (p.runtime / "auto-lots" / f"auto-{branch.removeprefix('auto/')}.closed").exists():
            return f"no auto: {branch} not closed (runtime/auto-lots)"
    try:
        pick = _auto_pick(p, lot["routines"])
    except ValueError:
        return "no auto: core/etc/routines.json illisible"
    if pick is None:
        return "no auto: aucune routine active"
    # The same state as the last auto mail, younger than the drive's cap: held (runtime/drive/auto.key, written once the mail is out).
    key, last = _auto_key(p, branch, pick), None
    try:
        doc = json.loads((drive / "auto.key").read_text())
        if doc.get("key") == key:
            last = int(datetime.strptime(doc["at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        last = None
    if last is not None and p.tick_at - last < cap_h * 3600:
        return f"no auto: même état que le mail de {_hm(last)}"
    if p.dry:
        lots_text = ", ".join(f"{d['branch']}{' dirigé' if d['direction'] else ''} {d['running']} en cours{' sans objectif' if not d['routines'] else ''}" for d in lots)
        return (f"auto: non évalué : dépend de gh (lot de la semaine, auto/{day}… : PR fusionnées de {branch}) ; sinon {branch}, "
                f"objectif {pick['id']} ; lots : {lots_text} ; déclenché par {why} ; clé {key or 'illisible'}")
    p.touch(drive / "drive.last", p.tick_at)
    text = (f"from: auto\n\nThe week is set to end with ~{_jq(lost)} % unused at the reset ({str(resets)[:16]} UTC): start one auto "
            f"chantier on `{branch}` (governor.md § Drive, level 6 « Auto »).\n\n")
    if lot["direction"]:
        text += (f"A lot the Director opened with its own direction (Releases › En cours, « Lot auto »): « {lot['direction']} »; "
                 f"its objectives: {', '.join(lot['routines'])}. Serve that direction.\n\n")
    text += f"Objective `{pick['id']}` (Réglages › Routines, priority {pick['priority']}, {pick['week']} run(s) over 7 days): {pick['title']}\nGoal: {pick['goal']}\n"
    try:
        scope = subprocess.run([sys.executable, str(p.code / "bin/lib/auto_scope.py"), "scope", str(pick["id"])], capture_output=True,
                               text=True, stdin=subprocess.DEVNULL, env=None).stdout.rstrip("\n")
    except OSError:
        scope = ""
    text += (f"Files it may change: AUTO_PATHS ({g('AUTO_PATHS')}){f' + its scope ({scope})' if scope else ''}; pass `--routine {pick['id']}` "
             "to bin/build.\n\nIts last 5 runs (memory/log/routines.jsonl):\n")
    recent = [json.dumps(r, separators=(",", ":"), ensure_ascii=False) for r in pick["recent"]]
    text += "".join(f"    {r}\n" for r in recent) if recent else "    (none yet)\n"
    text += f"\n{body}\n"
    p.post("governor", "auto", text)
    if key:
        p.write(drive / "auto.key", json.dumps({"key": key, "at": datetime.fromtimestamp(p.tick_at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}, indent=2) + "\n")
    return f"auto mail sent: {pick['id']} ({why}, {branch})"


def _deps_wake(p: Pass, x: Ports) -> str:
    drive = p.runtime / "drive"
    if sum(1 for r in _sessions(p) if r.get("status") == "running" and str(r.get("role") or "").startswith("deps-")) > 0:
        return "no deps: a deps-* session is running"
    if list((p.mailboxes / "governor").glob("*-deps.md")):
        return "no deps: a deps mail is already waiting"
    if p.dry:
        return "deps: non évalué : dépend de gh"
    try:
        prs = x.github.prs(state="open", limit=100, fields="number,title,headRefName,baseRefName,author,labels,createdAt")
    except Exception:
        return "no deps: gh unavailable"
    if any(l.get("name") == "deps" for pr in prs for l in pr.get("labels") or []):
        return "no deps: a deps PR is open"
    lots = sorted((pr for pr in prs if pr.get("baseRefName") == "main" and (pr.get("author") or {}).get("login") == "app/dependabot"
                   and re.match(r"dependabot/[^/]+/(frontend|backend)/", pr.get("headRefName") or "")), key=lambda pr: pr["number"])
    lot = " ".join(str(pr["number"]) for pr in lots)
    if not lot:
        return "no deps: no Dependabot frontend/backend PR open"
    if lot == _read(drive / "deps.last"):
        return f"no deps: lot {lot} already mailed"
    month = max(pr["createdAt"] for pr in lots)[:7]
    text = (f"from: deps\n\nDependabot lots open onto main, no `deps` PR open and no deps-* session running: start "
            f"`bin/build --deps {month}` (governor.md § Drive, « from: deps »).\n\n")
    text += "".join(f"- #{pr['number']} `{pr['headRefName']}` (opened {pr['createdAt'][:10]}): {pr['title']}\n" for pr in lots)
    p.post("governor", "deps", text)
    p.write(drive / "deps.last", lot + "\n")
    return f"deps mail sent (lot {lot}, deps/{month})"


# ------------------------------------------------------------------ the step

def drive(p: Pass, x: Ports) -> None:
    g, d = p.settings.get, p.runtime / "drive"
    workers, pace, rc = _workers(x), p.var("pace"), p.var("rc")
    cap = int(p.settings.number("DRIVE_MAX_WORKERS"))
    every = int(p.settings.number("DRIVE_EVERY_MIN"))
    now = p.clock().astimezone(PARIS)
    slot = ""
    for h in p.settings.words("DIGEST_HOURS"):
        if now.hour >= int(h):
            slot = f"{now.strftime('%F')}T{h}"
    if slot and _read(d / "digest.last") != slot:
        p.step(f"5c digest: slot {slot.split('T', 1)[1]}h Paris due")
        p.write(d / "digest.last", slot + "\n")
        stamp = p.clock().astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S")
        head = f"from: digest\n\nMeeting slot {slot.split('T', 1)[1]}h (Paris): send the Director his status digest (governor.md § Drive).\n\n"
        if p.dry:
            p.act("write", p.mailboxes / "governor" / f"{stamp}-digest.md")
            snapshot_body(p, x, workers, pace)
        else:
            p.write(p.mailboxes / "governor" / f"{stamp}-digest.md", head + snapshot_body(p, x, workers, pace) + "\n")
    else:
        p.step("5c digest: none due")
    last_drive = p.mtime(d / "drive.last") or 0
    last_check = p.mtime(d / "drive.check")
    last_check = last_drive if last_check is None else last_check
    drive_due = last_check + every * 60 - min(every * 15, 30)
    p.step(f"5c drive: usage rc={rc}, workers {workers}/{cap}")
    if p.var("no_build"):
        note = "no drive wake: chantiers off (operating/NO_BUILD)"
    elif rc == "0" and workers < cap and (sat := x.sessions.saturation()):
        note = f"no drive wake: machine saturée ({sat})"
    elif rc == "0" and workers < cap and p.tick_at >= drive_due:
        p.touch(d / "drive.check", p.tick_at)
        body = snapshot_body(p, x, workers, pace)
        repo = g("PRODUCT_REPO")
        if p.dry:
            p.act(_ACT_ISSUES.format(repo=repo))
            issues = ""
        else:
            try:
                nums = sorted(i["number"] for i in x.github.issues(state="open", fields="number,milestone", limit=200) if i.get("milestone") is not None)
                issues = " ".join(str(n) for n in nums)
            except Exception:
                issues = "(gh unavailable)"
        rest = "".join(line + "\n" for line in body.split("\n")[1:])
        digest = hashlib.sha256((rest + issues + "\n").encode()).hexdigest()
        cap_h = 1 if g("BUDGET_EAGER") else 4
        asked = any("asked for a wake from the console" in f.read_text(errors="replace") for f in (p.mailboxes / "governor").glob("*-drive.md"))
        if p.dry:
            note = "drive mail: non évalué : dépend de gh"
        elif not asked and digest == _read(d / "drive.hash") and p.tick_at - last_drive < cap_h * 3600:
            note = f"no drive wake: nothing changed since {_hm(last_drive)}"
        else:
            p.touch(d / "drive.last", p.tick_at)
            p.write(d / "drive.hash", digest + "\n")
            p.post("governor", "drive", "from: drive\n\nBudget is on pace and the pipeline has room: put work in flight (governor.md § Drive).\n\n" + body + "\n")
            note = "drive mail sent"
        auto = _auto_wake(p, x, workers, cap_h, body)
        note = f"{note}; {auto}"
        note = f"{note}; {_deps_wake(p, x)}"
    elif rc == "1":
        note = "no drive wake: ahead of weekly pace"
    elif workers >= cap:
        note = f"no drive wake: {workers}/{cap} workers, cap reached"
    else:
        note = f"no drive wake: next one {_hm(last_check + every * 60)} Paris (every {every} min)"
    p.step(f"    drive: {note}")
    p.export(drive_note=note)
