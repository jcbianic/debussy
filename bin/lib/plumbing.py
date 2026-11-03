"""plumbing — the Guildery's plumbing in one read-only snapshot (proposal 2026-11-01-d2).

Who emits the tick, which queue holds what, who writes there and which step of
bin/tick reads it, what runs, what stops it, and what the next tick would do. The
data of a throwaway prototype: neither the tick nor the consoles read it.

    python3 bin/lib/plumbing.py [--home DIR] [--no-dry-run] [--no-systemd] [--html FILE]

stdout: the snapshot, one JSON document. --html FILE also writes the prototype
page (departments/ops/prototypes/plomberie.html of this tree, the template) with
the snapshot embedded. The home: --home, else $GUILDERY_HOME, else this tree.

Read-only: it reads files and directories, /proc/locks (whether a pass holds
runtime/tick.lock, without taking it), `git for-each-ref refs/heads/improve-*`
(the branches step 2c lands), runs the home's `bin/tick --dry-run` (nothing
written: tests/test_tick_dry.py; --no-dry-run skips it) and `systemctl --user
show` (systemd's view of the tick's units, kept only when they run this home's
bin/tick; --no-systemd skips it). Of a message it keeps its file name, date,
`from`, `to`, `thread`, never its body. Paths are relative to the home.

The queues, with the step of bin/tick that reads each one:
  bridge/inbox/*.md            2   route to bridge/inbox/to-<id>/
  bridge/outbox/*.md           2b  to Discord, or filed in sent/
  runtime/land/<slug>          2c  a branch's last landing refusal, "<code> <head>";
                                   its branch gone, residue: counted, never waiting
  runtime/improve-queue/<id>   2c  a Go held for a full pool
  runtime/spawn-queue/*.json   4   a chantier start held (bin/spawn-drain)
  bridge/inbox/to-<id>/*.md    4b  (and 6) one conversation turn; a message listed in
                                   runtime/to-<id>.spawned is never relaunched: orphan
  runtime/mailboxes/governor/  6   the governor's ops run; any other mailbox: nobody
                                   reads it (bin/guildery send refuses it): orphan
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
TREE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TREE / "src"))
from guildery.domain.limits import FLAG_FILES   # noqa: E402  (where each flag file lives)
from guildery.service.switches import Switches   # noqa: E402  (what the flag files say)
TEMPLATE_REL = "departments/ops/prototypes/plomberie.html"
AMBER_S = 3600                       # a queue whose oldest item waits longer: amber
FIELDS = ("from", "to", "thread", "at", "via")
HEAD_LINE = re.compile(r"^([a-z_]+):\s*(.*)$")
LOG_LINE = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d) (.*)$")
SLOW_STEP = re.compile(r"^step (.+) (\d+) s$")
SNAPSHOT_TAG = re.compile(r'(<script type="application/json" id="plumbing-snapshot">)(.*?)(</script>)', re.S)
TALKERS = ("governor", "committee")   # with dept-*: the roles whose end runs `tick --followup`


def iso(ts: float | None) -> str | None:
    return None if ts is None else datetime.fromtimestamp(ts, PARIS).isoformat(timespec="seconds")


def epoch(value) -> float | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value).timestamp()
    except ValueError:
        return None


def mtime(p: Path) -> float | None:
    try:
        return p.stat().st_mtime
    except OSError:
        return None


def headers(p: Path) -> dict:
    """`from`, `to`, `thread`, `at`, `via` of a message: its front matter (--- … ---),
    else its leading `key: value` lines (a tick-written mail, « from: land »). Never the body."""
    try:
        with p.open("rb") as f:
            lines = f.read(4096).decode("utf-8", "replace").splitlines()
    except OSError:
        return {}
    fm = bool(lines) and lines[0].strip() == "---"
    out = {}
    for line in lines[1:] if fm else lines:
        if fm and line.strip() == "---":
            break
        m = HEAD_LINE.match(line.strip())
        if not m:
            if fm:
                continue
            break
        if m[1] in FIELDS:
            out[m[1]] = m[2].strip().strip("\"'")
    return out


def item(home: Path, p: Path, now: float, status: str, orphan: bool = False, head: bool = True) -> dict:
    h = headers(p) if head else {}
    at = epoch(h.get("at")) or mtime(p) or now
    return {"file": p.name, "path": str(p.relative_to(home)), "at": iso(at), "age_s": max(0, int(now - at)),
            "from": h.get("from"), "to": h.get("to"), "thread": h.get("thread"),
            "orphan": orphan, "status": status}


def files(d: Path, pattern: str) -> list[Path]:
    try:
        return sorted(p for p in d.glob(pattern) if p.is_file())
    except OSError:
        return []


def queue(qid: str, label: str, rel: str, writers: list[str], step: str, reader: str,
          items: list[dict], group: str | None = None, note: str | None = None) -> dict:
    """A queue; its count is every file, its oldest and colour only what still waits
    (a `residue` item, a refusal whose branch is gone, waits for nothing)."""
    items = sorted(items, key=lambda i: -i["age_s"])
    live = [i for i in items if not i.get("residue")]
    orphans = [i for i in live if i["orphan"]]
    oldest = live[0] if live else None
    level = ("red" if orphans else "amber" if oldest and oldest["age_s"] > AMBER_S
             else "ok" if live else "empty")
    return {"id": qid, "label": label, "path": rel, "group": group, "writers": writers,
            "step": step, "reader": reader, "note": note, "count": len(items), "orphans": len(orphans),
            "residue": len(items) - len(live),
            "oldest": oldest and {k: oldest[k] for k in ("file", "at", "age_s")}, "level": level,
            "items": items}


# ---------------------------------------------------------------- sessions

def sessions(home: Path, now: float) -> tuple[list[dict], float | None]:
    """The running sessions, and when the last governor / dept-* / committee session
    ended (its end ran `bin/tick --followup`)."""
    running, followup = [], None
    try:
        entries = list(os.scandir(home / "runtime/sessions"))
    except OSError:
        return [], None
    for e in entries:
        if not e.name.endswith(".json"):
            continue
        try:
            rec = json.loads(Path(e.path).read_bytes())
        except (OSError, ValueError):
            continue
        if not isinstance(rec, dict):
            continue
        role = rec.get("role") or ""
        if rec.get("status") == "running":
            since = epoch(rec.get("started_at"))
            running.append({"id": (rec.get("id") or e.name[:-5])[:8], "role": role,
                            "thread": rec.get("thread") or None, "model": rec.get("model"),
                            "since": iso(since), "age_s": int(now - since) if since else None})
        elif role in TALKERS or role.startswith("dept-"):
            ended = epoch(rec.get("ended_at"))
            if ended and (followup is None or ended > followup):
                followup = ended
    running.sort(key=lambda s: -(s["age_s"] or 0))
    return running, followup


# ---------------------------------------------------------------- queues

def roster_ids(home: Path) -> set[str]:
    try:
        return {d["id"] for d in json.loads((home / "departments/roster.json").read_text())["departments"]}
    except (OSError, ValueError, KeyError, TypeError):
        return set()


def branches(home: Path) -> dict[str, str] | None:
    """The home's improve-* branches and their heads, as bin/tick 2c lists them; None if git can't say."""
    try:
        r = subprocess.run(["git", "-C", str(home), "for-each-ref", "--format=%(refname:short) %(objectname)",
                            "refs/heads/improve-*"], capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode:
        return None
    return dict(l.split(" ", 1) for l in r.stdout.splitlines() if " " in l)


def seen_list(home: Path, box: str) -> set[str]:
    """runtime/to-<box>.spawned: the messages a turn was already started on, real paths."""
    try:
        lines = (home / f"runtime/to-{box}.spawned").read_text().splitlines()
    except OSError:
        return set()
    return {os.path.realpath(l) for l in lines if l.strip()}


def queues(home: Path, now: float, running: list[dict]) -> list[dict]:
    inbox, rt = home / "bridge/inbox", home / "runtime"
    ids = roster_ids(home) | {"committee"}
    roles = {s["role"] for s in running}
    gov_threads = {s["thread"] or "" for s in running if s["role"] == "governor"}
    out = []

    # 2. Unrouted: where step 2 puts each one (`to:` of the roster or committee, else the governor).
    its = []
    for p in files(inbox, "*.md"):
        h = headers(p)
        to = (h.get("to") or "").translate(str.maketrans("", "", "\"'@"))
        its.append(item(home, p, now, f"routé à l'étape 2 vers to-{to if to in ids else 'governor'}/"))
    out.append(queue("inbox", "Messages non routés", "bridge/inbox/*.md",
                     ["console (le Director)", "répondeur Discord (le Director)", "bin/guildery send --thread (un agent)"],
                     "2", "bin/tick route vers la boîte de l'agent", its))

    # 2b. Outbound.
    its = [item(home, p, now, "part à l'étape 2b (Discord, ou rangé dans sent/)") for p in files(home / "bridge/outbox", "*.md")]
    out.append(queue("outbox", "Réponses à poster", "bridge/outbox/*.md",
                     ["les sessions (réponses)", "bin/tick étape 2 (/new)"],
                     "2b", "bin/tick : Discord ou console", its))

    # 2c. Landing refusals and the improve queue. A refusal whose branch is gone is
    # residue: bin/tick only reads runtime/land/<slug> for an existing improve-* branch.
    heads = branches(home)
    its = []
    for p in files(rt / "land", "*"):
        try:
            code, _, head = p.read_text().strip().partition(" ")
        except OSError:
            code, head = "?", ""
        now_head = None if heads is None else heads.get(p.name, "")
        if now_head == "":
            i = item(home, p, now, f"résidu : refus code {code}, la branche n'existe plus", head=False)
            i["residue"] = True
        elif now_head and now_head != head:
            i = item(home, p, now, f"refus code {code} à {head[:8]}, la branche a bougé : repasse au prochain passage", head=False)
        else:
            why = "retenté au prochain passage" if code == "1" else "laissé tant que la branche ne bouge pas"
            i = item(home, p, now, f"refus code {code} à {head[:8]} : {why}"
                     + (" (branches non lues)" if heads is None else ""), head=False)
        its.append(i)
    out.append(queue("land", "Refus d'atterrissage gardés", "runtime/land/<slug>",
                     ["bin/tick étape 2c (bin/land refusé)"],
                     "2c", "bin/tick land : la branche prête qui attend le plus", its,
                     note="Le dernier refus de chaque branche (« code tête ») ; pas une file : la branche repasse "
                          "quand sa tête bouge, ou au passage suivant pour le code 1. Branche disparue : résidu."))
    its = [item(home, p, now, "attend une place du pool, puis courrier « relance » au gouverneur", head=False)
           for p in files(rt / "improve-queue", "*")]
    out.append(queue("improve-queue", "Améliorations en attente du pool", "runtime/improve-queue/<id>",
                     ["bin/guildery spawn (pool plein)"],
                     "2c", "bin/tick improve-queue → courrier au gouverneur", its))

    # 4. Held chantier starts.
    its = []
    for p in files(rt / "spawn-queue", "*.json"):
        try:
            q = json.loads(p.read_text())
        except (OSError, ValueError):
            q = {}
        q = q if isinstance(q, dict) else {}
        i = item(home, p, now, f"démarrage retenu : {q.get('reason') or '?'}", head=False)
        at = epoch(q.get("queued_at"))
        if at:
            i.update(at=iso(at), age_s=max(0, int(now - at)))
        i["from"] = q.get("role")
        its.append(i)
    out.append(queue("spawn-queue", "Démarrages de chantier retenus", "runtime/spawn-queue/*.json",
                     ["bin/guildery spawn (écart SPAWN_GAP_S, machine saturée)"],
                     "4", "bin/spawn-drain : le plus ancien, un par passage", its))

    # 4b. Each agent's box; what its .spawned list holds is never relaunched.
    for d in sorted(p for p in inbox.glob("to-*") if p.is_dir()):
        box = d.name[3:]
        seen = seen_list(home, box)
        if box == "committee":
            busy = "committee" in roles
        elif box == "governor":
            busy = "" in gov_threads
        else:
            busy = f"dept-{box}" in roles
        its = []
        for p in files(d, "*.md"):
            if os.path.realpath(p) in seen:
                its.append(item(home, p, now, f"orphelin : déjà dans runtime/to-{box}.spawned, plus relancé", True))
                continue
            i = item(home, p, now, "")
            if box == "governor" and (i["thread"] or "") in gov_threads:
                i["status"] = "attend : un tour du gouverneur tourne sur ce fil"
            elif busy:
                i["status"] = "attend : l'agent tourne déjà" if box != "governor" else "attend : le run ops du gouverneur tourne"
            else:
                i["status"] = "un tour démarre au prochain passage (4b)"
            its.append(i)
        out.append(queue(f"to-{box}", f"Boîte de {box}", f"bridge/inbox/to-{box}/",
                         ["bin/tick étape 2 (route)"], "4b", f"bin/converse {box} (un tour)" if box != "committee"
                         else "bin/committee", its, group="to"))

    # 6. Agent mail: the governor's is read by the gate; nobody reads the others.
    mb = rt / "mailboxes"
    gov_busy = "governor" in roles
    for d in sorted(p for p in mb.glob("*") if p.is_dir()) if mb.is_dir() else []:
        agent = d.name
        if agent == "governor":
            st = "attend : le gouverneur tourne (étape 6 « busy »)" if gov_busy else "réveille le gouverneur à l'étape 6"
            its = [item(home, p, now, st) for p in files(d, "*.md")]
            out.append(queue("mail-governor", "Courrier du gouverneur", "runtime/mailboxes/governor/",
                             ["bin/tick (land, drive, digest, relance, disque, publication)", "bin/sweep",
                              "bin/guildery (fin de session, send governor)"],
                             "6", "le run ops du gouverneur (bin/guildery spawn governor)", its, group="mail"))
        else:
            its = [item(home, p, now, "orphelin : personne ne lit cette boîte", True) for p in files(d, "*.md")]
            out.append(queue(f"mail-{agent}", f"Courrier de {agent}", f"runtime/mailboxes/{agent}/",
                             ["anciens bin/guildery send (refusés depuis 2026-10-07)"],
                             "—", "personne", its, group="mail"))
    return out


# ---------------------------------------------------------------- the tick itself

def lock_holders(p: Path) -> dict:
    """Who holds runtime/tick.lock and how many wait, from /proc/locks (no lock taken)."""
    try:
        st = p.stat()
        key = (os.major(st.st_dev), os.minor(st.st_dev), st.st_ino)
        lines = Path("/proc/locks").read_text().splitlines()
    except (OSError, ValueError):
        return {"read": False}
    holder, waiting = None, 0
    for line in lines:
        f = line.replace("->", "").split()
        if len(f) < 6:
            continue
        try:
            maj, mnr, ino = f[5].split(":")
            if (int(maj, 16), int(mnr, 16), int(ino)) != key:
                continue
        except ValueError:
            continue
        if "->" in line:
            waiting += 1
        else:
            holder = int(f[4]) if f[4].isdigit() else f[4]
    return {"read": True, "held": holder is not None, "pid": holder, "waiting": waiting}


def unit_show(unit: str, props: list[str]) -> dict | None:
    try:
        r = subprocess.run(["systemctl", "--user", "show", unit, *(f"-p{p}" for p in props)],
                           capture_output=True, text=True, timeout=5, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode:
        return None
    return dict(l.split("=", 1) for l in r.stdout.splitlines() if "=" in l)


SPAN = re.compile(r"(\d+(?:\.\d+)?)(us|ms|min|s|h|d|w|M|y)")
SPAN_S = {"us": 1e-6, "ms": 1e-3, "s": 1, "min": 60, "h": 3600, "d": 86400, "w": 604800,
          "M": 2629800, "y": 31557600}


def mono(v: str | None) -> float | None:
    """A systemd *Monotonic property as epoch seconds: µs since boot, or the timespan
    `systemctl show` prints for some (« 2w 5d 7h 49min 13.418301s »)."""
    v = (v or "").strip()
    if v.isdigit():
        s = int(v) / 1e6
    elif v and SPAN.sub("", v).strip() == "":
        s = sum(float(n) * SPAN_S[u] for n, u in SPAN.findall(v))
    else:
        return None
    return time.time() - (time.monotonic() - s) if s > 0 else None


def systemd_view(home: Path, now: float) -> dict:
    tick = os.path.realpath(home / "bin/tick")
    svc = unit_show("guildery-tick.service", ["ExecStart", "ActiveState", "ExecMainStartTimestampMonotonic",
                                              "ExecMainExitTimestampMonotonic"])
    if svc is None:
        return {"read": False, "why": "systemctl --user illisible"}
    m = re.search(r"path=(\S+)", svc.get("ExecStart", ""))
    if not m or os.path.realpath(m[1]) != tick:
        return {"read": False, "why": "les unités guildery-tick ne font pas tourner le bin/tick de cette home"}
    timer = unit_show("guildery-tick.timer", ["ActiveState", "LastTriggerUSecMonotonic"]) or {}
    other = {u: (unit_show(f"guildery-{u}.service", ["ActiveState"]) or {}).get("ActiveState")
             for u in ("responder", "console")}
    start, end = mono(svc.get("ExecMainStartTimestampMonotonic")), mono(svc.get("ExecMainExitTimestampMonotonic"))
    ended = bool(start and end and end >= start)
    return {"read": True, "timer_active": timer.get("ActiveState"), "timer_last": iso(mono(timer.get("LastTriggerUSecMonotonic"))),
            "service_state": svc.get("ActiveState"), "service_start": iso(start),
            "service_end": iso(end) if ended else None, "service_s": int(end - start) if ended else None,
            "service_running_s": int(now - start) if start and not ended else None,
            "responder": other["responder"], "console": other["console"]}


def tick_log(home: Path, now: float) -> dict:
    """runtime/logs/tick.log: per Paris day (today, yesterday) the steps over 30 s (bin/tick
    STEP_SLOW_S) by step, the skipped ticks; the last line's time."""
    today = datetime.fromtimestamp(now, PARIS).date()
    days = {d.isoformat(): {"date": d.isoformat(), "slow": {}, "slow_n": 0, "skips": 0}
            for d in (today, today - timedelta(days=1))}
    last, n = None, 0
    try:
        with (home / "runtime/logs/tick.log").open(errors="replace") as f:
            for line in f:
                n += 1
                if line[:4].isdigit() and (m := LOG_LINE.match(line.rstrip("\n"))):
                    last = m[1]
                    if m[1][:10] not in days and str(today - timedelta(days=2)) > m[1][:10]:
                        continue
                    ts = epoch(m[1])
                    day = days.get(datetime.fromtimestamp(ts, PARIS).date().isoformat()) if ts else None
                    if day is None:
                        continue
                    if (s := SLOW_STEP.match(m[2])):
                        r = day["slow"].setdefault(s[1], {"step": s[1], "n": 0, "total_s": 0, "max_s": 0})
                        r["n"] += 1; r["total_s"] += int(s[2]); r["max_s"] = max(r["max_s"], int(s[2]))
                        day["slow_n"] += 1
                    elif m[2].startswith("skip: previous tick still running"):
                        day["skips"] += 1
    except OSError:
        return {"read": False}
    for d in days.values():
        d["slow"] = sorted(d["slow"].values(), key=lambda r: -r["n"])
    return {"read": True, "lines": n, "last": iso(epoch(last)) if last else None, "days": list(days.values())}


