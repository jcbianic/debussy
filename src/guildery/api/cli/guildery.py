"""bin/guildery: the session control plane (ADR 0009 D26). Every session is started through here so runtime/sessions/
stays true. The arguments, the messages and the exit codes are the bash script's (bin/guildery.bash, kept for a
way back); the work is `guildery.service.sessions.Sessions`.

  ps [-a] [--workers] · spawn <role> [opts] -- <prompt…> · tell <id> -- <message…> · stop <id> · archived <id>
  logs <id> · send <agent> [--thread ID] <message…> · reconcile · help

and, for the supervisor of a run and the cloud watcher, the internal verbs `_watch <id> <pid>`, `_finish <id> <rc>
[runner pid]`, `_reap <id> <runner pid>`, `_cloudwatch <id>`.

Exit 0 done; 1 not found, or the run did not start; 2 invalid (arguments, a refused resume, an unknown agent); 3 refused
(the caller waits and does not retry: a flag file, the quota, a full pool, a chantier queued; a send past its cap);
4 busy (a run of that session goes, a cloud session may still work that branch).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence, TextIO

from guildery.service.sessions import EFFORTS, SessionError, Sessions

USAGE = """guildery ps [-a] [--workers]           running sessions (-a: all; --workers: chantiers only)
guildery spawn <role> [opts] -- <prompt…>
    --model scout|default|slow        AIR model role (default: operating/model-policy.json
                                       for the role, else default)
    --effort low|medium|high|xhigh|max Claude Code's --effort (default: the policy's, else
                                       the model's own: medium on sonnet and opus 5.5)
    --cwd DIR                          working dir (default: guildery home)
    --prompt-file FILE                 read prompt from FILE instead of args
    --budget USD                       per-session cap, Claude Code's --max-budget-usd
                                       (default: conf, builders BUILD_HARD_USD, empty:
                                       none; a resume keeps the previous run's, a
                                       builder's takes the current setting)
    --tools LIST                       the comma-separated tools the session may use
                                       (read,write: Claude Code's Read,Write; a Claude
                                       name passes as is; "": none); default: all
    --alert-usd USD                    past USD, alert the governor once (record
                                       budget_alert), never stop the session; replaces
                                       the cap of a non-builder session
    --force                            spawn even when ahead of weekly pace or with the
                                       5-hour window full, and a chantier without
                                       waiting for SPAWN_GAP_S nor the machine; never
                                       lifts a PAUSE, a quota hard stop, an unknown
                                       quota nor NO_BUILD
    --force-unknown                    spawn even when the quota is unknown
                                       (usage check 4; else QUOTA_UNKNOWN_ALLOW)
    --queued ENTRY                     internal (bin/tick): the start of a waiting
                                       runtime/spawn-queue/ENTRY; held again, it
                                       stays there, not queued twice
    --resume ID                        continue session ID's Claude Code session in
                                       place (its cwd, model and scope unless given;
                                       an omp record's: a new session carrying its
                                       transcript and last result);
                                       refused while a run of it is going: use tell;
                                       refused for a cloud session (exit 2): tell
    --cloud                            a builder in Claude Code's cloud: `claude
                                       --cloud` from --cwd, a checkout whose branch
                                       is on GitHub, the prompt as its first
                                       message. Never held by SPAWN_GAP_S nor the
                                       machine, no budget cap; it ends when the
                                       branch's PR has pr:ready-for-review (done),
                                       a comment starting BLOCKED on its issue (its
                                       PR without one) since the start (done), or
                                       after CLOUD_TIMEOUT_S (failed)
    --thread ID                        the Director conversation this turn serves
                                       (bin/converse): recorded, context watched
    --item KEY                         what the session works on (repeatable):
                                       pr-<n>, issue-<n>, release-<v>, ask-<key>,
                                       proposal-<id>; a --thread's subject is one
    --release V                        the release it works for (v1.3.10)
    --dept ID                          the department it acts for (roster id)
                                       Item, release and department are the
                                       session's scope, kept in its record (the
                                       ledger the console reads); --resume
                                       inherits the previous session's.
    Exit 3: refused, the caller waits and doesn't retry: operating/PAUSE (unless
    the role starts with a PAUSE_ALLOW prefix, or `thread` is listed and it is a
    conversation turn), runtime/quota.hardstop or usage check 3 (the weekly hard
    cap), usage check 4 (quota unknown; QUOTA_UNKNOWN_ALLOW, same form, or
    --force-unknown), operating/NO_BUILD for a chantier, operating/NO_IMPROVE for an
    improve-* (--force and --resume included; no Go queued), operating/RELEASE_OFF/<v>
    for a session of release <v> (the release its record carries; --force and --resume
    included; a conversation turn passes, a session with no known release too), the
    pace without --force.
    Also exit 3, a chantier queued without --force (a chantier started less than
    SPAWN_GAP_S ago, machine_saturation, or other chantiers already waiting there,
    a release-manager-* excepted): it waits in runtime/spawn-queue/ and the tick
    starts it in its turn, oldest first; don't relaunch it.
guildery tell <id> -- <message…>       the Director's message to a session: resumes
                                       it now, or when its current run ends; a
                                       cloud session gets it at once (claude -p --cloud)
guildery stop <id>                     stop a session (SIGTERM its group); a cloud
                                       session: its watcher only, the session goes on
                                       on claude.ai/code until archived there, which
                                       the governor's mail and stderr say, with its URL
guildery archived <id>                 a cloud session archived on claude.ai/code by
                                       the Director: its branch may be started again
guildery logs <id>                     session log / result
guildery send governor <message…>      drop a md message in the governor's mailbox
                                       (the only mailbox read; another agent
                                       without --thread is refused, exit 2)
                                       Signed `from:` the sending session's id:
                                       GUILDERY_SESSION_ID, else the nearest
                                       ancestor process's (omp's eval kernel lacks
                                       it); « director » only from outside any
                                       session
guildery send <agent> --thread ID <message…>
                                       ask <agent> in a Director conversation, as
                                       your department (from inside a session
                                       whose record is missing: its id; never
                                       « director »): a turn of <agent> answers
                                       there (refused past THREAD_AGENT_MAX agent
                                       messages since the Director's last one); its
                                       answer to the governor reaches its mailbox.
                                       Thread gov-<agent>: the governor's own with
                                       <agent>, only it writes there (GOV_THREAD_MAX
                                       a Paris day)
guildery reconcile                     mark sessions whose process died
"""
_AMOUNT = re.compile(r"[0-9]+(\.[0-9]+)?")
_HEADER = "%-8s %-10s %-9s %-7s %-8s %-19s %-16s %s"


class _Usage(Exception):
    def __init__(self, message: str, code: int = 2):
        super().__init__(message)
        self.code = code


def main(argv: Sequence[str], *, home: Path | str, environ: Mapping[str, str] | None = None,
         out: TextIO | None = None, err: TextIO | None = None, sessions: Sessions | None = None) -> int:
    """`home`: the tree this script is part of (its bin/); the state it works on is GUILDERY_HOME's (guildery.conf).
    `sessions`: the service, for a test; otherwise built on the real adapters."""
    out, err = out or sys.stdout, err or sys.stderr
    argv = list(argv)
    verb, rest = (argv[0] if argv else ""), argv[1:]
    if verb in ("", "-h", "--help", "help"):
        out.write(USAGE)
        return 0
    if verb not in _VERBS:
        err.write(f"unknown command: {verb}\n")
        out.write(USAGE)
        return 2
    env = dict(os.environ if environ is None else environ)
    code_root = Path(home)
    if verb == "spawn" and rest[:1] in (["-h"], ["--help"]):
        out.write(USAGE)
        return 0
    try:
        svc = sessions or Sessions.for_tree(code_root, env, warn=lambda text: print(text, file=err))
        return _VERBS[verb](svc, rest, out, err, env, code_root)
    except SessionError as e:
        err.write(f"{e.reason}\n")
        return e.code
    except _Usage as e:
        err.write(f"{e}\n")
        return e.code


# ------------------------------------------------------------------ ps, logs

def _num(x) -> str:
    """A number as jq's tostring prints it."""
    if x is None:
        return "0"
    if isinstance(x, float) and x == int(x):
        return str(int(x))
    return str(x)


def _cell(x) -> str:
    return "" if x is None else str(x)


def _ps(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    every = workers = False
    for a in args:
        if a == "-a":
            every = True
        elif a == "--workers":
            workers = True
        else:
            raise _Usage(f"unknown option: {a}")
    out.write(_HEADER % ("ID", "ROLE", "STATUS", "MODEL", "COST", "STARTED", "SCOPE", "TITLE") + "\n")
    rows = []
    for s in svc.list(settle=False):   # the records as they stand: a read, nothing is written
        r = s.raw
        if not (every or r.get("status") == "running") or (workers and r.get("worker") is not True):
            continue
        items = (r.get("scope") or {}).get("items") or [] if isinstance(r.get("scope"), dict) else []
        rows.append([_cell(r["id"])[:8], _cell(r.get("role")), _cell(r.get("status")), _cell(r.get("model")),
                     _num(r.get("cost_usd") or 0)[:6], _cell(r.get("started_at"))[:19], ",".join(map(str, items)) or "-",
                     _cell(r.get("title"))[:50]])
    for cols in sorted(rows, key=lambda c: "\t".join(c[5:])):
        out.write(_HEADER % tuple(cols) + "\n")
    return 0


def _logs(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    if not args:
        raise _Usage("id required", 1)
    o = svc.output(args[0], steps=0, settle=False)
    out.write(json.dumps(o.session.raw, indent=2, ensure_ascii=False) + "\n")
    tail = svc.control.stderr_tail(o.session.id)
    if tail:
        out.write("--- stderr\n" + tail + "\n")
    return 0


# ------------------------------------------------------------------ spawn

def _spawn(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    if not args:
        raise _Usage("role required", 1)
    role, args = args[0], args[1:]
    if role.startswith("-"):
        raise _Usage("refusing to spawn: role must not start with '-'")
    o: dict = dict(model="", effort="", cwd="", pfile="", budget=None, alert=None, tools=None, force=False, force_unknown=False,
                   resume="", thread="", release="", dept="", queued="", cloud=False)
    items: list = []
    replay: list = []   # the options a queued start replays (bin/tick, bin/spawn-drain)

    def value(i: int) -> str:
        if i + 1 >= len(args):
            raise _Usage(f"{args[i]}: value required", 1)
        return args[i + 1]
    i = 0
    while i < len(args):
        a = args[i]
        step = 2
        if a == "--model":
            o["model"] = value(i); replay += [a, o["model"]]
        elif a == "--effort":
            v = value(i)
            if v not in EFFORTS:
                raise _Usage(f"unknown effort: {v}")
            o["effort"] = v; replay += [a, v]
        elif a == "--cwd":
            v = value(i); o["cwd"] = v; replay += [a, v if v.startswith("/") else f"{os.getcwd()}/{v}"]
        elif a == "--prompt-file":
            o["pfile"] = value(i)
        elif a == "--budget":
            v = value(i)
            try:
                o["budget"] = float(v)
            except ValueError:
                raise _Usage(f"invalid --budget: {v}") from None
            replay += [a, v]
        elif a == "--tools":
            o["tools"] = value(i); replay += [a, o["tools"]]
        elif a == "--alert-usd":
            v = value(i)
            if not _AMOUNT.fullmatch(v):
                raise _Usage(f"invalid --alert-usd: {v}")
            o["alert"] = float(v); replay += [a, v]
        elif a == "--force":
            o["force"] = True; step = 1
        elif a == "--force-unknown":
            o["force_unknown"] = True; replay += [a]; step = 1
        elif a == "--resume":
            o["resume"] = svc.output(value(i), steps=0, settle=False).session.id; replay += [a, o["resume"]]
        elif a == "--thread":
            o["thread"] = value(i); replay += [a, o["thread"]]
        elif a == "--item":
            items.append(value(i)); replay += [a, items[-1]]
        elif a == "--release":
            v = value(i); o["release"] = v.removeprefix("release/"); replay += [a, v]
        elif a == "--dept":
            o["dept"] = value(i); replay += [a, o["dept"]]
        elif a == "--queued":
            o["queued"] = value(i)
        elif a == "--cloud":
            o["cloud"] = True; replay += [a]; step = 1
        elif a == "--":
            i += 1
            break
        else:
            raise _Usage(f"unknown option: {a}")
        i += step
    words = args[i:] if i <= len(args) else []
    if o["pfile"]:
        try:
            prompt = Path(o["pfile"]).read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            raise _Usage(f"{o['pfile']}: {e.strerror}", 1) from None
    else:
        prompt = " ".join(words)
    _refresh_quota(code_root, env)
    s = svc.open(role, prompt, cwd=o["cwd"], model=o["model"], effort=o["effort"], budget_usd=o["budget"], alert_usd=o["alert"],
                 tools=o["tools"], thread=o["thread"], items=tuple(items), release=o["release"], dept=o["dept"], resume=o["resume"],
                 force=o["force"], force_unknown=o["force_unknown"], cloud=o["cloud"], queued=o["queued"], replay=tuple(replay))
    out.write(s.id + "\n")
    return 0


def _refresh_quota(code_root: Path, env: Mapping[str, str]) -> None:
    """`bin/usage` reads the quota, and fetches it when its cache is stale (what `usage check` did for the bash spawn)."""
    try:
        subprocess.run([str(code_root / "bin/usage"), "--json"], capture_output=True, stdin=subprocess.DEVNULL, timeout=60, env=dict(env))
    except (OSError, subprocess.SubprocessError):
        pass


# ------------------------------------------------------------------ the other verbs

def _tell(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    if not args:
        raise _Usage("id required", 1)
    msg_args = args[1:]
    if msg_args[:1] == ["--"]:
        msg_args = msg_args[1:]
    t = svc.tell(args[0], " ".join(msg_args))
    out.write(f"{t.outcome} {t.run if t.outcome == 'resumed' else t.session}\n")
    return 0


def _stop(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    if not args:
        raise _Usage("id required", 1)
    out.write(f"stopped {svc.stop(args[0]).id}\n")
    return 0


def _archived(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    if not args:
        raise _Usage("id required", 1)
    out.write(f"archived {svc.control.archived(args[0])}\n")
    return 0


def _send(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    if not args:
        raise _Usage("agent required", 1)
    to, rest = args[0], args[1:]
    thread = ""
    if rest[:1] == ["--thread"]:
        if len(rest) < 2:
            raise _Usage("thread id required", 1)
        thread, rest = rest[1], rest[2:]
    out.write(svc.control.send(to, " ".join(rest), thread=thread, ppid=os.getppid(), pid=os.getpid()) + "\n")
    return 0


def _reconcile(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    before = {s.id for s in svc.list(settle=False, status="running")}
    svc.list()   # settles what died
    for s in sorted(svc.list(settle=False, status="lost"), key=lambda s: s.id):
        if s.id in before:
            out.write(f"lost {s.id}\n")
    return 0


def _watch(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    svc.control.watch(args[0], int(args[1]))
    return 0


def _finish(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    svc.control.finish(args[0], int(args[1]), int(args[2]) if len(args) > 2 else 0)
    return 0


def _reap(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    svc.control.reap(args[0], int(args[1]))
    return 0


def _cloudwatch(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    svc.control.cloudwatch(args[0])
    return 0


_VERBS: dict[str, Callable] = {
    "ps": _ps, "spawn": _spawn, "tell": _tell, "stop": _stop, "logs": _logs, "send": _send, "reconcile": _reconcile,
    "archived": _archived, "_watch": _watch, "_reap": _reap, "_finish": _finish, "_cloudwatch": _cloudwatch,
}