def current_step(home: Path, lock: dict, now: float) -> dict | None:
    """runtime/tick.step: the step a regular pass is in and since when (bin/tick step clock)."""
    if not lock.get("held"):
        return None
    try:
        t0, sid = (home / "runtime/tick.step").read_text().strip().split("\t", 1)
        return {"step": sid, "since": iso(int(t0)), "age_s": int(now - int(t0))}
    except (OSError, ValueError):
        return None


def drive_state(home: Path) -> dict | None:
    try:
        s = json.loads((home / "runtime/drive/state.json").read_text())
        return {k: s.get(k) for k in ("at", "decision", "reason", "drive")}
    except (OSError, ValueError, AttributeError):
        return None


def dry_run(home: Path) -> dict:
    tick = home / "bin/tick"
    if not os.access(tick, os.X_OK):
        return {"ran": False, "why": "pas de bin/tick dans cette home"}
    env = {k: v for k, v in os.environ.items() if k != "TICK_DRY_RUN"}
    env["GUILDERY_HOME"] = str(home)
    t0 = time.monotonic()
    try:
        r = subprocess.run([str(tick), "--dry-run"], env=env, capture_output=True, text=True,
                           timeout=180, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return {"ran": False, "why": f"bin/tick --dry-run : {type(e).__name__}"}
    return {"ran": True, "rc": r.returncode, "seconds": round(time.monotonic() - t0, 1),
            "lines": r.stdout.splitlines()}


# ---------------------------------------------------------------- the snapshot

FLAGS = (
    ("PAUSE", "PAUSE", "le tick s'arrête à l'étape 3 : aucun tour, aucun chantier"),
    ("quota.hardstop", "HARDSTOP", "arrêt dur du quota hebdo : le tick s'arrête à l'étape 3"),
    ("NO_BUILD", "NO_BUILD", "chantiers à l'arrêt : pas d'étape 5a', pas de drive (5c)"),
    ("NO_IMPROVE", "NO_IMPROVE", "auto-amélioration en pause : 2c sautée, rien n'atterrit"),
)


def snapshot(home: Path, now: float | None = None, dry: bool = True, systemd: bool = True) -> dict:
    home = Path(home)
    now = time.time() if now is None else now
    running, followup = sessions(home, now)
    qs = queues(home, now, running)
    lock = lock_holders(home / "runtime/tick.lock")
    sd = systemd_view(home, now) if systemd else {"read": False, "why": "--no-systemd"}
    flags = []
    switches = Switches(home)
    for fid, name, effect in FLAGS:
        held = switches.held(name)
        t = held.since if held is not None else None
        flags.append({"id": fid, "path": FLAG_FILES[name], "present": t is not None, "since": iso(t), "effect": effect})
    flags.append({"id": "tick.lock", "path": "runtime/tick.lock", "present": bool(lock.get("held")),
                  "since": None, "pid": lock.get("pid"), "waiting": lock.get("waiting", 0),
                  "effect": "un passage tient le verrou : un tick régulier saute, un followup attend jusqu'à 5 min"})
    emitters = [
        {"id": "timer", "label": "Minuteur", "how": "guildery-tick.timer (OnCalendar=minutely) → guildery-tick.service → bin/tick",
         "source": "~/.config/systemd/user/guildery-tick.timer", "last": sd.get("timer_last"),
         "state": sd.get("timer_active")},
        {"id": "responder", "label": "Répondeur Discord", "how": "bin/responder : svc start guildery-tick.service",
         "source": "bin/responder", "last": None, "state": sd.get("responder"),
         "note": "Discord coupé (operating/DISCORD_OFF)" if (home / FLAG_FILES["DISCORD_OFF"]).exists() else None},
        {"id": "console", "label": "Console", "how": "bin/console wake() : svc start guildery-tick.service à chaque écriture du Director",
         "source": "bin/console (wake)", "last": None, "state": sd.get("console")},
        {"id": "followup", "label": "Fin de session", "how": "bin/guildery, fin d'un gouverneur, dept-* ou committee : bin/tick --followup",
         "source": "bin/guildery (_finish)", "last": iso(followup), "state": None},
    ]
    # What waits, the orphans first (nobody will move them), then the oldest.
    waiting = sorted(({**i, "queue": q["id"], "step": q["step"]} for q in qs for i in q["items"] if not i.get("residue")),
                     key=lambda i: (not i["orphan"], -i["age_s"]))
    return {
        "taken_at": iso(now),
        "emitters": emitters,
        "pass": {"lock": lock, "step": current_step(home, lock, now), "systemd": sd,
                 "last_decision": drive_state(home), "log": tick_log(home, now)},
        "queues": qs,
        "waiting": waiting,
        "running": running,
        "flags": flags,
        "dry_run": dry_run(home) if dry else {"ran": False, "why": "--no-dry-run"},
        "sources": ["bridge/inbox/*.md", "bridge/inbox/to-*/", "runtime/to-*.spawned", "bridge/outbox/*.md",
                    "runtime/land/", "runtime/improve-queue/", "runtime/spawn-queue/*.json", "runtime/mailboxes/*/",
                    "runtime/sessions/*.json", "runtime/logs/tick.log", "runtime/tick.step", "runtime/drive/state.json",
                    "/proc/locks (runtime/tick.lock)", "operating/PAUSE, NO_BUILD, NO_IMPROVE, DISCORD_OFF",
                    "runtime/quota.hardstop", "departments/roster.json", "systemctl --user show guildery-*",
                    "git for-each-ref refs/heads/improve-*", "bin/tick --dry-run"],
    }


def embed(snap: dict, template: str) -> str:
    data = json.dumps(snap, ensure_ascii=False, indent=1).replace("</", "<\\/")
    page, n = SNAPSHOT_TAG.subn(lambda m: m[1] + "\n" + data + "\n" + m[3], template, count=1)
    if n != 1:
        raise ValueError(f"{TEMPLATE_REL}: no <script id=\"plumbing-snapshot\"> to fill")
    return page


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--home", default=os.environ.get("GUILDERY_HOME") or str(TREE))
    ap.add_argument("--html", metavar="FILE")
    ap.add_argument("--no-dry-run", action="store_true")
    ap.add_argument("--no-systemd", action="store_true")
    a = ap.parse_args()
    snap = snapshot(Path(a.home).resolve(), dry=not a.no_dry_run, systemd=not a.no_systemd)
    json.dump(snap, sys.stdout, ensure_ascii=False, indent=1)
    print()
    if a.html:
        page = embed(snap, (TREE / TEMPLATE_REL).read_text())
        out = Path(a.html)
        tmp = out.with_name(out.name + ".tmp")
        tmp.write_text(page)
        tmp.replace(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
