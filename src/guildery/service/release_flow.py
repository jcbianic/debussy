"""release_flow: the life of a product release, as the console reads and drives it.

One service for what the console's gateway spread over a dozen modules: the board (`list`), one release
(`view`, `pull`) and the Director's commands on a release (`command`): the plan, a new release, the grill
(answer, "show me", free message), the review's findings, the release's own line (its switch). The reads
are computed from the state files: the GitHub cache `runtime/console-gh.json` (the console's loop writes it),
the plan `operating/release-plan.json`, the archives `bridge/archives/*.release.json`, the conversation
(`bridge/inbox`, `bridge/outbox`), the sessions (`Sessions.list`), the step files (`bridge/grills`,
`bridge/release-reviews`, `bridge/straighten`), the stacks and the make ci queue (`runtime/`). The scans
themselves (bin/grill, bin/release-review, bin/straighten...) are scripts: this service only reads their files.
Reading GitHub again and archiving what was merged is `refresh()` (`_gh_sync.GhSync`: the releases, the auto and deps lots, the roadmap, the
cache file); `pull(..., diff=ctx)` reads a PR's diff from the product's checkout.

Results are plain JSON-shaped dicts named as the contract's views (the gateway validates them); a refused
command raises `ReleaseRefused(code, message, field)`, the caller maps the code to its status
(invalid, conflict, unavailable). Nothing here reads the environment, the system clock or a subprocess:
the ports (store, settings, GitHub, sessions, wake, refresh, departments, policy, clocks) are passed in.
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable
from zoneinfo import ZoneInfo

from guildery.domain.policy import Policy
from guildery.domain.release_model import AUTO_LOT, NATURES, NUMBER, PROVISIONAL, VERSION, parse_name, pr_facts, pr_stage
from guildery.repository.git import Git
from guildery.repository.github import Github, GithubError
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service._gh_sync import GhSync
from guildery.service.sessions import Session, Sessions

PARIS = ZoneInfo("Europe/Paris")
DUPLICATE_S = 30       # the same command again inside this delay: a double click or a stale tab, refused
TITLE_MAX = 200        # RELPRIO_MAX of the v1: a release's direction, a planned release's title
PLAN_MAX = 200
NOTE_MAX = 3000        # RELEASE_NOTE_MAX of the contract
MESSAGE_MAX = 4000     # RELEASE_MESSAGE_MAX
ISSUES_MAX = 12
LATER = "later"
FINDING_ANSWERS = ("fix", "issue", "follow-up", "accept", "dig")   # the v1's choices (/api/review/answer)
FINDING_ALIAS = {"follow-up": "issue"}                              # one button for both: a read says "issue"
NO_AUTO = "un lot (auto ou deps) n'a ni milestone, ni cadrage, ni grill, ni mise au carré, ni notes de release"
NATURE_FR = {"patch": "patch", "minor": "mineure", "major": "majeure"}
SHIP_BASE = "bridge/archives"
BOARD_TTL_S = 20.0     # a computed board is kept this long (until the cache or the plan changes)
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,79}$")
_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
_CTRL = re.compile(r"[\x00-\x1f\x7f]")
_REVIEW_ALIAS = {"issue": "follow-up"}
PROOF_MAX = 300
_VERSION_ARG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$")   # ID of the contract, bounded like one_line(..., 40) of the v1
_HEAD = re.compile(r"^[0-9a-f]{7,40}$", re.I)
_ASK_KEY = re.compile(r"^[0-9a-f]{10}$")
_CHOICE = re.compile(r"^(?:[A-D]|later|other)$")
_DEPT = re.compile(r"^[a-z][a-z0-9_-]{0,19}$")
_MAIL_THREAD = re.compile(r"^[a-z][a-z0-9]*-[\w.\-]{1,70}$")
ASK_NOTE_MAX = 3000
BRIEF_MAX = 2000       # the remark made to the reader
MAIL_MAX = 4000        # a message: refusing beats cutting it silently
VERDICTS = ("approve", "changes", "question", "hold", "proof")
_PROOF_LINE = re.compile(r"(?im)^[ \t>*_-]*preuve[*_]*[ \t]*:[ \t]*(.*?)[ \t*_]*$")   # the `preuve:` line, emphasis and a list marker tolerated
_PROOF_AXES = {"thème": ["clair", "sombre"], "langue": ["fr", "en"], "appareil": ["desktop", "mobile"]}   # operating/proofs.json's `axes`, when it has none
KINDS = ("release-plan-add", "release-plan-order", "release-new", "grill-answer", "grill-visual", "grill-message",
         "review-answer", "line-set", "pr-verdict", "ship-merge", "ask-answer", "ask-brief", "mail-send")   # the command kinds `command` serves


class ReleaseRefused(Exception):
    """A command that wrote nothing: `code` is invalid, conflict or unavailable."""

    def __init__(self, code: str, message: str, field_: str | None = None):
        super().__init__(message)
        self.code, self.message, self.field = code, message, field_


@dataclass
class _Board:
    """What the page needs of the open releases, computed from the state files: `views` the open releases' views (in the
    cache's order), `proposals` the names the next release of each nature would take, `talk` the grill's free conversation
    per release, `stage` a PR's step on the board, `pull_facts` what the console knows of a PR (step, reason, verdict, sessions, demos)."""
    views: dict[str, dict] = field(default_factory=dict)
    proposals: dict | None = None
    talk: dict[str, list[dict]] = field(default_factory=dict)
    stage: Callable[[dict], str | None] = lambda p: None
    pull_facts: Callable[[dict], dict] = lambda p: {}


def _one_line(s: Any, n: int = 160) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


def _clean(s: Any, n: int = 4000) -> str:
    return str(s or "").replace("\r", "").strip()[:n]


def _names(labels: Any) -> list[str]:
    return [x["name"] if isinstance(x, dict) else str(x) for x in labels or []]


def _invalid(message: str, field_: str | None = None) -> ReleaseRefused:
    return ReleaseRefused("invalid", message, field_)


def _conflict(message: str) -> ReleaseRefused:
    return ReleaseRefused("conflict", message)


class ReleaseFlow:
    """Public verbs: list, view, pull, lines, command (the kinds it serves are `KINDS`), refresh and forget."""

    def __init__(self, store: StateStore, settings: Settings, github: Github, sessions: Sessions, *, home: Path | str, repo: str,
                 policy: Policy, departments: Callable[[], Iterable[str]], wake: Callable[[], None], refresh: Callable[[], str] | None = None,
                 git: Git | None = None, clock: Callable[[], datetime] | None = None, monotonic: Callable[[], float] | None = None):
        self._store, self._settings, self._github, self._sess = store, settings, github, sessions
        self._home, self._repo = Path(home), repo
        self._runtime = self._home / "runtime"
        self._policy, self._departments, self._wake = policy, departments, wake
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._mono = monotonic or _no_clock
        self._memo: dict[tuple, tuple[float, Any]] = {}   # the board (by the cache's and the plan's stamps), a shape gate's reads of GitHub
        self._lock = threading.Lock()         # one write at a time, and the duplicate guard with it
        self._launch = threading.Lock()       # one launch of a release at a time (GitHub calls can be long)
        self._merging = threading.Lock()      # one merge at a time, and only it: the other commands do not wait for it
        self._recent: dict[tuple, float] = {}
        inklyne = settings.get("INKLYNE_DIR")
        self._sync = GhSync(store, settings, github, git if git is not None else Git(inklyne, timeout=90) if inklyne else None, home=self._home,
                            repo=repo, sessions=self._sessions, ci_runs=self._ci_runs, departments=departments, wake=wake, forget=self.forget,
                            clock=self._clock, monotonic=monotonic)
        self._refresh = refresh or (lambda: self.refresh())
        self._handlers: dict[str, Callable[[dict], dict]] = {
            "release-plan-add": self._plan_add, "release-plan-order": self._plan_order, "release-new": self._new,
            "grill-answer": self._grill_answer, "grill-visual": self._grill_visual, "grill-message": self._grill_message,
            "review-answer": self._review_answer, "line-set": self._line_set, "pr-verdict": self._pr_verdict, "ship-merge": self._ship_merge,
            "ask-answer": self._ask_answer, "ask-brief": self._ask_brief, "mail-send": self._mail_send,
        }

    # ------------------------------------------------------------------ verbs

    def command(self, kind: str, payload: dict) -> dict:
        """Run one release command; the receipt's fields (`task`). Raises ReleaseRefused, writing nothing."""
        handler = self._handlers.get(kind)
        if handler is None:
            raise ReleaseRefused("unsupported", f"commande de release non servie ({kind})")
        return handler(payload)

    def list(self) -> dict:
        """The board: {base, next, releases}: the shipped (oldest first), the open ones, then the planned."""
        return self._board(self._open())[0]

    def view(self, ident: str) -> dict | None:
        """One release: its row and its sections (scope, grill, build, review, straighten, ci, notes, ship, facts);
        a shipped or planned one has no live view (post-mortem and cost from its archive). None: unknown."""
        board = self._open()
        listing, plan = self._board(board)
        row = next((r for r in listing["releases"] if r["id"] == ident), None)
        if not row:
            return None
        view = board.views.get(ident)
        if view is None:
            arch = next((a for a in self._archives() if a["version"] == ident), None)
            out: dict = {"row": row}
            if arch:
                sessions = arch.get("sessions") or {}
                out["postmortem"] = {"archivedAt": arch.get("archived_at"),
                                     "written": (self._home / SHIP_BASE / f"{ident}.json").is_file()}
                out["facts"] = {"costUsd": round(float(sessions.get("cost_usd") or 0), 2), "sessions": int(sessions.get("count") or 0)}
            return out
        return {"row": row, **self._sections(ident, view, board)}

    def pull(self, ident: str, n: int, *, diff: str | None = None) -> dict | None:
        """One PR of an open release (None when it is not one of its PRs): the PR, its reason, CI, TL;DR, review,
        Director's verdict, sessions, demos, stack and the issues it answers. With `diff` (`3`, `fn` or `all`: the context lines), its patch instead,
        read from the product's checkout: {n, sha, base, ctx, files: [{path, status, additions, deletions, hunks}]} or {error}."""
        board = self._open()
        view = board.views.get(ident)
        p = next((x for x in (view or {}).get("prs") or [] if x.get("number") == n), None)
        if not p:
            return None
        if diff is not None:
            return self._sync.diff(n, diff)
        f = board.pull_facts(p)
        rev = p.get("review") or {}
        v = f.get("verdict")
        wanted = set(p.get("issues") or [])
        why = [{"n": i["number"], "title": i.get("title") or "", "reason": [str(x) for x in i.get("reason") or []]}
               for i in view.get("issues") or [] if isinstance(i, dict) and i.get("number") in wanted]
        media = [{"path": d["path"], "kind": d["kind"]} for d in f.get("demos") or []]
        return {
            "release": ident, "pull": self._pull(p, board), "reasonKey": f.get("key"),
            "reasonArgs": {k: x for k, x in (f.get("args") or {}).items() if x is not None},
            "ci": p.get("ci") if p.get("ci") in ("ok", "pending", "failing") else None,
            "ciFailing": [str(x) for x in p.get("ci_failing") or [] if x] or None,
            "tldr": p.get("tldr") or None, "size": p.get("size") or None,
            "review": {"verdict": rev.get("verdict") or "", "at": rev.get("at"), "url": rev.get("url"),
                       "needsFixes": True if rev.get("needs_fixes") else None,
                       "baseBlocked": True if rev.get("base_blocked") else None, "baseWait": rev.get("base_wait") or None} if rev else None,
            "verdict": {"kind": v["verdict"], "at": v.get("at") or "", "handled": bool(v.get("handled"))} if v else None,
            "sessions": [{"id": str(s.get("id") or ""), "role": s.get("role") or "", "status": s.get("status") or "",
                          "startedAt": s.get("started_at")} for s in f.get("sessions") or []],
            "demos": media or None, "stackedOn": p.get("stacked_on") if isinstance(p.get("stacked_on"), int) else None,
            "whyIssues": why or None,
        }

    def refresh(self, wait: bool = True) -> str:
        """Read GitHub again: the releases, the auto and deps lots, the roadmap; park what was merged into main; rewrite `runtime/console-gh.json`.
        The error of the read, "" when it succeeded (the last good file is then kept). A read already under way: `wait` makes this one follow it,
        otherwise it answers "" at once (the loop's read is not queued)."""
        return self._sync.refresh(wait)

    def forget(self) -> None:
        """Forget what was computed (the next read recomputes it): a test, or a write that changes what a read shows."""
        self._memo.clear()

    # ------------------------------------------------------------- what the console knows
    # Read from the state files (the v1 console computed them in memory): the board is memoized BOARD_TTL_S (a list computes
    # every open release's view: the grill of a big release weighs 58 questions), keyed by the GitHub cache's and the plan's stamps.

    def _stamp_of(self, rel: str) -> float:
        try:
            return (self._home / rel).stat().st_mtime
        except OSError:
            return 0.0

    def _remember(self, key: tuple, ttl: float, make: Callable[[], Any]) -> Any:
        """`make()`, kept `ttl` seconds under `key`; a None result (a failed read) is not kept."""
        now = self._clock().timestamp()
        hit = self._memo.get(key)
        if hit and now - hit[0] < ttl:
            return hit[1]
        val = make()
        if val is not None:
            self._memo[key] = (now, val)
        return val

    def _open(self) -> _Board:
        key = ("board", self._stamp_of("runtime/console-gh.json"), self._stamp_of("operating/release-plan.json"))
        for k in [k for k in self._memo if k[0] == "board" and k != key]:
            del self._memo[k]
        return self._remember(key, BOARD_TTL_S, self._compute)

    def _compute(self) -> _Board:
        d = self._store.read("runtime/console-gh.json")
        raw = d["gh"] if isinstance(d, dict) and isinstance(d.get("gh"), list) else []
        msgs, sess, stks = self._messages(), self._sessions(), self._stacks()
        running = {s["role"] for s in sess if s["status"] == "running"}
        views: dict[str, dict] = {}
        for rel in raw:
            try:
                view = self._view(rel, msgs, stks, running, sess, raw)
            except Exception:   # a release whose view fails does not remove the others: it is absent, the v1 shows it in error
                continue
            views[view["version"]] = view
        live = [s for s in sess if s["status"] == "running"]
        verdicts, demos = self._pr_verdicts(msgs), self._demos()
        return _Board(views=views, proposals=((d.get("newrel") if isinstance(d, dict) else None) or {}).get("proposals") or None,
                      talk=self._talk(msgs, set(views)), stage=lambda p: pr_stage(p, live, verdicts, demos)[0],
                      pull_facts=lambda p: pr_facts(p, live, verdicts, demos))

    def _messages(self) -> list[dict]:
        """Every conversation message, the Director's (inbox) and the Guildery's (outbox), oldest first. An inbox message `from:` a
        department (one asking another in a thread) is the Guildery's; `inbound` marks what waits for a turn until handled."""
        inbox, outbox = self._home / "bridge/inbox", self._home / "bridge/outbox"
        boxes = [(inbox, "director", False), (inbox / "processed", "director", True), (outbox, "guildery", False), (outbox / "sent", "guildery", True)]
        boxes += [(d, "director", False) for d in sorted(inbox.glob("to-*"))]   # waiting for a head
        out = []
        for d, who, handled in boxes:
            for p in d.glob("*.md") if d.is_dir() else ():
                try:
                    mtime = p.stat().st_mtime
                except OSError:
                    continue
                meta, body = StateStore.frontmatter(self._store.read(p))
                at = _ts(meta["at"]) if meta.get("at") else None
                inbound, sender = who == "director", who
                if inbound and meta.get("from", "director") != "director":
                    sender = "guildery"
                out.append({"who": sender, "handled": handled, "mtime": mtime, "inbound": inbound, "at": _iso(at.timestamp() if at else mtime),
                            "thread": meta.get("thread", "") or "dept-governor", "body": body.strip(),
                            **{k: meta.get(k, "") for k in ("message_id", "reply_to", "pr", "verdict", "proof", "grill", "question", "review",
                                                            "finding", "scope", "covers", "answer", "to", "from")}})
        out.sort(key=lambda m: m["mtime"])
        return out

    def _sessions(self) -> list[dict]:
        """The sessions' records, newest first, as the page reads them: a record that declared no scope has one guessed from its
        thread or its role."""
        out = []
        for s in self._sess.list(settle=False):
            sc = dict(s.scope)
            dept, item = self._policy.role_scope(s.role)
            if not sc.get("items"):
                subj = s.thread and _subject(s.thread)
                sc["items"] = [subj] if subj and not subj.startswith("dept-") else [item] if item else []
            if not sc.get("dept"):
                sc["dept"] = dept
            out.append({"id": s.id, "role": s.role, "status": s.status, "started_at": s.started_at or None, "ended_at": s.ended_at, "cwd": s.cwd,
                        "release": s.release or None, "cost_usd": s.cost_usd, "worker": s.worker, "scope": sc})
        return out

    def _stacks(self) -> list[dict]:
        out = []
        for env in sorted((self._runtime / "stacks").glob("*/env")):
            d = env.parent
            vals = dict(l.partition("=")[::2] for l in self._store.read(env).splitlines() if "=" in l)
            st = self._store.read(d / "status.json")
            out.append({"slug": d.name, "release": vals.get("RELEASE"), "branch": vals.get("BRANCH"), "fe_port": vals.get("FE_PORT"),
                        **(st if isinstance(st, dict) else {"status": "new"}),
                        "deployed": self._store.read(d / "deployed").strip()[:8], "want": self._store.read(d / "want").strip() or None})
        return out

    @staticmethod
    def _pr_verdicts(msgs: list[dict]) -> dict:
        """His last verdict per PR number (as a string), a proof request apart (it never takes a verdict's place)."""
        out = {}
        for m in msgs:   # oldest first: the last one counts
            if m["pr"] and m["verdict"] and m["verdict"] != "proof":
                out[m["pr"]] = {"verdict": m["verdict"], "at": m["at"], "handled": m["handled"]}
        return out

    def _demos(self) -> list[dict]:
        """The media under bridge/review/ (not their `src-*` build sources), with the PR or issue number their name says."""
        root, out = self._home / "bridge/review", []
        for p in root.rglob("*") if root.is_dir() else ():
            rel = p.relative_to(root)
            kind = DEMO_EXT.get(p.suffix.lower())
            if not p.is_file() or not kind or p.name == "README.md" or any(d.startswith(("src-", "__")) for d in rel.parts[:-1]):
                continue
            num = re.search(r"(?:^|[-_])(?:pr|issue)-?(\d{3,5})(?=\D|$)", p.stem, re.I)
            out.append({"path": str(p.relative_to(self._home)), "kind": kind, "num": int(num.group(1)) if num else None})
        return out

    @staticmethod
    def _talk(msgs: list[dict], versions: set) -> dict[str, list[dict]]:
        """The free conversation of each release's grill (threads `grill-<version>[-YYYYmmdd-HHMMSS]`), oldest first."""
        out: dict[str, list[dict]] = {}
        for x in msgs:
            subj = _subject(x.get("thread") or "")
            if not subj.startswith("grill-") or subj[6:] not in versions:
                continue
            body = (x.get("body") or "").split(IDEA_TAIL)[0].strip()
            if body:
                me = x.get("who") == "director"
                out.setdefault(subj[6:], []).append({"from": "director" if me else x.get("from") or x.get("to") or "", "at": x.get("at") or "",
                                                     "text": body if len(body) <= 2000 else body[:2000].rstrip() + "…", "me": me})
        return out

    # ------------------------------------------------------------- one release's view

    def _doc(self, folder: str, version: str, items: str) -> dict | None:
        """A step's document, or None (not written yet, unreadable, or without its `items` list)."""
        doc = self._store.read(f"{folder}/{version}.json")
        return doc if isinstance(doc, dict) and isinstance(doc.get(items), list) else None

    def _step_files(self, folder: str, version: str) -> dict:
        """`requested` (when its request file stands) and `failed` (its text) of a step."""
        d = self._home / folder
        return {"requested": self._store.read(d / f"{version}.request").strip() if (d / f"{version}.request").exists() else None,
                "failed": self._store.read(d / f"{version}.failed").strip()}

    def _queued(self) -> list[dict]:
        """The make ci requests waiting, in the order the worker takes them (front first, then a release's, a deps lot's, an auto lot's, ci-fast)."""
        def order(r: dict) -> tuple:
            ns = str(r.get("id") or "").split("-", 1)[0]
            at = r.get("front_at")
            at = at if isinstance(at, int) and at > 0 else 0
            return (0 if at else 1, -at, next((i for i, k in enumerate(FULL_KINDS) if r.get(k)), len(FULL_KINDS)), int(ns) if ns.isdigit() else 0)
        rows = (self._store.read(p) for p in (self._runtime / "verify/queue").glob("*.json"))
        return sorted((r for r in rows if r), key=order)

    def _failed_checks(self, r: dict) -> list[str]:
        """A finished run's checks in failure: from its ledger, else its own [FAIL] lines, else what the request carries."""
        led = None
        try:
            text = Path(r.get("ledger")).read_text(errors="replace")
            led = {"result": "", "checks": {}}
            for line in text.splitlines():
                k, sep, val = line.partition("=")
                if sep and k.startswith("check_"):
                    led["checks"][k[6:]] = val.partition("|")[0]
                elif sep and k == "result":
                    led["result"] = val
        except (OSError, TypeError):
            pass
        if led and led["result"] == r.get("status"):
            return [c for c, state in led["checks"].items() if state == "FAIL"]
        failed = [f["check"] for f in r.get("failed") or []]
        if r.get("status") == "red" and not failed and r.get("output_log"):
            last: dict[str, str] = {}
            for line in self._store.read(Path(r["output_log"])).splitlines():
                if m := _STATE_LINE.fullmatch(line):
                    last[m[2]] = m[1]
            failed = [re.sub(r"[^a-z0-9]+", "-", n.lower()).rstrip("-") for n, st in last.items() if st == "FAIL"]
        return failed

    def _ci_runs(self, branch: str) -> list[dict]:
        """Every full make ci of a release or an auto lot, newest first: the queue's results (`release`/`auto`/`deps` key) and the
        ledgers import-full copied from that branch."""
        kind, key = branch.split("/", 1)   # release/<x.y.z> or auto/<date>
        res = self._runtime / "verify/results"
        rows = []
        for p in [*res.glob(f"*-{kind}-{key}-*.json"), *res.glob("full-*.json")]:
            r = self._store.read(p)
            if not isinstance(r, dict) or r.get("mode") != "full" or not (r.get(kind) == key or (r.get("source") == "ledger" and r.get("branch") == branch)):
                continue
            rows.append({k: r.get(k) for k in ("id", "sha", "status", "source", "finished_at", "wait_s", "duration_s", "reason")}
                        | {"failed": self._failed_checks(r), "prep": r.get("prep")})
        return sorted(rows, key=lambda x: _ts(x["finished_at"]) or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

    def _lot_closed(self, v: str) -> dict | None:
        """The closing of a lot (its .closed marker): {by: seuil|director, at}; None while it is open. An unreadable marker still closes it."""
        p = self._runtime / f"auto-lots/{v}.closed"
        if not p.exists():
            return None
        try:
            d = json.loads(self._store.read(p))
        except ValueError:
            d = {}
        d = d if isinstance(d, dict) else {}
        return {"by": d.get("by") if d.get("by") in ("seuil", "director") else "seuil", "at": str(d.get("at") or "")}

    def _ci_pending(self, rel: dict, lot_sess: list[dict]) -> dict | None:
        """A lot's make ci under way, {state, since, sha}: `running` in the queue's slot, `queued`, else `builder` while a session of the
        lot runs and no run is green on the head. None: nothing runs."""
        kind, key = rel["branch"].split("/", 1)
        cur = self._store.read("runtime/verify/current.json")
        if isinstance(cur, dict) and cur.get(kind) == key:
            return {"state": "running", "since": cur.get("started_at"), "sha": cur.get("sha") or ""}
        if q := next((r for r in self._queued() if isinstance(r, dict) and r.get(kind) == key), None):
            return {"state": "queued", "since": q.get("requested_at"), "sha": q.get("sha") or ""}
        head = rel.get("head") or ""
        if lot_sess and not any(head and r["sha"] == head and r["status"] == "green" for r in rel.get("ci_runs") or []):
            return {"state": "builder", "since": min((s.get("started_at") or "" for s in lot_sess), default="") or None, "sha": head}
        return None

    def _ci_requested(self, rel: dict, runs: list[dict]) -> str | None:
        """When the release's final make ci was asked for and has not run since: his request on the head he saw, until a run of `runs`
        finished after it; else when the queue's run of it, waiting or running, was requested."""
        req = self._store.read(f"bridge/straighten/{rel['version']}.ci.json")
        at = _ts(req.get("at")) if isinstance(req, dict) and req.get("head") == rel.get("head") else None
        if at and not any((_ts(r.get("finished_at")) or at) > at for r in runs):
            return req["at"]
        cur = self._store.read("runtime/verify/current.json")
        pending = [r for r in [*self._queued(), cur] if isinstance(r, dict) and r.get("release") == rel["version"]]
        return pending[0].get("requested_at") if pending else None

    def _final_ci_on(self, v: str, head: str) -> bool:
        """The release's final make ci asked on `head`: queued, in the slot or answered."""
        if not head:
            return False
        vd = self._runtime / "verify"
        if any(next((vd / q).glob(f"*-release-{v}-{head[:8]}.json"), None) for q in ("queue", "results")):
            return True
        cur = self._store.read(vd / "current.json")
        return isinstance(cur, dict) and cur.get("release") == v and cur.get("sha") == head

    def _notes_left(self, rel: dict) -> list[dict]:
        """The commits since the notes' last edit he hasn't said they cover (by PR number, a rebase keeps it, or sha)."""
        after = ((rel.get("ship_facts") or {}).get("notes") or {}).get("after") or []
        got = self._store.read("operating/release-notes-ok.json")
        ok = ((got.get("releases") if isinstance(got, dict) else None) or {}).get(rel["version"]) or {}
        return [c for c in after if c["pr"] not in (ok.get("prs") or []) and c["sha"] not in (ok.get("shas") or [])]

    def _shape(self, version: str, validated: datetime | None, doc: Any, ans: dict) -> dict:
        """The shape gate of a release (see `_shape_gate`): the shaper's verdicts, and the milestone's open issues from GitHub."""
        applies = bool(validated and validated > SHAPE_GATE_SINCE)
        issues = self._open_issues(version) if applies else None
        verdicts: dict[int, str] = {}
        if applies and issues is not None:
            files = sorted((self._home / "bridge/meetings").glob("*/shape-*.md"), key=lambda p: (p.parent.name, p.stat().st_mtime, p.name))
            for p in files:
                for m in GRID_LINE.finditer(self._store.read(p)):
                    verdicts[int(m[1])] = m[2]
        return _shape_gate(validated, issues, verdicts, doc, ans)

    def _open_issues(self, version: str) -> list[int] | None:
        """The open issues of a release's milestone, None when GitHub cannot say (kept MEMO_S seconds)."""
        def read():
            try:
                ms = next((m["title"] for m in self._github.api(f"repos/{self._repo}/milestones?state=all&per_page=100")
                           if m["title"].lstrip("v") == version), "") if self._repo else ""
                return sorted(i["number"] for i in self._github.issues(milestone=ms, fields="number", limit=500)) if ms else None
            except (GithubError, TypeError, KeyError):
                return None
        return self._remember(("issues", version), MEMO_S, read)

    def _view(self, rel: dict, msgs: list[dict], stks: list[dict], running: set, sess: list[dict], others: list[dict]) -> dict:
        """One release as the page shows it: GitHub's row of it and each step's view (a lot: its review and its Livraison only)."""
        v, now = rel["version"], self._clock()
        rs = _release_sessions(rel, sess)
        facts = {"cost_usd": rs["cost_usd"], "count": rs["count"]}
        if rel.get("kind") == "deps":   # a deps lot: its PR and its Livraison only, its make ci read live
            rel = rel | {"ci_runs": self._ci_runs(rel["branch"])}
            rel = rel | {"ci_pending": self._ci_pending(rel, [s for s in sess if s["status"] == "running" and s.get("role") == f"deps-{rel['month']}"])}
            return rel | {"review": {}, "ship": _deps_ship_view(rel, now), "facts": facts,
                          "opened_at": next((p["created"] for p in rel["prs"] if p.get("created")), None)}
        doc = self._doc("bridge/release-reviews", v, "findings")
        auto = None
        if rel.get("kind") == "auto" and doc:   # a skipped round of the lot's review
            try:
                auto = json.loads(self._store.read(f"bridge/release-reviews/{v}.auto") or "null")
            except ValueError:
                pass
        rv = _review_view(rel, doc, _answers(msgs, "review", v, "finding"), auto) | self._step_files("bridge/release-reviews", v)
        if rel.get("kind") == "auto":   # a lot: closed by its marker, its make ci read live
            lot_sess = [s for s in sess if s["status"] == "running" and s.get("release") == rel["branch"]]
            rel = rel | {"closed": self._lot_closed(v), "ci_runs": self._ci_runs(rel["branch"])}
            rel = rel | {"ci_pending": self._ci_pending(rel, lot_sess)}
            return rel | {"review": rv, "ship": _lot_ship_view(rel, rv, running, now), "facts": facts, "opened_at": rel["date"]}
        stk = next((s for s in stks if s.get("branch") == rel["branch"]), None)
        gdoc = self._doc("bridge/grills", v, "questions")
        gans = _answers(msgs, "grill", v, "question")
        wf = self._home / f"bridge/grills/{v}.waived"
        waived = (self._store.read(wf).strip() or "levé par le Directeur") if wf.exists() else ""   # his waiver of the grill (his reason)
        gversion = str((gdoc or {}).get("version") or "")
        # when he first validated the scope (his later re-validations don't move it)
        agreed = [t for m in msgs if m.get("scope") == gversion and m["answer"] == "agree" and m["inbound"] and m["who"] == "director" and (t := _ts(m["at"]))]
        validated = min(agreed, default=None) if VERSION.fullmatch(gversion) else None
        gate = _grill_gate(gdoc, gans, waived, lambda: self._shape(gversion, validated, gdoc, gans))
        grill = {"doc": gdoc, "answers": gans, "follow": _follow(msgs, "grill", v), "gate": gate} | self._step_files("bridge/grills", v)
        straight = _straight_view(rel, stk, rv, lambda: self._final_ci_on(v, rel.get("head") or "")) | self._step_files("bridge/straighten", v)
        views = {"scope": _scope_view(rel, msgs, others), "grill": grill, "review": rv, "straight": straight}
        runs = self._ci_runs(rel["branch"])
        prio = (self._store.read("operating/release-priorities.json") or {}).get("releases") or {}
        return rel | {"priority": {"text": (prio.get(v) or {}).get("text", ""), "updated_at": (prio.get(v) or {}).get("updated_at")}, **views,
                      "ship": _ship_view(rel, views, running, self._notes_left(rel), self._settings.get("INKLYNE_DIR"), now),
                      "ci_runs": runs, "ci_requested": self._ci_requested(rel, runs), "facts": facts, "opened_at": self._opened_at(v, rel, msgs, rs)}

    @staticmethod
    def _opened_at(v: str, rel: dict, msgs: list[dict], rs: dict) -> str | None:
        """When a release opened: the first message of its cadrage (scope-<v>), else its first recorded session, else its milestone's creation."""
        return min((m["at"] for m in msgs if _subject(m["thread"]) == f"scope-{v}"), default=None) or rs["first"] or (rel.get("milestone") or {}).get("created")


    # ------------------------------------------------------------- the board

    def _board(self, board: _Board) -> tuple[dict, dict]:
        plan = self._plan()
        rows = []
        for ver, view in board.views.items():
            rows.append(self._row(view, len(rows), plan))
        archived = self._archives()
        keep = {r["id"] for r in rows}
        rows += [self._shipped_row(a, len(rows) + i) for i, a in enumerate(archived[-5:]) if a["version"] not in keep]
        rows += self._planned_rows(plan, len(rows), board.proposals)
        rows = self._ordered(rows, plan)
        base = next((r["version"] for r in reversed(rows) if r["status"] == "shipped" and r["kind"] == "release"), None)
        return {"base": base, "next": board.proposals or None, "releases": rows}, plan

    def _plan(self) -> dict:
        d = self._store.read("operating/release-plan.json")
        return d if isinstance(d, dict) else {}

    def _archives(self) -> list[dict]:
        rows = []
        for p in sorted((self._home / SHIP_BASE).glob("*.release.json")):
            rec = self._store.read(p)
            if isinstance(rec, dict) and rec.get("kind") in (None, "release") and rec.get("version"):
                rows.append(rec)
        rows.sort(key=lambda r: (r.get("merged_main") or {}).get("mergedAt") or r.get("archived_at") or "")
        return rows

    @staticmethod
    def _budget(plan: dict, ident: str) -> dict | None:
        b = (plan.get("budgets") or {}).get(ident)
        return {"usd": float(b["usd"]), "days": int(b["days"])} if isinstance(b, dict) and {"usd", "days"} <= b.keys() else None

    @staticmethod
    def _counts(issues: list, prs: list, merged_flag: bool = False) -> dict:
        return {"issues": len(issues), "issuesClosed": sum(1 for i in issues if i.get("state") == "CLOSED"), "prs": len(prs),
                "prsMerged": sum(1 for p in prs if p.get("state") == "MERGED" or (merged_flag and p.get("merged")))}

    def _row(self, view: dict, order: int, plan: dict) -> dict:
        kind = view.get("kind") or "release"
        ver = view["version"]
        prs, issues = view.get("prs") or [], view.get("issues") or []
        direction = ((view.get("priority") or {}).get("text") or "").strip()
        shipped = bool(view.get("merged_main"))
        gates = self._gates(view) if kind == "release" else []
        nat = (parse_name(ver) or _NoName).nature if kind == "release" else ""
        return {
            "id": ver, "kind": kind, "status": "shipped" if shipped else "running", "version": ver, "branch": view.get("branch"),
            "type": nat if nat in ("patch", "minor", "major") else None,
            "title": direction or ((view.get("milestone") or {}).get("title")) or ver, "direction": direction or None,
            "openedAt": view.get("opened_at"), "head": view.get("head") or None, "budget": self._budget(plan, ver),
            "spentUsd": round(float((view.get("facts") or {}).get("cost_usd") or 0), 2) or None,
            "order": order, "pinned": True, "counts": self._counts(issues, prs),
            "gates": gates, "waiting": sum(g.get("waiting") or 0 for g in gates if g["status"] == "you") or sum(1 for g in gates if g["status"] == "you"),
        }

    def _shipped_row(self, rec: dict, order: int) -> dict:
        ver = rec["version"]
        prs, issues = rec.get("prs") or [], rec.get("issues") or []
        nat = (parse_name(ver) or _NoName).nature
        direction = (rec.get("priority") or "").strip()
        return {
            "id": ver, "kind": "release", "status": "shipped", "version": ver, "branch": rec.get("branch"),
            "type": nat if nat in ("patch", "minor", "major") else None,
            "title": direction or ((rec.get("milestone") or {}).get("title")) or ver, "direction": direction or None,
            "shippedAt": (rec.get("merged_main") or {}).get("mergedAt") or rec.get("archived_at"),
            "spentUsd": round(float((rec.get("sessions") or {}).get("cost_usd") or 0), 2) or None, "order": order, "pinned": True,
            "counts": self._counts(issues, prs, merged_flag=True), "gates": [], "waiting": 0,
        }

    def _planned_rows(self, plan: dict, start: int, proposals: dict | None) -> list[dict]:
        rows = []
        for i, p in enumerate(plan.get("planned") or []):
            if not isinstance(p, dict) or not p.get("id") or p.get("type") not in ("patch", "minor", "major"):
                continue
            rows.append({
                "id": p["id"], "kind": "release", "status": "planned", "version": (proposals or {}).get(p["type"]) or "?",
                "provisional": True, "type": p["type"], "title": p.get("title") or p["id"], "direction": p.get("direction") or None,
                "budget": self._budget(plan, p["id"]), "order": start + i, "pinned": False,
                "counts": {"issues": 0, "issuesClosed": 0, "prs": 0, "prsMerged": 0}, "gates": [], "waiting": 0})
        return rows

    @staticmethod
    def _ordered(rows: list[dict], plan: dict) -> list[dict]:
        """The shipped first (oldest first), then the open ones in the v1's order (pinned), then the planned in the
        plan's `order`, else their creation order."""
        shipped = [r for r in rows if r["status"] == "shipped"]
        running = [r for r in rows if r["status"] == "running"]
        planned = [r for r in rows if r["status"] == "planned"]
        want = [x for x in (plan.get("order") or []) if isinstance(x, str)]
        planned.sort(key=lambda r: (want.index(r["id"]) if r["id"] in want else len(want), r["order"]))
        out = [*shipped, *running, *planned]
        for i, r in enumerate(out):
            r["order"] = i
            r["pinned"] = r["status"] != "planned"
        return out

    # ----------------------------------------------------------------- gates

    @staticmethod
    def _gate(id_: str, status: str, done: int = 0, total: int = 0, waiting: int | None = None, reason: str | None = None) -> dict:
        progress = 1.0 if status == "done" else (done / total if total else 0.0)
        return {"id": id_, "status": status, "progress": round(min(1.0, progress), 3), "done": done, "total": total,
                "waiting": waiting or None, "reason": (reason or None) and reason[:300]}

    @staticmethod
    def _settled(answer: Any) -> bool:
        return bool(answer) and (answer.get("answer") or "") not in ("", LATER)

    def _gates(self, view: dict) -> list[dict]:
        """The pipeline's gates from the v1's view. The `ship.checks` say the level (ok/warn/bad), the v1 says what is left;
        no gate is invented: publication and incidents have no source."""
        gate = self._gate
        checks = {c["id"]: c for c in (view.get("ship") or {}).get("checks", [])}
        lvl = lambda cid: (checks.get(cid) or {}).get("level")   # noqa: E731
        reason = lambda cid: (checks.get(cid) or {}).get("label") or ""   # noqa: E731
        scope, grill, rev, straight = view.get("scope") or {}, view.get("grill") or {}, view.get("review") or {}, view.get("straight") or {}
        agreed = scope.get("agreed")
        out: list[dict] = []
        issues = scope.get("issues") or []
        out.append(gate("scope", "done" if lvl("scope") == "ok" else "you", len((agreed or {}).get("covers") or []), len(issues), reason=reason("scope")))
        opening = grill.get("gate") or {}
        qs = (grill.get("doc") or {}).get("questions") or []
        high = [q for q in qs if q.get("stakes") == "high"]
        ans = grill.get("answers") or {}
        open_high = [q for q in high if not self._settled(ans.get(q["id"]))]
        if not agreed:
            out.append(gate("grill", "locked", reason="le cadrage n'est pas validé"))
        else:
            out.append(gate("grill", "done" if opening.get("open") else "you", len(high) - len(open_high), len(high),
                            waiting=0 if opening.get("open") else len(open_high), reason=opening.get("reason")))
        prs = view.get("prs") or []
        merged = sum(1 for p in prs if p.get("state") == "MERGED")
        integrated = bool(rev.get("integrated"))
        out.append(gate("build", "done" if integrated else "active", merged, len(prs), reason=reason("build")))
        doc = rev.get("doc") or {}
        findings = doc.get("findings") or []
        ra = rev.get("answers") or {}
        unanswered = [f for f in findings if not ra.get(f["id"], {}).get("answer")]
        if not doc and not integrated:
            out.append(gate("review", "locked", reason="les PR ne sont pas toutes intégrées"))
        elif lvl("review") == "ok":
            out.append(gate("review", "done", len(findings), len(findings), reason=reason("review")))
        else:
            out.append(gate("review", "you", len(findings) - len(unanswered), len(findings), waiting=len(unanswered), reason=reason("review")))
        schecks = straight.get("checks") or []
        sopen = straight.get("open") or 0
        out.append(gate("straighten", "done" if schecks and not sopen and not straight.get("requested") else "active", len(schecks) - sopen, len(schecks), reason=reason("straight")))
        runs = view.get("ci_runs") or []
        last = next((r for r in runs if r.get("status") in ("green", "red")), None)
        if last and last["status"] == "green":
            out.append(gate("ci", "done", 1, 1, reason="make ci vert"))
        elif last:
            out.append(gate("ci", "active", 0, 1, reason="make ci rouge : " + ", ".join(last.get("failed") or [])[:200]))
        else:
            out.append(gate("ci", "active" if lvl("review") == "ok" and not sopen else "locked", 0, 0, reason="aucun make ci de release"))
        out.append(gate("notes", "done" if lvl("notes") == "ok" else ("active" if integrated else "locked"), 1 if lvl("notes") == "ok" else 0, 1, reason=reason("notes")))
        shipped = bool(view.get("merged_main"))
        out.append(gate("ship", "done" if shipped else "you" if (view.get("ship") or {}).get("ready") else "locked", reason=None if shipped else "pas tout vert"))
        out.append(gate("publish", "done" if shipped else "locked", reason="non modélisé par la v1 : l'archive suppose le déploiement"))
        out.append(gate("postmortem", "active", reason="journal d'incidents sans source"))
        return out

    # -------------------------------------------------------------- sections

    @staticmethod
    def _level(c: dict) -> dict:
        return {"id": c["id"], "level": c["level"], "label": c["label"], "detail": c.get("detail") or None, "nums": c.get("nums") or None}

    def _question(self, q: dict, ans: dict, follow: dict) -> dict:
        a = ans.get(q["id"]) or {}
        rec = q.get("recommendation") or {}
        note = (a.get("note") or "").strip() or None
        thread = [follow[q["id"]]] if isinstance(follow.get(q["id"]), dict) else [x for x in follow.get(q["id"]) or [] if isinstance(x, dict)]
        return {
            "id": q["id"], "round": q.get("round") or 1, "theme": q.get("theme"), "owner": q.get("owner"), "high": q.get("stakes") == "high",
            "question": q.get("question") or "", "context": q.get("context") or None, "approach": q.get("approach") or None,
            "options": [{"key": o["key"], "label": o.get("label") or "", "effect": o.get("effect") or ""}
                        for o in q.get("options") or [] if isinstance(o, dict) and o.get("key")],
            "recommendation": {"key": rec["key"], "text": rec.get("text") or ""} if rec.get("key") else None,
            "refs": [n for n in q.get("refs") or [] if isinstance(n, int)] or None,
            "answer": {"key": a["answer"], "at": a.get("at") or "", "note": note} if a.get("answer") else None,
            "thread": [{"from": t.get("from") or "", "at": t.get("at") or "", "text": t.get("text") or ""} for t in thread],
            "settled": self._settled(a)}

    def _pull(self, p: dict, board: _Board | None) -> dict:
        st = p.get("state")
        state = "merged" if st == "MERGED" or p.get("merged") else "closed" if st == "CLOSED" else "draft" if p.get("draft") else "open"
        return {"n": p["number"], "title": p.get("title") or "", "url": p.get("url"), "state": state, "additions": p.get("additions"),
                "deletions": p.get("deletions"), "labels": _names(p.get("labels")) or None,
                "issues": [n for n in p.get("issues") or [] if isinstance(n, int)] or None, "draft": True if p.get("draft") else None,
                "stage": board.stage(p) if board else None}

    @staticmethod
    def _finding_answer(a: dict | None) -> dict | None:
        """The v1's answer to a finding; `follow-up` is read as `issue` (one button for both), `dig` is kept."""
        v = (a or {}).get("answer")
        if v not in FINDING_ANSWERS:
            return None
        return {"verdict": FINDING_ALIAS.get(v, v), "at": a.get("at") or "", "note": a.get("note") or None}

    @staticmethod
    def _ticket(i: dict, prs: dict) -> dict:
        labels = _names(i.get("labels"))
        pick = lambda pre: next((x[len(pre):] for x in labels if x.startswith(pre)), None)   # noqa: E731
        return {"n": i["number"], "title": i.get("title") or "", "url": i.get("url"), "state": "closed" if i.get("state") == "CLOSED" else "open",
                "dept": i.get("depts", [None])[0] if i.get("depts") else pick("dept:"), "type": i.get("type") or pick("type:"),
                "priority": i.get("priority"), "pr": i.get("pr") if i.get("pr") in ("merged", "open", "none") else prs.get(i["number"]),
                "labels": labels or None}

    def _sections(self, ident: str, view: dict, board: _Board) -> dict:
        scope, grill, rev, straight, ship = (view.get(k) or {} for k in ("scope", "grill", "review", "straight", "ship"))
        pr_of = {n: ("merged" if p.get("state") == "MERGED" else "open") for p in view.get("prs") or [] for n in p.get("issues") or []}
        agreed = scope.get("agreed") or {}
        out: dict = {}
        out["scope"] = {
            "direction": ((view.get("priority") or {}).get("text") or "").strip(), "agreedAt": agreed.get("at"), "agreed": agreed.get("covers"),
            "added": [i["number"] if isinstance(i, dict) else i for i in scope.get("added") or []] or None, "recheck": scope.get("recheck") or None,
            "tickets": [self._ticket(i, pr_of) for i in view.get("issues") or []]}
        qs = (grill.get("doc") or {}).get("questions") or []
        if qs or grill.get("gate"):
            opening = grill.get("gate") or {}
            out["grill"] = {"open": bool(opening.get("open")), "waived": True if opening.get("waived") else None, "reason": opening.get("reason") or None,
                            "unanswered": opening.get("unanswered") or [],
                            "questions": [self._question(q, grill.get("answers") or {}, grill.get("follow") or {}) for q in qs],
                            "discussion": board.talk.get(ident) or None}
        out["build"] = {"pulls": [self._pull(p, board) for p in view.get("prs") or []], "integrated": bool(rev.get("integrated")), "todo": rev.get("todo") or []}
        doc = rev.get("doc") or {}
        if doc:
            ra = rev.get("answers") or {}
            debt = doc.get("debt")
            out["review"] = {
                "verdict": doc.get("verdict"), "summary": doc.get("summary"), "stale": bool(rev.get("stale")), "preview": bool(rev.get("preview")),
                "dimensions": [{"id": d["id"], "verdict": d.get("verdict") or "", "summary": d.get("summary") or ""}
                               for d in doc.get("dimensions") or [] if isinstance(d, dict) and d.get("id")],
                "findings": [{
                    "id": f["id"], "round": f.get("round") or 1, "dimension": f.get("dimension") or "",
                    "severity": f.get("severity") if f.get("severity") in ("blocker", "major", "minor") else "minor",
                    "title": f.get("title") or "", "detail": f.get("detail") or "", "evidence": [str(x) for x in f.get("evidence") or []],
                    "refs": [n for n in f.get("refs") or [] if isinstance(n, int)], "proposal": f.get("proposal") or None, "effort": f.get("effort") or None,
                    "recommendation": (f.get("recommendation") if isinstance(f.get("recommendation"), str) else (f.get("recommendation") or {}).get("text")) or None,
                    "answer": self._finding_answer(ra.get(f["id"]))}
                    for f in doc.get("findings") or [] if isinstance(f, dict) and f.get("id")],
                "debt": {"added": [str(x) for x in (debt or {}).get("added") or []], "removed": [str(x) for x in (debt or {}).get("removed") or []]} if debt else None,
                "metrics": [str(x) for x in doc.get("metrics") or []] or None}
        if straight:
            out["straighten"] = {"level": straight.get("level") or "ok", "checks": [self._level(c) for c in straight.get("checks") or []]}
        runs = view.get("ci_runs") or []
        out["ci"] = {"runs": [{"sha": r.get("sha"), "state": "pass" if r.get("status") == "green" else "fail" if r.get("status") == "red" else "pending",
                               "at": r.get("finished_at"), "label": r.get("reason") or None} for r in runs],
                     "requested": bool(view.get("ci_requested"))}
        sc = {c["id"]: c for c in ship.get("checks") or []}
        out["notes"] = [self._level(sc[k]) for k in ("notes", "ledger", "copy") if k in sc] or None
        out["ship"] = {"ready": bool(ship.get("ready")), "head": ship.get("head") or view.get("head") or None,
                       "pr": (view.get("to_main") or {}).get("number"), "checks": [self._level(c) for c in ship.get("checks") or []]}
        facts = view.get("facts") or {}
        out["facts"] = {"costUsd": round(float(facts.get("cost_usd") or 0), 2), "sessions": int(facts.get("count") or 0)}
        return {k: v for k, v in out.items() if v is not None}

    # -------------------------------------------------------------- commands

    def _guard(self, sig: tuple, message: str) -> None:
        """Under the lock: refuse the same command again inside DUPLICATE_S; an old one is forgotten."""
        now = self._mono()
        for k in [k for k, t in self._recent.items() if now - t >= DUPLICATE_S]:
            del self._recent[k]
        if sig in self._recent:
            raise _conflict(message)

    def _mark(self, sig: tuple) -> None:
        self._recent[sig] = self._mono()

    @staticmethod
    def _only(raw: dict, allowed: Iterable[str]) -> None:
        extra = sorted(set(raw) - {"kind", *allowed})
        if extra:
            raise _invalid(f"champ inconnu : {extra[0]}", extra[0])

    @staticmethod
    def _unavailable(e: OSError) -> ReleaseRefused:
        return ReleaseRefused("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}")

    def _stamp(self) -> datetime:
        return self._clock().astimezone(timezone.utc)

    def _post(self, meta: dict, body: str) -> str:
        """One message from the Director in bridge/inbox (what the v1's write_inbox writes); its id. The tick is woken."""
        now = self._stamp()
        stamp = now.strftime("%Y%m%dT%H%M%S")
        mid = f"console-{stamp}-{secrets.token_hex(2)}"
        head = {"from": "director", "via": "console", "to": "governor", "message_id": mid, "at": now.strftime("%Y-%m-%dT%H:%M:%SZ")} | meta
        text = "---\n" + "".join(f"{k}: {v}\n" for k, v in head.items() if v not in (None, "")) + "---\n" + body.strip() + "\n"
        name, i = f"{stamp}-director.md", 1
        while (self._home / "bridge/inbox" / name).exists():
            name, i = f"{stamp}-{i}-director.md", i + 1
        self._store.write(f"bridge/inbox/{name}", text)
        self._wake()
        return mid

    # -- the plan

    @staticmethod
    def _plan_text(raw: dict, name: str, required: bool) -> str | None:
        v = raw.get(name)
        if v is None and not required:
            return None
        if not isinstance(v, str):
            raise _invalid(f"{name} : un texte", name)
        v = v.strip()
        if required and not v:
            raise _invalid(f"{name} : un texte non vide", name)
        if len(v) > TITLE_MAX or _CTRL.search(v):
            raise _invalid(f"{name} : {TITLE_MAX} caractères au plus, sans saut de ligne", name)
        return v or None

    def _update_plan(self, mutate: Callable[[dict], None]) -> None:
        """Read the plan, apply `mutate` (which may refuse: nothing is written), write it at once. An unreadable file is never overwritten."""
        path = "operating/release-plan.json"
        with self._lock, self._store.lock("runtime/release-plan.lock"):
            if (self._home / path).exists():
                plan = self._store.read(path)
                if not isinstance(plan, dict):
                    raise ReleaseRefused("unavailable", "le plan des releases (operating/release-plan.json) n'est pas un JSON lisible : rien n'est écrit, corrige le fichier")
            else:
                plan = {}
            mutate(plan)
            try:
                self._store.write(path, plan)
            except OSError as e:
                raise ReleaseRefused("unavailable", f"le plan des releases est illisible ({e.__class__.__name__}) : rien n'est écrit")

    @staticmethod
    def _planned_ids(plan: dict) -> list[str]:
        """The planned releases a read shows (valid id and nature), in the plan's order, then their creation order."""
        items = [p for p in plan.get("planned") or [] if isinstance(p, dict) and p.get("id") and p.get("type") in ("patch", "minor", "major")]
        want = [x for x in plan.get("order") or [] if isinstance(x, str)]
        items.sort(key=lambda p: want.index(p["id"]) if p["id"] in want else len(want))
        return [p["id"] for p in items]

    def _plan_add(self, raw: dict) -> dict:
        self._only(raw, ("type", "title", "direction"))
        if raw.get("type") not in ("patch", "minor", "major"):
            raise _invalid("type : patch, minor ou major", "type")
        title, direction = self._plan_text(raw, "title", True), self._plan_text(raw, "direction", False)
        now = self._stamp()
        pid = f"p-{now:%Y%m%d%H%M%S}-{secrets.token_hex(3)}"

        def mutate(plan: dict) -> None:
            planned = plan.get("planned")
            if planned is None:
                planned = plan["planned"] = []
            if not isinstance(planned, list):
                raise ReleaseRefused("unavailable", "le plan (operating/release-plan.json) a un champ « planned » illisible : rien n'est écrit")
            if len(planned) >= PLAN_MAX:
                raise _conflict(f"le plan compte déjà {PLAN_MAX} releases planifiées")
            planned.append({"id": pid, "type": raw["type"], "title": title, **({"direction": direction} if direction else {}),
                            "createdAt": now.strftime("%Y-%m-%dT%H:%M:%SZ")})

        self._update_plan(mutate)
        return {"task": pid}

    def _plan_order(self, raw: dict) -> dict:
        self._only(raw, ("ids",))
        ids = raw.get("ids")
        if not isinstance(ids, list) or len(ids) > PLAN_MAX or not all(isinstance(x, str) and _ID.match(x) for x in ids):
            raise _invalid("ids : une liste d'identifiants", "ids")
        if len(set(ids)) != len(ids):
            raise _invalid("ids : un identifiant deux fois", "ids")

        def mutate(plan: dict) -> None:
            if not isinstance(plan.get("planned") or [], list):
                raise ReleaseRefused("unavailable", "le plan (operating/release-plan.json) a un champ « planned » illisible : rien n'est écrit")
            if sorted(self._planned_ids(plan)) != sorted(ids):
                raise ReleaseRefused("conflict", "la file a changé : recharge la page, puis range de nouveau", "ids")
            plan["order"] = ids

        self._update_plan(mutate)
        return {"task": ids[0] if ids else "plan"}

    # -- a new release

    def _new(self, raw: dict) -> dict:
        self._only(raw, ("version", "text", "issues", "note"))
        version = raw.get("version")
        if not isinstance(version, str) or not PROVISIONAL.fullmatch(version):
            raise _invalid("version invalide : <nature>-<mot> attendu (patch, mineure ou majeure, puis 2 à 24 caractères a-z, 0-9 ou -)", "version")
        text = raw.get("text", "")
        if not isinstance(text, str) or len(text.strip()) > TITLE_MAX or re.search(r"[\r\n]", text.strip()):
            raise _invalid(f"text : une ligne de {TITLE_MAX} caractères au plus", "text")
        note = raw.get("note", "")
        if not isinstance(note, str) or len(note.strip()) > NOTE_MAX:
            raise _invalid(f"note : texte de {NOTE_MAX} caractères au plus", "note")
        issues = raw.get("issues", [])
        if (not isinstance(issues, list) or len(issues) > ISSUES_MAX
                or not all(isinstance(n, int) and not isinstance(n, bool) and n > 0 for n in issues)):
            raise _invalid(f"issues : {ISSUES_MAX} numéros au plus", "issues")
        text, note, picks = text.strip(), note.strip(), sorted(set(issues))
        if not self._launch.acquire(blocking=False):
            raise _conflict("un lancement de release est déjà en cours : attends sa fin")
        try:
            sig = ("release-new", version, text, tuple(picks), note)
            with self._lock:
                self._guard(sig, f"le lancement de {version} vient d'être demandé : Product traite le cadrage")
            try:
                self._launch_release(version, text, note, picks)
            except OSError as e:
                raise ReleaseRefused("unavailable", f"écriture ou gh impossible : {e.strerror or e}")
            with self._lock:
                self._mark(sig)
            self._refresh()
            return {"task": version}
        finally:
            self._launch.release()

    def _launch_release(self, version: str, text: str, note: str, picks: list[int]) -> None:
        """Cut release/<version> from main, open its milestone, record the direction and open the cadrage with Product."""
        nat, branch, repo = (parse_name(version) or _NoName).nature, f"release/{version}", self._repo
        if (self._home / SHIP_BASE / f"{version}.release.json").exists():
            raise _conflict(f"{version} est déjà livrée (Archives)")
        gh = self._github
        try:
            if any(r["ref"] == f"refs/heads/{branch}" for r in gh.api(f"repos/{repo}/git/matching-refs/heads/{branch}") or []):
                raise _conflict(f"la branche {branch} existe déjà")
            ms = next((m for m in gh.api(f"repos/{repo}/milestones?state=all&per_page=100") or [] if m["title"].lstrip("v") == version), None)
            if ms and ms["state"] != "open":
                raise _conflict(f"le milestone {ms['title']} est fermé : rouvre-le sur GitHub ou prends un autre nom")
            planned = bool(ms)
            if not ms:
                gh.api(f"repos/{repo}/milestones", method="POST", fields={"title": version})
            sha = gh.api(f"repos/{repo}/git/ref/heads/main")["object"]["sha"]
            gh.api(f"repos/{repo}/git/refs", method="POST", fields={"ref": f"refs/heads/{branch}", "sha": sha})
        except GithubError as e:
            if "timed out" in str(e).lower() or "timeout" in str(e).lower():
                raise ReleaseRefused("unavailable", "GitHub n'a pas répondu à temps : vérifie la branche et le milestone avant de réessayer")
            raise ReleaseRefused("unavailable", f"GitHub : {e}")
        if text:
            self._save_direction(version, text)
        fr = NATURE_FR.get(nat, nat)
        body = [f"J'ouvre la release {version}, une {fr} : branche `{branch}` coupée de main ({sha[:8]}), "
                f"milestone {version}{' (celui qui était prévu)' if planned else ''}. Son numéro x.y.z lui est donné "
                "au départ, à la Livraison.",
                f"Direction : {text}" if text else "Pas encore de direction : aide-moi à la définir.",
                *([f"Pistes que je retiens pour commencer : {', '.join(f'#{n}' for n in picks)}."] if picks else []),
                *([f"\n{note}"] if note else []),
                f"\nMène le cadrage : propose-moi un périmètre dans cette direction qui tienne dans une {fr}."]
        self._post({"to": "product", "thread": f"scope-{version}", "release": version, "channel": "console"}, "\n".join(body))

    def _save_direction(self, version: str, text: str) -> None:
        path = "operating/release-priorities.json"
        with self._store.lock("runtime/release-priorities.lock"):
            doc = self._store.read(path)
            cur = doc.get("releases", {}) if isinstance(doc, dict) else {}
            cur[version] = {"text": text, "updated_at": self._clock().astimezone(PARIS).isoformat(timespec="seconds")}
            self._store.write(path, {"_doc": "General direction of each release, set by the Director from the console "
                                     "(short free text; not a ranking of issues, not priority:* labels). Read by "
                                     "Product for the cadrage (department.md, Cadrage) and the release summary prompt.",
                                     "releases": cur})

    # -- the grill

    def _grill_fields(self, raw: dict, fields: tuple[str, ...]) -> dict:
        self._only(raw, fields)
        for name, rx in (("id", _ID), ("question", _REF), ("key", _KEY)):
            if name in fields and (not isinstance(raw.get(name), str) or not rx.match(raw[name])):
                raise _invalid(f"{name} invalide", name)
        note = raw.get("note", "")
        if not isinstance(note, str) or len(note.strip()) > NOTE_MAX:
            raise _invalid(f"note : texte de {NOTE_MAX} caractères au plus", "note")
        return {f: raw[f] for f in ("id", "question", "key") if f in fields} | {"note": note.strip()}

    def _grill_question(self, version: str, qid: str, lots_refused: bool) -> dict:
        if not VERSION.fullmatch(version):   # never a topic grill's
            raise _invalid("release inconnue", "id")
        if lots_refused and AUTO_LOT.fullmatch(version):
            raise _conflict(f"{version} : {NO_AUTO}")
        doc = self._store.read(f"bridge/grills/{version}.json")
        questions = doc.get("questions") if isinstance(doc, dict) and isinstance(doc.get("questions"), list) else []
        q = next((x for x in questions if isinstance(x, dict) and x.get("id") == qid), None)
        if not q:
            raise _invalid("question introuvable (le grill a changé ?)", "question")
        return q

    @staticmethod
    def _thread(version: str, prefix: str) -> str:
        return f"{prefix}-{version}"

    def _grill_do(self, kind: str, a: dict, act: Callable[[], str]) -> dict:
        sig = (kind, *sorted(a.items()))
        with self._lock:
            self._guard(sig, f"déjà envoyée à l'instant ({kind}, question {a['question']}) : Product la traite")
            try:
                act()
            except OSError as e:
                raise self._unavailable(e)
            self._mark(sig)
        return {"task": a["id"]}

    def _grill_answer(self, raw: dict) -> dict:
        a = self._grill_fields(raw, ("id", "question", "key", "note"))
        version, qid, choice, note = a["id"], a["question"], a["key"], _clean(a["note"], NOTE_MAX)

        def act() -> str:
            q = self._grill_question(version, qid, True)
            meta, body = self._grill_answer_message(version, q, _one_line(choice, 20), note)
            return self._post(meta | {"thread": self._thread(version, "grill"), "channel": "console"}, body)
        return self._grill_do("grill-answer", a, act)

    def _grill_answer_message(self, version: str, q: dict, choice: str, note: str) -> tuple[dict, str]:
        """One answer to a grill question as the inbox message Product applies: (frontmatter fields, body)."""
        qid = _one_line(q.get("id"), 20)
        opts = {o.get("key"): o for o in q.get("options") or [] if isinstance(o, dict) and o.get("key")}
        rec = q.get("recommendation") if isinstance(q.get("recommendation"), dict) else {}
        apply = "Applique-la au plan de la release, puis dis-moi dans ce fil ce que tu as changé."
        if choice in opts:
            head, tail = f"**{choice}** — {_one_line(opts[choice].get('label'), 300)}", apply
        elif choice == "agree":
            head, tail = "**D'accord** avec la recommandation de la Guildery.", apply
        elif choice == "other":
            if not note:
                raise _invalid("une note est requise pour répondre autrement", "note")
            head, tail = "**Autrement** : ma note remplace l'approche de la Guildery.", apply
        elif choice == "no":
            head, tail = "**Non** : on ne fait pas ce que la question propose, aucune option.", \
                "Retire-le du plan de la release, puis dis-moi dans ce fil ce que tu as changé."
        elif choice == "dig":
            head, tail = "**À creuser.**", "Explique-moi d'abord, depuis les sources, dans ce fil. Ne change rien au plan tant que je n'ai pas tranché."
        elif choice == "later":
            head, tail = "**Plus tard** : laisse ce point ouvert.", "Ne change rien au plan."
        else:
            raise _invalid("choix inconnu", "key")
        body = f"Grill de la release {version} · question {qid} ({_one_line(q.get('theme'), 20)}) : « {_one_line(q.get('question'), 400)} »\n\n"
        if q.get("approach"):
            body += f"Approche de la Guildery : {_one_line(q['approach'], 800)}\n"
        if rec.get("text"):
            body += f"Recommandation{' ' + str(rec['key']) if rec.get('key') else ''} : {_one_line(rec['text'], 800)}\n"
        body += f"\n{head}" + (f"\n\nNote : {note}" if note else "") + f"\n\n{tail}"
        # « À creuser » goes straight to the department that owns the question; every other answer to Product.
        owner = _one_line(q.get("owner"), 20)
        owner = owner if owner in set(self._departments()) - {"governor"} else "product"
        if owner != "product":
            body += f"\n\nPorteur de la question : {owner}."
        return ({"to": owner if choice == "dig" else "product", "grill": version, "question": qid, "answer": choice, "release": version}, body)

    def _grill_visual(self, raw: dict) -> dict:
        a = self._grill_fields(raw, ("id", "question", "note"))
        version, qid, note = a["id"], a["question"], _clean(a["note"], NOTE_MAX)

        def act() -> str:
            q = self._grill_question(version, qid, False)
            rec = q.get("recommendation") if isinstance(q.get("recommendation"), dict) else {}
            body = f"Grill de la release {version} · question {qid} ({_one_line(q.get('theme'), 20)}) : « {_one_line(q.get('question'), 400)} »\n\n"
            if q.get("context"):
                body += f"Contexte : {_one_line(q['context'], 1200)}\n"
            if q.get("approach"):
                body += f"Approche de la Guildery : {_one_line(q['approach'], 800)}\n"
            for o in q.get("options") or []:
                if isinstance(o, dict) and o.get("key"):
                    body += f"Option {_one_line(o['key'], 4)} — {_one_line(o.get('label'), 300)} : {_one_line(o.get('effect'), 600)}\n"
            if rec.get("text"):
                body += f"Recommandation{' ' + str(rec['key']) if rec.get('key') else ''} : {_one_line(rec['text'], 800)}\n"
            body += ("\n**Montre-moi** : je veux voir l'écran avant de trancher." + (f"\n\nNote : {note}" if note else "")
                     + "\n\nPrépare le visuel (department.md *Grill*, « Visuel demandé ») : "
                     f"`bridge/review/grill-{version}-{qid}-<slug>.<png|webm>`, puis une ligne dans ce fil. "
                     "Ce n'est pas une réponse : ne change rien au plan.")
            mid = self._post({"to": "design", "visual": "request", "grill": version, "question": qid, "release": version,
                              "thread": self._thread(version, "grill"), "channel": "console"}, body)
            path = f"bridge/grills/{version}.visuals.json"
            reg = self._store.read(path)
            reg = {k: e for k, e in reg.items() if isinstance(e, dict)} if isinstance(reg, dict) else {}
            reg[qid] = {"by": "director", "at": self._clock().astimezone(PARIS).isoformat(timespec="seconds"), "message_id": mid}
            self._store.write(path, reg)
            return mid
        return self._grill_do("grill-visual", a, act)

    def _grill_message(self, raw: dict) -> dict:
        """A free message from the Director in the grill's conversation (thread `grill-<version>`, which Product holds)."""
        self._only(raw, ("id", "text"))
        version, text = raw.get("id"), raw.get("text")
        if not isinstance(version, str) or not _ID.match(version):
            raise _invalid("id invalide", "id")
        if not isinstance(text, str) or not text.strip():
            raise _invalid("message vide", "text")
        text = text.strip()
        if len(text) > MESSAGE_MAX:
            raise _invalid(f"text : {MESSAGE_MAX} caractères au plus", "text")
        sig = ("grill-message", version, text)
        with self._lock:
            self._guard(sig, "ce message vient d'être envoyé : Product le traite")
            if not VERSION.fullmatch(version):   # the grill's own guards: a version, never a lot
                raise _invalid("release inconnue", "id")
            if AUTO_LOT.fullmatch(version):
                raise _conflict(f"{version} : {NO_AUTO}")
            try:
                thread = self._conversation(f"grill-{version}")
                self._post({"to": self._policy.dept_for(thread), "thread": thread, "channel": "console", "release": version}, text)
            except OSError as e:
                raise self._unavailable(e)
            self._mark(sig)
        return {"task": version}

    def _conversation(self, subject: str) -> str:
        """The conversation to write in: the most recently active, not archived, of the subject; else a new one."""
        last: dict[str, datetime] = {}
        boxes = ["bridge/inbox", "bridge/inbox/processed", "bridge/outbox", "bridge/outbox/sent",
                 *(str(p.relative_to(self._home)) for p in sorted((self._home / "bridge/inbox").glob("to-*")) if p.is_dir())]
        for box in boxes:
            for p in (self._home / box).glob("*.md"):
                meta, _ = StateStore.frontmatter(self._store.read(p))
                thread = meta.get("thread") or "dept-governor"
                if re.sub(r"-\d{8}-\d{6}$", "", thread) != subject:
                    continue
                try:
                    at = datetime.fromisoformat(meta["at"].replace("Z", "+00:00")) if meta.get("at") else None
                    if at is not None and at.tzinfo is None:
                        at = at.replace(tzinfo=PARIS)
                except ValueError:
                    at = None
                try:
                    at = at or datetime.fromtimestamp(p.stat().st_mtime, timezone.utc)
                except OSError:
                    continue
                last[thread] = max(last.get(thread, at), at)
        for tid in sorted(last, key=last.get, reverse=True):
            settings = self._store.read(f"bridge/conversations/{tid}.json")
            if not (isinstance(settings, dict) and settings.get("archived")):
                return tid
        return f"{subject}-{self._clock().astimezone(PARIS):%Y%m%d-%H%M%S}"

    # -- the review

    def _review_answer(self, raw: dict) -> dict:
        version, finding, verdict, note = raw.get("id"), raw.get("finding"), raw.get("verdict"), raw.get("note") or ""
        self._only(raw, ("id", "finding", "verdict", "note"))
        if not (isinstance(version, str) and _ID.match(version)):
            raise _invalid("identifiant de release invalide", "id")
        if not (isinstance(finding, str) and _REF.match(finding)):
            raise _invalid("identifiant de constat invalide", "finding")
        if verdict not in FINDING_ANSWERS:
            raise _invalid("verdict manquant ou inconnu", "verdict")
        if not isinstance(note, str) or len(note) > NOTE_MAX:
            raise _invalid(f"note : texte de {NOTE_MAX} caractères au plus", "note")
        choice = _REVIEW_ALIAS.get(verdict, verdict)
        sig = (version, finding, choice, note.strip())
        with self._lock:
            self._guard(sig, f"constat {finding} déjà tranché à l'instant ({choice}) : la réponse est partie")
            try:
                self._review_post(version, finding, choice, _clean(note, NOTE_MAX))
            except OSError as e:
                raise self._unavailable(e)
            self._mark(sig)
        return {"task": f"{version}/{finding}"}

    def _review_post(self, version: str, fid: str, choice: str, note: str) -> None:
        if not VERSION.fullmatch(version):
            raise _conflict("release inconnue")
        doc = self._store.read(f"bridge/release-reviews/{version}.json")
        findings = doc.get("findings") if isinstance(doc, dict) and isinstance(doc.get("findings"), list) else []
        f = next((x for x in findings if isinstance(x, dict) and x.get("id") == fid), None)
        if not f:
            raise _conflict("constat introuvable (la revue a changé ?)")
        lot = bool(AUTO_LOT.fullmatch(version))
        lines = {
            "fix": ("**À corriger dans ce lot.**",
                    f"Ouvre une issue `auto` (sans milestone) avec ce constat et la proposition, lance sa construction "
                    f"sur auto/{version[5:]}, puis dis-moi dans ce fil où elle en est.") if lot else
                   ("**À corriger dans cette release.**",
                    f"Ouvre une issue dans le milestone {version} avec ce constat et la proposition, lance sa construction "
                    f"sur release/{version}, puis dis-moi dans ce fil où elle en est."),
            "follow-up": ("**Issue de suivi.**",
                          "Ouvre une issue pour plus tard (hors de ce milestone) avec ce constat et la proposition, "
                          "et donne-moi son lien dans ce fil."),
            "accept": ("**Accepté tel quel.**", "Note-le au journal ; ne change rien."),
            "dig": ("**À creuser.**", "Explique-moi d'abord, depuis le code, dans ce fil. Ne lance rien tant que je n'ai pas tranché."),
        }
        if choice not in lines:
            raise _conflict("choix inconnu")
        line, tail = lines[choice]
        body = (f"Revue de la release {version} · constat {fid} ({_one_line(f.get('severity'), 20)}, "
                f"{_one_line(f.get('dimension'), 20)}) : « {_one_line(f.get('title'), 200)} »\n\n{_one_line(f.get('detail'), 1200)}\n")
        if f.get("evidence"):
            body += "Preuves : " + ", ".join(_one_line(e, 160) for e in f["evidence"][:8] if isinstance(e, str)) + "\n"
        if f.get("proposal"):
            body += f"Proposition : {_one_line(f['proposal'], 800)}\n"
        if f.get("recommendation"):
            body += f"Recommandation de la revue : {_one_line(f['recommendation'], 20)}\n"
        body += f"\n{line}" + (f"\n\nNote : {note}" if note else "") + f"\n\n{tail}"
        self._post({"review": version, "finding": fid, "answer": choice, "release": version,
                    "thread": self._thread(version, "review"), "channel": "console"}, body)

    # -- the Director's verdict on a PR

    def _proof_line(self, text: str) -> str | None:
        """A `preuve: <id>[, <id>...] [· thèmes ...] [· langues ...] [· appareils ...]` line read against the catalogue (the types
        asked for an inklyne PR, the axes' values); None when an id or an axis value is not in it or the line is malformed."""
        m = _PROOF_LINE.search(text or "")
        if not m:
            return None
        line = f"preuve: {m[1].strip()}".strip()[:300]
        head, *segs = [x.strip() for x in m[1].split("·")]
        ids = [x.strip().lower() for x in head.split(",")]
        known = {p.id for p in self._policy.proofs_for("inklyne") if "inklyne" in p.for_}
        if not all(ids) or len(set(ids)) != len(ids) or not set(ids) <= known:
            return None
        doc = self._store.read("operating/proofs.json")
        axes = doc.get("axes") if isinstance(doc, dict) and isinstance(doc.get("axes"), dict) else _PROOF_AXES
        seen: set[str] = set()
        for seg in segs:
            word, _, rest = seg.partition(" ")
            word = word.lower()
            ax = word if word in axes else word[:-1] if word.endswith("s") and word[:-1] in axes else None
            vals = [v for v in re.split(r"[,\s]+", rest.lower()) if v]
            if not ax or ax in seen or not vals or len(set(vals)) != len(vals) or not set(vals) <= set(axes[ax]):
                return None
            seen.add(ax)
        return line

    def _pr_verdict(self, raw: dict) -> dict:
        """`pr-verdict` {id, pr, verdict, note?, proof?}: his verdict on a PR of the release `id` (good for the release, changes, question, on
        hold) or a proof he asks for. ONE message in bridge/inbox; a question and a proof go to the card's conversation `pr-<n>`."""
        self._only(raw, ("id", "pr", "verdict", "note", "proof"))
        ident, pr = raw.get("id"), raw.get("pr")
        if not isinstance(ident, str) or not _ID.match(ident):
            raise _invalid("id invalide", "id")
        if not isinstance(pr, int) or isinstance(pr, bool) or not 1 <= pr <= 10**9:
            raise _invalid("pr : un numéro de PR", "pr")
        verdict = raw.get("verdict")
        if verdict not in VERDICTS:
            raise _invalid("verdict inconnu", "verdict")
        note, proof = raw.get("note", ""), raw.get("proof", "")
        if not isinstance(note, str) or len(note.strip()) > NOTE_MAX:
            raise _invalid(f"note : texte de {NOTE_MAX} caractères au plus", "note")
        if not isinstance(proof, str) or len(proof.strip()) > PROOF_MAX or re.search(r"[\r\n]", proof.strip()):
            raise _invalid(f"proof : une ligne de {PROOF_MAX} caractères au plus", "proof")
        note, proof = note.strip(), proof.strip()
        if verdict == "proof" and not proof:
            raise _invalid("proof : la ligne de preuve demandée", "proof")
        if verdict != "proof" and proof:
            raise _invalid("proof : seulement pour une preuve", "proof")
        if self.pull(ident, pr) is None:
            raise _invalid(f"la PR #{pr} n'appartient pas à la release {ident}", "pr")
        lines = {
            "approve": f"**PR #{pr} : bon pour la release.** Intègre-la dans sa branche release (rebase si besoin), ou dis-moi ce qui l'en empêche.",
            "changes": f"**PR #{pr} : changements demandés** avant intégration. Relance son builder avec la note ci-dessous.",
            "question": f"**Question sur la PR #{pr}.** Réponds-moi depuis le code et la PR, sans rien lancer.",
            "hold": f"**PR #{pr} : en attente.** Ne l'intègre pas et ne relance rien dessus tant que je ne reviens pas dessus.",
            "proof": f"**Preuve demandée sur la PR #{pr}.** Produis-la par la recette `pr {pr}` (governor.md § Sending demos) "
                     f"avec les types et les contextes de cette ligne, pas ceux de l'issue, mise en file comme toute démo ; "
                     f"réponds-moi ici avec ce que tu as lancé et l'état de la file. Intégrée ou fermée entre-temps : "
                     f"dis-le ici, sans rien lancer.",
        }
        if any(v.get("kind") == "deps" and any(p["number"] == pr for p in v.get("prs") or []) for v in self._open().views.values()):
            # a deps lot's PR goes to main: his merge, from its Livraison (L5 § « Mises à jour de dépendances » 5)
            lines["approve"] = (f"**PR #{pr} (lot deps) : bon pour main.** Je la merge moi-même depuis la Livraison "
                                f"du lot : ne la merge pas, dis-moi seulement si quelque chose l'en empêche.")
        if verdict in ("changes", "question") and not note:
            raise _invalid("une note est requise", "note")
        meta: dict = {"pr": pr, "verdict": verdict, "release": ident}
        body = lines[verdict]
        if verdict == "proof":
            line = self._proof_line(proof)
            if not line:
                raise _invalid("preuve hors du catalogue", "proof")
            meta["proof"] = line
            body += f"\n\n`{line}`"
        if verdict in ("question", "proof"):
            meta |= {"thread": f"pr-{pr}", "channel": "console"}
        sig = ("pr-verdict", ident, pr, verdict, note, proof)
        with self._lock:
            self._guard(sig, f"déjà envoyé à l'instant (PR #{pr}, {verdict}) : le maestro le traite")
            try:
                self._post(meta, body + (f"\n\nNote : {note}" if note else ""))
            except OSError as e:
                raise self._unavailable(e)
            self._mark(sig)
        return {"task": ident}

    # -- the merge into main

    def _ship_merge(self, raw: dict) -> dict:
        """`ship-merge` {id, head}: the squash-merge of a release (or a lot) into main, from its Livraison. It reads GitHub again (`refresh`),
        refuses when GitHub is silent, the release is unknown or has no PR to main, the head moved since his screen, or a check of the
        Livraison is not green; then `gh pr merge --squash --match-head-commit <head>`, a trace to the governor, and one more read of GitHub."""
        self._only(raw, ("id", "head"))
        for name, rx in (("id", _VERSION_ARG), ("head", _HEAD)):
            if not isinstance(raw.get(name), str) or not rx.fullmatch(raw[name]):
                raise _invalid(f"{name} invalide", name)
        version, head = raw["id"], raw["head"]
        if not self._merging.acquire(blocking=False):
            raise _conflict("une fusion est déjà en cours : attends sa fin")
        try:
            sig = ("ship-merge", version, head)
            with self._lock:
                self._guard(sig, f"la fusion de {version} vient d'être demandée")
            if error := self._refresh():
                raise ReleaseRefused("unavailable", f"GitHub ne répond pas : {error}")
            d = self._store.read("runtime/console-gh.json")
            raw_rels = d["gh"] if isinstance(d, dict) and isinstance(d.get("gh"), list) else []
            rel = next((r for r in raw_rels if r.get("version") == version), None)
            if not rel or not rel.get("to_main"):
                raise _invalid("release inconnue ou sans PR vers main", "id")
            if rel["head"] != head:
                raise _conflict(f"la branche a bougé ({rel['head'][:8]}) depuis ton écran : relis la Livraison")
            sess = self._sessions()
            ship = self._view(rel, self._messages(), self._stacks(), {s["role"] for s in sess if s["status"] == "running"}, sess, raw_rels)["ship"]
            if not ship["ready"]:
                raise _conflict("pas tout vert : " + " ; ".join(c["label"] for c in ship["checks"] if c["level"] != "ok"))
            tm = rel["to_main"]
            try:
                self._github.merge(tm["number"], sha=rel["head"])
            except GithubError as e:
                if "timed out" in str(e):
                    raise ReleaseRefused("unavailable", "GitHub n'a pas répondu à temps : vérifie l'état de la PR avant de réessayer")
                if "[Errno" in str(e):   # gh itself could not run
                    raise ReleaseRefused("unavailable", f"gh est inutilisable : {e}")
                raise _conflict(f"GitHub refuse le merge : {str(e)[:300]}")
            lot = rel.get("kind") in LOT_KINDS
            try:
                self._post({"release": version, "thread": f"release-{version}", "channel": "console"},
                           (f"Lot {rel['branch']} mergé dans main depuis la console (#{tm['number']}, squash, tête {rel['head'][:8]}). "
                            f"Il est archivé, sans post-mortem (onglet Releases › Archives).") if lot else
                           (f"Release {version} mergée dans main depuis la console (#{tm['number']}, squash, tête {rel['head'][:8]}). "
                            f"Elle est archivée et son post-mortem démarre (bin/postmortem, onglet Releases › Archives)."))
            except OSError as e:
                raise self._unavailable(e)
            with self._lock:
                self._mark(sig)
            threading.Thread(target=self._refresh, daemon=True).start()   # the merged release is archived by that read
            return {"task": version}
        finally:
            self._merging.release()

    # -- the Director's mail: an ask's answer, a remark to its reader, a message to a department

    def _ask_text(self, raw: dict, name: str, limit: int, required: bool = False) -> str:
        v = raw.get(name, "")
        if not isinstance(v, str):
            raise _invalid(f"{name} : texte attendu", name)
        v = v.strip()
        if required and not v:
            raise _invalid("message vide" if name == "text" else f"{name} manquant", name)
        if len(v) > limit:
            raise _invalid(f"{name} : {limit} caractères au plus", name)
        return v.replace("\r", "")

    def _ask_key(self, raw: dict) -> str:
        key = raw.get("key")
        if not isinstance(key, str) or not _ASK_KEY.match(key):
            raise _invalid("clé d'ask invalide", "key")
        return key

    def _open_asks(self) -> list[dict]:
        """The open entries of bridge/asks.md (`- [ ] <date> <question> — options: A) … / B) … — context: …` and its indented
        continuation lines, the grammar of bin/lib/asks.py), each {key, date, question, options}; the key is bin/observe's."""
        entries, cur = [], None
        for line in self._store.read("bridge/asks.md").splitlines():
            m = re.match(r"^- \[( |x)\] (.*)$", line)
            if m:
                cur = {"done": m.group(1) == "x", "first": m.group(2).strip(), "lines": [m.group(2)]}
                entries.append(cur)
            elif cur and (line.startswith("  ") or not line.strip()):
                cur["lines"].append(line.strip())
            else:
                cur = None
        out = []
        for e in entries:
            if e["done"]:
                continue
            first = re.sub(r"\s+", " ", " ".join(x for x in e["lines"] if x).strip())
            date = first[:10] if re.match(r"\d{4}-\d{2}-\d{2}", first) else ""
            question, _, tail = first[len(date):].strip().partition(" — options:")
            options_s, options = tail.partition(" — context:")[0].strip(), []
            for part in re.split(r"\s+/\s+(?=[A-D](?:\)|\s|$))", options_s) if options_s else []:
                o = re.match(r"([A-D])\)?\s*[:\-—]?\s*(.*)", part.strip(), re.S)
                if o:
                    options.append({"key": o.group(1), "label": o.group(2).strip(" .") or o.group(1)})
            core = re.sub(r"\s*\(answered[^)]*\)", "", e["first"])
            out.append({"key": hashlib.sha1(core[:90].encode()).hexdigest()[:10], "date": date, "question": question.strip(), "options": options})
        return out

    def _open_thread(self, subj: str) -> str:
        """The conversation to write in: the most recently active, not archived, of the subject; else a new `<subject>-YYYYmmdd-HHMMSS` (Paris)."""
        last: dict[str, str] = {}
        for m in self._messages():
            if m["thread"] and _subject(m["thread"]) == subj:
                last[m["thread"]] = m["at"]
        for tid in sorted(last, key=last.get, reverse=True):
            if not self._thread_settings(tid).get("archived"):
                return tid
        return f"{subj}-{self._clock().astimezone(PARIS):%Y%m%d-%H%M%S}"

    def _thread_settings(self, thread: str) -> dict:
        st = self._store.read(f"bridge/conversations/{thread}.json")
        return st if isinstance(st, dict) else {}

    def _mailed(self, sig: tuple, send: Callable[[], Any]) -> Any:
        """The duplicate guard, then `send()`; a refusal or a failed write arms nothing."""
        with self._lock:
            self._guard(sig, "ce courrier vient d'être envoyé : le maestro le traite")
            try:
                out = send()
            except OSError as e:
                raise self._unavailable(e)
            self._mark(sig)
        return out

    def _ask_answer(self, raw: dict) -> dict:
        """`ask-answer` {key, choice, note?}: his answer to an open ask, A to D, `later` (not now) or `other` (a note is required); one
        message in the ask's own conversation `ask-<key>`, where the governor's reply and the follow-up stay on the card."""
        self._only(raw, ("key", "choice", "note"))
        key = self._ask_key(raw)
        choice = raw.get("choice")
        if not isinstance(choice, str) or not _CHOICE.match(choice):
            raise _invalid("choix inconnu : A à D, later ou other", "choice")
        note = self._ask_text(raw, "note", ASK_NOTE_MAX)
        if choice == "other" and not note:
            raise _invalid("une note est requise pour une autre réponse", "note")

        def send() -> dict:
            a = next((x for x in self._open_asks() if x["key"] == key), None)
            if not a:
                raise _conflict("ask introuvable (déjà fermée ?)")
            opt = next((o for o in a["options"] if o["key"] == choice), None)
            if not a["options"] and not opt:   # options only in the reader's card
                brief = self._store.read(f"bridge/briefs/{key}.json")
                opt = next((o for o in (brief.get("options") if isinstance(brief, dict) and brief.get("key") == key else None) or []
                            if isinstance(o, dict) and o.get("key") == choice), None)
            if choice == "later":
                line = "**Pas maintenant.** Garde l'ask ouverte, sans relancer avant que je revienne dessus."
            elif choice == "other":
                line = "**Autre réponse** (voir la note)."
            elif opt:
                line = f"**{opt['key']}** — {opt['label']}"
            else:
                raise _invalid("choix inconnu", "choice")
            body = f"Réponse à l'ask du {a['date']} : « {_one_line(a['question'], 300)} »\n\n{line}"
            if note:
                body += f"\n\nNote : {note}"
            body += "\n\nCoche l'ask dans bridge/asks.md avec cette réponse, puis applique-la."
            return {"id": self._post({"ask": key, "answer": choice, "thread": self._open_thread(f"ask-{key}"), "channel": "console"}, body)}
        self._mailed(("ask-answer", key, choice, note), send)
        return {"task": key}

    def _ask_brief(self, raw: dict) -> dict:
        """`ask-brief` {key, note}: « Pas assez clair »: the reader redoes the ask's card with the remark at the next tick (bridge/briefs/<key>.redo)."""
        self._only(raw, ("key", "note"))
        key = self._ask_key(raw)
        note = self._ask_text(raw, "note", BRIEF_MAX, required=True)

        def send() -> None:
            if (self._home / f"bridge/briefs/{key}.redo").exists():   # the page does not offer the button once the redo is asked
                raise _conflict("ask introuvable : relecture déjà demandée")
            if not any(x["key"] == key for x in self._open_asks()):
                raise _conflict("ask introuvable (déjà fermée ?)")
            self._store.write(f"bridge/briefs/{key}.redo", note + "\n")
        self._mailed(("ask-brief", key, note), send)
        return {"task": key}

    def _mail_send(self, raw: dict) -> dict:
        """`mail-send` {to, text, thread?}: a message from the Director to a department (or the governor), in a conversation (the most recent
        of `dept-<to>` when none is named; writing in an archived one takes it out of the archives). A cadrage or a grill is its lead's."""
        self._only(raw, ("to", "text", "thread"))
        to = raw.get("to")
        if not isinstance(to, str) or not _DEPT.match(to):
            raise _invalid("destinataire invalide", "to")
        text = self._ask_text(raw, "text", MAIL_MAX, required=True)
        thread = raw.get("thread")
        if thread is not None and (not isinstance(thread, str) or not _MAIL_THREAD.match(thread)):
            raise _invalid("fil invalide", "thread")

        def send() -> str:
            if to not in {*self._departments(), "governor"}:
                raise _invalid("destinataire inconnu", "to")
            th = thread or self._open_thread(f"dept-{to}")
            if not re.fullmatch(r"[a-z]+-[\w.\-]{1,60}", th):
                raise _invalid("fil invalide", "thread")
            st = self._thread_settings(th)
            if st.get("archived"):   # writing in it takes it out of the archives (sendConv of the page)
                self._store.write(f"bridge/conversations/{th}.json", {k: v for k, v in st.items() if v and k not in ("archived", "archive_after_summary")})
            meta = {"to": (self._policy.holder_for(th) or to) if to == "governor" else to, "thread": th}
            if _subject(th) != "dept-governor":   # the governor's main chat is the Discord one; every other conversation stays in the console
                meta["channel"] = "console"
            return self._post(meta, text)
        return {"task": self._mailed(("mail-send", to, thread or "", text), send)}

    # -- the release's own line

    def _open_versions(self) -> dict[str, str]:
        """The open releases and lots of the GitHub cache (not yet merged into main) -> their kind: `release`, `auto` or `deps`."""
        d = self._store.read("runtime/console-gh.json")
        return {r["version"]: r.get("kind") or "release" for r in (d.get("gh") if isinstance(d, dict) else None) or []
                if isinstance(r, dict) and isinstance(r.get("version"), str)}

    def lines(self) -> list[dict]:
        """The production line of each open release or lot, `release:<version>`: {line, label, enabled, since, text}; a line is stopped by
        its flag operating/RELEASE_OFF/<version> (`since`: the flag's time, UTC; `text`: its first line, the motive)."""
        out = []
        for version, kind in self._open_versions().items():
            flag = self._home / "operating/RELEASE_OFF" / version
            try:
                since = datetime.fromtimestamp(flag.stat().st_mtime, timezone.utc).isoformat()
            except OSError:
                since = None
            text = (self._store.read(flag).strip().splitlines() or [""])[0][:300] if since else ""
            out.append({"line": f"release:{version}", "label": f"{'Lot' if kind in LOT_KINDS else 'Release'} {version}", "enabled": since is None,
                        "since": since, "text": text or None})
        return out

    def _line_set(self, raw: dict) -> dict:
        """Stop or restart a release's line (`release:<version>` of an open release or lot): the flag operating/RELEASE_OFF/<version>.
        No session of it starts, no step, no Livraison gesture, no prefetch while it is set; its conversations go on."""
        self._only(raw, ("line", "enabled"))
        line, on = raw.get("line"), raw.get("enabled")
        version = line[len("release:"):] if isinstance(line, str) and line.startswith("release:") else None
        if version is None or version not in self._open_versions():
            raise _invalid("line : improve ou release:<version ouverte>", "line")
        if not isinstance(on, bool):
            raise _invalid("enabled : true ou false", "enabled")
        flag = self._home / "operating/RELEASE_OFF" / version
        with self._lock:
            if (not flag.exists()) == on:
                raise _conflict(f"la release {version} tourne déjà" if on else f"la release {version} est déjà en pause")
            try:
                if on:
                    flag.unlink(missing_ok=True)
                else:
                    self._store.write(flag, f"release {version} en pause par le Director via la console "
                                      f"{self._clock().astimezone(PARIS).isoformat(timespec='seconds')}\n")
            except OSError as e:
                raise self._unavailable(e)
        return {"task": line}


# ====================================================================== the per-release views
# What the page shows of a release, from the GitHub cache's row of it (`rel`) and from the step files. Pure
# functions of what they are given (the reads are the class's): the rules are the v1 console's.

PRIORITY = {"critical": 0, "high": 1, "medium": 2, "low": 3}
UNSETTLED = ("later", "dig")   # an answer that leaves a question open
STATE_LABELS = {"pr:in-progress", "pr:ready-for-review"}   # an open PR's state (builder.md), stale once merged
LOT_KINDS = ("auto", "deps")
SHAPE_GATE_SINCE = datetime(2026, 10, 6, 22, 50, tzinfo=timezone.utc)   # scopes validated after it need a shaper's verdict per open issue
GRID_LINE = re.compile(r"^[\s*`>-]*GRID #(\d+):\s*(PASS|BLOCKED)\b", re.M)
DEMO_EXT = {".png": "image", ".jpg": "image", ".jpeg": "image", ".gif": "image", ".webp": "image", ".webm": "video", ".mp4": "video", ".md": "md"}
IDEA_TAIL = "\n\n— Idée déposée sur le tableau Auto-amélioration"
MEMO_S = 60            # a shape gate's reading of GitHub: the board asks for every release at each refresh
METRICS_LEDGER = "docs/architecture/metrics-history.md"
NOTES_DIR = "frontend/content/release-notes"
FULL_KINDS = ("release", "deps", "auto")   # the keys of a full make ci request (verify queue)
_STATE_LINE = re.compile(r"\[(WAITING|RUNNING|SUCCESS|FAIL|WARN|SKIP)\] (.+)")


def _ts(s: Any) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=PARIS)
    except ValueError:
        return None


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).astimezone(PARIS).isoformat(timespec="seconds")


def _subject(thread: str) -> str:
    """What a conversation is about: its thread id without the -YYYYmmdd-HHMMSS of a second, third... conversation."""
    return re.sub(r"-\d{8}-\d{6}$", "", thread)


def _nature(version: str) -> str:
    """patch, minor or major: a provisional name's prefix, a number's form; "" otherwise."""
    if m := PROVISIONAL.fullmatch(str(version or "")):
        return NATURES[m[1]]
    t = NUMBER.fullmatch(str(version or "").strip())
    if not t:
        return ""
    x, y, z = map(int, t.groups())
    return "patch" if z else "minor" if y else "major"


def _answers(msgs: list[dict], step: str, version: str, key: str) -> dict:
    """{item id: {answer, at, handled}}: the Director's latest answer to each question (`step` grill, `key` question) or
    finding (review, finding). A message without `answer` (a « Montre-moi ») is none. msgs: oldest first."""
    out = {}
    for m in msgs:
        if m.get(step) == version and m.get(key) and m.get("answer"):
            out[m[key]] = {"answer": m.get("answer", ""), "at": m.get("at", ""), "handled": bool(m.get("handled"))}
    return out


def _follow(msgs: list[dict], step: str, version: str) -> dict:
    """The department's reply to his last answer to each question: {question: {from, at, text}}, the last message of a
    department whose reply_to is the message_id of that answer; a reply without that reply_to is not found."""
    last = {}
    for m in msgs:
        if m.get(step) == version and m.get("question") and m.get("answer"):
            last[m["question"]] = m.get("message_id") or ""
    of = {mid: q for q, mid in last.items() if mid}
    out = {}
    for m in msgs:
        q = of.get(m.get("reply_to") or "")
        if q and m.get("who") != "director":
            out[q] = {"from": m.get("from") or "", "at": m.get("at") or "", "text": (m.get("body") or "")[:600]}
    return out


def _standing(doc: Any, ans: dict | None) -> list[str]:
    """The review's blockers not resolved by a later round nor accepted by him."""
    return [f["id"] for f in (doc or {}).get("findings") or []
            if isinstance(f, dict) and f.get("severity") == "blocker" and f.get("status") != "resolved"
            and ((ans or {}).get(f.get("id")) or {}).get("answer") != "accept"]


def _cites(q: dict, n: int) -> bool:
    """Whether a grill question is about issue n: in its refs, or #n in its text."""
    refs = {int(r) for r in q.get("refs") or [] if str(r).isdigit()}
    text = f"{q.get('question') or ''} {q.get('context') or ''}"
    return n in refs or re.search(rf"#{n}(?!\d)", text) is not None


def _issue_labels(i: dict) -> dict:
    names = [l["name"] for l in i.get("labels") or []]
    pick = lambda pre: [n[len(pre):] for n in names if n.startswith(pre)]   # noqa: E731
    sujets = pick("sujet:")
    return {"priority": (pick("priority:") or [""])[0], "type": (pick("type:") or [""])[0], "depts": pick("dept:"),
            "sujet": (sujets or [""])[0]} | ({"sujets": sujets} if len(sujets) > 1 else {})


def _scope_view(rel: dict, msgs: list[dict], others: list[dict]) -> dict:
    """The release's issues by priority; his latest validation of the scope and the numbers that moved since: `added` (in the
    milestone, not in what he saw), `removed` (he saw it, the milestone no longer has it: found in `others`, the other open
    releases, if any), `recheck`: the exits (an entry follows a decision already taken: shown with its reason, not put back to him)."""
    v = rel["version"]
    merged = {n for p in rel["prs"] if p["state"] == "MERGED" for n in p["issues"]}
    building = {n for p in rel["prs"] if p["state"] == "OPEN" for n in p["issues"]}
    rows = [{"number": i["number"], "title": i["title"], "url": i["url"], "state": i["state"], **_issue_labels(i),
             "pr": "merged" if i["number"] in merged else "open" if i["number"] in building else ""} for i in rel["issues"]]
    rows.sort(key=lambda r: (r["state"] != "OPEN", PRIORITY.get(r["priority"], 9), r["number"]))
    agreed = None
    for m in msgs:
        if m.get("scope") == v and m.get("answer") == "agree" and m["who"] == "director":
            agreed = {"at": m["at"], "handled": m["handled"], "covers": [int(x) for x in m.get("covers", "").split(",") if x.strip().isdigit()]}
    titles = {r["number"]: r["title"] for r in rows}
    moved = sorted(titles.keys() ^ set(agreed["covers"])) if agreed else []
    elsewhere = {i["number"]: {"title": i["title"], "milestone": (r.get("milestone") or {}).get("title") or r["version"]}
                 for r in others if r["version"] != v for i in r["issues"]}
    added = [{"number": n, "title": titles[n]} for n in moved if n in titles]
    removed = [{"number": n, **elsewhere.get(n, {"title": "", "milestone": ""})} for n in moved if n not in titles]
    return {"issues": rows, "agreed": agreed, "moved": moved, "added": added, "removed": removed,
            "recheck": [n for n in moved if n not in titles]}


def _grill_gate(doc: Any, ans: dict, waived: str, shape: Callable[[], dict]) -> dict:
    """Whether a release may be built: the Director waived its grill, or a grill exists, each high-stakes question has a settling
    answer Product has handled, and the shapes pass (`shape`: the shape gate, asked only here)."""
    if waived:
        return {"open": True, "reason": "", "waived": waived, "unanswered": [], "pending": []}
    if not doc:
        return {"open": False, "reason": "pas encore de grill", "unanswered": [], "pending": []}
    unanswered, pending = [], []
    for q in doc["questions"]:
        if not isinstance(q, dict) or q.get("stakes") != "high" or not q.get("id"):
            continue
        a = ans.get(q["id"])
        if not a or a["answer"] in UNSETTLED:
            unanswered.append(q["id"])
        elif not a["handled"]:
            pending.append(q["id"])
    parts = ([f"sans réponse tranchée : {', '.join(unanswered)}"] if unanswered else []) \
        + ([f"réponse pas encore appliquée par Product : {', '.join(pending)}"] if pending else [])
    shape = shape()
    reason = " ; ".join((["questions à enjeu fort " + " ; ".join(parts)] if parts else []) + ([shape["reason"]] if shape["reason"] else []))
    return {"open": not reason, "reason": reason, "unanswered": unanswered, "pending": pending,
            "unshaped": shape["unshaped"], "blocked": shape["blocked"]}


def _shape_gate(validated: datetime | None, issues: list[int] | None, verdicts: dict, doc: Any, ans: dict) -> dict:
    """Whether each open issue of the milestone has been shaped: a `GRID #N: PASS`, or a `GRID #N: BLOCKED` that a grill question citing
    #N settled. Only for releases whose scope was first validated after SHAPE_GATE_SINCE; open otherwise. `issues` None: GitHub could not say."""
    out = {"applies": bool(validated and validated > SHAPE_GATE_SINCE), "validated": validated.isoformat() if validated else "",
           "open": True, "reason": "", "unshaped": [], "blocked": []}
    if not out["applies"]:
        return out
    if issues is None:
        return out | {"open": False, "reason": "issues ouvertes du milestone illisibles (GitHub)"}
    unshaped = [n for n in issues if n not in verdicts]
    blocked = [n for n in issues if verdicts.get(n) == "BLOCKED"]
    if blocked:
        qs = [q for q in (doc or {}).get("questions", []) if isinstance(q, dict) and q.get("id")]
        settled = lambda n: any(_cites(q, n) and (a := ans.get(q["id"])) and a["answer"] not in UNSETTLED and a["handled"] for q in qs)   # noqa: E731
        blocked = [n for n in blocked if not settled(n)]
    parts = ([f"sans shape : {', '.join(f'#{n}' for n in unshaped)}"] if unshaped else []) \
        + ([f"bloquées hors grill : {', '.join(f'#{n}' for n in blocked)}"] if blocked else [])
    return out | {"open": not parts, "reason": " ; ".join(parts), "unshaped": unshaped, "blocked": blocked}


def _review_view(rel: dict, doc: dict | None, ans: dict, auto: Any) -> dict:
    """The review of a release (or the pre-review while PRs are open: `preview`, merged locally); `stale`: the branch moved past the
    head it reviewed, or (pre-review) the open PRs or their heads changed; `unchanged` (a lot): its branch moved, its content didn't
    (`auto`, the lot's `<lot>.auto` file: `same_as`)."""
    reviewed = (doc or {}).get("reviewed") or {}
    seen = str(reviewed.get("head") or "")
    head = rel.get("head") or ""
    covered = {n for p in rel["prs"] for n in p.get("issues") or []}
    open_prs = [p["number"] for p in rel["prs"] if p["state"] == "OPEN"]
    todo = [i["number"] for i in rel["issues"] if i["state"] == "OPEN" and i["number"] not in covered]
    preview = reviewed.get("mode") == "preview"
    heads = {str(p["number"]): p.get("sha") or "" for p in rel["prs"] if p["state"] == "OPEN"}
    seen_prs = {str(k): str(s or "") for k, s in (reviewed.get("pr_heads") or {}).items()}
    prs_moved = preview and (heads.keys() != seen_prs.keys() or any(len(s) < 7 or not heads[k].startswith(s) for k, s in seen_prs.items()))
    unchanged = ""
    if rel.get("kind") == "auto" and doc and head and isinstance(auto, dict) and auto.get("head") == head and auto.get("same_as") == seen:
        unchanged = seen[:8]
    return {"doc": doc, "answers": ans,
            "stale": not unchanged and (bool(doc and head and len(seen) >= 7 and not head.startswith(seen)) or prs_moved),
            "unchanged": unchanged, "preview": preview, "label": "pré-revue (PR ouvertes simulées fusionnées)" if preview else "",
            "integrated": bool(rel["prs"]) and not open_prs and not todo, "open_prs": open_prs, "todo": todo}


def _straight_view(rel: dict, stk: dict | None, rv: dict, final_ci: Callable[[], bool]) -> dict:
    """The mise au carré: what stands between the release and a clean merge into main. Each check {id, level ok|info|warn|bad,
    label, nums, detail}; the ids are the straightener's. `final_ci`: whether its final make ci is asked on the head (asked only when the stack is behind)."""
    v, ms = rel["version"], (rel.get("milestone") or {}).get("title", "")
    prs = rel["prs"]
    merged = [p for p in prs if p["state"] == "MERGED"]
    open_issues = [i for i in rel["issues"] if i["state"] == "OPEN"]
    covered = {n for p in merged for n in p["issues"]}
    checks = []
    s = lambda n: "s" if n > 1 else ""   # noqa: E731

    def add(cid, level, label, nums=(), detail=""):
        checks.append({"id": cid, "level": level, "label": label, "nums": sorted(nums), "detail": detail})

    vm = rel.get("vs_main") or {}
    if vm.get("behind") is None:
        add("rebase", "warn", "Écart avec main inconnu", detail=vm.get("error", ""))
    elif vm["behind"]:
        add("rebase", "bad", f"{vm['behind']} commit{s(vm['behind'])} de main absent{s(vm['behind'])} de la branche : à rebaser",
            detail=f"{vm.get('ahead')} commits d'avance")
    else:
        add("rebase", "ok", "Rebasée sur main", detail=f"{vm.get('ahead')} commits d'avance, aucun de retard")
    tm = rel.get("to_main")
    if not tm:
        add("merge_pr", "warn", "Pas encore de PR vers main")
    else:
        st = tm.get("merge_state") or ""
        if tm.get("mergeable") == "CONFLICTING" or st == "DIRTY":
            add("merge_pr_state", "bad", "PR vers main en conflit", [tm["number"]])
        elif st in ("BEHIND", "BLOCKED", "UNSTABLE"):
            add("merge_pr_state", "warn", {"BEHIND": "PR vers main en retard sur main", "BLOCKED": "PR vers main bloquée (checks ou revue requis)",
                                           "UNSTABLE": "PR vers main : des checks échouent"}[st], [tm["number"]])
        elif st in ("CLEAN", "HAS_HOOKS"):
            add("merge_pr_state", "ok", "PR vers main fusionnable", [tm["number"]])
        else:
            add("merge_pr_state", "info", "Fusionnabilité pas encore calculée par GitHub", [tm["number"]])
        blockers = _standing(rv.get("doc"), rv.get("answers"))
        if not tm.get("draft"):
            add("merge_pr_state", "ok", "PR vers main sortie du brouillon", [tm["number"]])
        elif blockers or not rv.get("doc"):
            add("merge_pr_state", "info", "PR vers main en brouillon", [tm["number"]],
                f"elle le reste tant que la revue a {len(blockers)} bloquant{s(len(blockers))} ouvert{s(len(blockers))}" if blockers
                else "elle le reste jusqu'à la revue de la release")
        else:
            add("merge_pr_state", "warn", "PR vers main en brouillon alors que la revue n'a plus de bloquant", [tm["number"]])
        miss = [i["number"] for i in open_issues if i["number"] not in tm.get("closes", [])]
        if miss:
            add("merge_pr_closes", "bad", f"{len(miss)} issue{s(len(miss))} ne se fermer{'ont' if len(miss) > 1 else 'a'} pas au merge : "
                f"la PR vers main ne {'les' if len(miss) > 1 else 'la'} clôt pas (Closes #N)", miss)
        elif open_issues:
            add("merge_pr_closes", "ok", f"Le merge fermera les {len(open_issues)} issues du milestone")
        silent = [p["number"] for p in merged if p["number"] not in tm.get("mentions", [])]
        if silent:
            add("merge_pr_notes", "warn", f"Description de la PR vers main muette sur {len(silent)} PR{s(len(silent))} intégrée{s(len(silent))}", silent)
        else:
            add("merge_pr_notes", "ok", "Description de la PR vers main à jour des PRs intégrées")
    uncov = [i["number"] for i in open_issues if i["number"] not in covered]
    if uncov:
        add("issues_covered", "warn", f"{len(uncov)} issue{s(len(uncov))} du milestone sans PR intégrée", uncov)
    elif open_issues:
        add("issues_covered", "ok", "Chaque issue ouverte a sa PR intégrée")
    lab = {i["number"]: _issue_labels(i) for i in rel["issues"]}
    nodept = [n for n, l in lab.items() if len(l["depts"]) != 1]
    notype = [n for n, l in lab.items() if not l["type"]]
    noprio = [n for n, l in lab.items() if not l["priority"]]
    if nodept:
        add("issue_labels", "warn", f"{len(nodept)} issue{s(len(nodept))} sans un seul dept:*", nodept)
    if notype:
        add("issue_labels", "warn", f"{len(notype)} issue{s(len(notype))} sans type:*", notype)
    if noprio:
        add("issue_priority", "info", f"{len(noprio)} issue{s(len(noprio))} sans priority:* (à toi de la donner)", noprio)
    if rel["issues"] and not (nodept or notype):
        add("issue_labels", "ok", "Issues étiquetées (type, département)")
    no_ms = [p["number"] for p in prs if p.get("milestone") != ms]
    if ms and no_ms:
        add("pr_milestone", "warn", f"{len(no_ms)} PR{s(len(no_ms))} sans le milestone {ms}", no_ms)
    elif ms and prs:
        add("pr_milestone", "ok", f"PRs au milestone {ms}")
    stale = [p["number"] for p in merged if set(p.get("labels") or []) & STATE_LABELS]
    if stale:
        add("pr_state_labels", "warn", f"{len(stale)} PR{s(len(stale))} intégrée{s(len(stale))} garde{'nt' if len(stale) > 1 else ''} une étiquette d'état (pr:in-progress, pr:ready-for-review)", stale)
    # An issue of another release's milestone: two releases claim the work. One without a milestone: often only cited (Refs #N).
    foreign = [(p["number"], n, f["milestone"]) for p in prs for n in p["issues"]
               if (f := (rel.get("foreign") or {}).get(str(n))) and f["milestone"] != ms]
    for other, level, label in ((True, "warn", "sur une issue d'un autre milestone"), (False, "info", "sur une issue sans milestone")):
        xs = [x for x in foreign if bool(x[2]) == other]
        if xs:
            add("pr_foreign_issue", level, f"{len(xs)} PR{s(len(xs))} travaille{'nt' if len(xs) > 1 else ''} {label}",
                {p for p, _, _ in xs}, " · ".join(f"#{p} → #{n}" + (f" ({m})" if m else "") for p, n, m in xs))
    unlinked = [p["number"] for p in prs if not p["issues"]]
    if unlinked:
        add("pr_unlinked", "info", f"{len(unlinked)} PR{s(len(unlinked))} sans issue liée", unlinked)
    head = rel.get("head") or ""
    if not stk:
        add("stack", "warn", "Pas de stack live pour cette release")
    elif stk.get("status") == "building":
        add("stack", "info", "Stack en déploiement", detail=stk.get("detail", ""))
    elif stk.get("status") != "up":
        add("stack", "bad", f"Stack {stk.get('status')}", detail=stk.get("detail", ""))
    elif stk.get("deployed") and head.startswith(stk["deployed"]):
        add("stack", "ok", f"Stack à jour ({stk['deployed']})")
    elif final_ci():   # its make ci final is asked on the head: the redeploy is due now
        add("stack", "warn", "Stack en retard sur la branche", detail=f"déployée {stk.get('deployed') or '?'}, branche {head[:8]}")
    else:
        add("stack", "info", "Stack en retard sur la branche : à la demande, ou au make ci final",
            detail=f"déployée {stk.get('deployed') or '?'}, branche {head[:8]}")
    rank = {"ok": 0, "info": 1, "warn": 2, "bad": 3}
    return {"checks": checks, "level": max((c["level"] for c in checks), key=rank.get, default="ok"),
            "open": sum(1 for c in checks if c["level"] in ("warn", "bad"))}


class _Checks:
    """The Livraison's checks, {id, level ok|warn|bad, label, detail, step, nums}, in the order they are added."""

    def __init__(self):
        self.rows: list[dict] = []

    def add(self, cid, level, label, detail="", step="", nums=()):
        self.rows.append({"id": cid, "level": level, "label": label, "detail": detail, "step": step, "nums": sorted(nums)})

    def result(self, head: str, left: list[dict] | None = None) -> dict:
        return {"checks": self.rows, "ready": all(c["level"] == "ok" for c in self.rows), "head": head,
                "notes_left": [{"sha": c["sha"], "pr": c["pr"], "subject": c["subject"]} for c in left or []]}


def _s(n: int) -> str:
    return "s" if n > 1 else ""


def _review_check(c: _Checks, v: str, R: dict, running: set) -> None:
    """The Livraison's review condition, a release's or a lot's: done, without a standing blocker nor a « rethink »."""
    blockers, doc = _standing(R.get("doc"), R.get("answers")), R.get("doc")
    name = R["label"][:1].upper() + R["label"][1:] if R.get("preview") else "Revue"
    if f"release-review-{v}" in running or R.get("requested") is not None:
        c.add("review", "warn", "Revue en cours", step="review")
    elif not doc:
        c.add("review", "warn", "Revue pas encore faite", step="review")
    elif blockers or doc.get("verdict") == "rethink":
        c.add("review", "bad", f"{name} : {len(blockers)} bloquant{_s(len(blockers))}" if blockers else f"{name} : à repenser", step="review")
    else:
        c.add("review", "ok", f"{name} sans bloquant" + (" (la branche a bougé depuis)" if R.get("stale") else
                                                         f" (contenu inchangé depuis {R['unchanged']})" if R.get("unchanged") else ""), step="review")


def _to_main_check(c: _Checks, tm: Any, step: str, missing: str) -> None:
    """The PR to main: present, not a draft, mergeable on GitHub's merge state."""
    if not tm:
        c.add("to_main", "warn", "Pas encore de PR vers main", missing, step=step)
    elif tm.get("draft"):
        c.add("to_main", "warn", f"PR vers main #{tm['number']} en brouillon", step=step)
    elif tm.get("merge_state") not in ("CLEAN", "HAS_HOOKS"):
        c.add("to_main", "warn", f"PR vers main #{tm['number']} pas fusionnable ({(tm.get('merge_state') or 'pas encore calculé').lower()})", step=step)
    else:
        c.add("to_main", "ok", f"PR vers main #{tm['number']} fusionnable")


def _lot_ci_check(c: _Checks, rel: dict, now: datetime) -> None:
    """A lot's Livraison make ci line: the last full make ci of its head green (rel.ci_runs, newest first); otherwise what is under
    way (rel.ci_pending) or that nothing runs: the builder and the maestro relaunch it."""
    head, P = rel["head"], rel.get("ci_pending")
    hm = lambda s: (_ts(s) or now.astimezone(PARIS)).astimezone(PARIS).strftime("%H:%M")   # noqa: E731
    run = next((r for r in rel.get("ci_runs") or [] if head and r["sha"] == head), None)
    if run and run["status"] == "green":
        return c.add("ci", "ok", f"make ci complet vert sur {head[:8]} ({(run['finished_at'] or '')[:16].replace('T', ' ')})")
    fact = (f"Dernier make ci complet {run['status']} sur {head[:8]}" if run
            else f"Aucun make ci complet sur la tête {head[:8]}" if head else "Pas de tête de branche")
    why = run and (", ".join(run["failed"]) or run.get("reason") or "")
    level = "bad" if run and run["status"] == "red" else "warn"
    if not P:
        return c.add("ci", level, fact, " · ".join(filter(None, [why, "rien ne tourne : demande-le dans la conversation du lot"])))
    state = {"queued": f"make ci en file depuis {hm(P['since'])} sur {(P.get('sha') or '')[:8]}",
             "running": f"make ci en cours depuis {hm(P['since'])}",
             "builder": "le builder du lot le lance après ci-fast"}[P["state"]]
    c.add("ci", level, state, " · ".join(filter(None, [fact, why])))


def _vs_main_check(c: _Checks, rel: dict, rebase: str) -> None:
    vm = rel.get("vs_main") or {}
    if vm.get("error"):
        c.add("vs_main", "warn", "Écart avec main illisible", vm["error"])
    elif vm.get("behind"):
        c.add("vs_main", "warn", f"{vm['behind']} commit{_s(vm['behind'])} de main manque{'nt' if vm['behind'] > 1 else ''} à {rel['branch']}", rebase)
    else:
        c.add("vs_main", "ok", f"À jour de main ({vm.get('ahead') or 0} commit{_s(vm.get('ahead') or 0)} d'avance)")


def _lot_ship_view(rel: dict, R: dict, running: set, now: datetime) -> dict:
    """The Livraison of an auto lot: a release's conditions that apply to a batch of tests (no cadrage, grill, mise au carré, ledger nor
    notes): no PR still open on the branch, the review without a standing blocker, the branch up to date with main, its PR to main
    present, not a draft, mergeable, closing every open issue a PR merged into the lot works on, the last full make ci of its head green."""
    c = _Checks()
    br, open_prs = rel["branch"], [p["number"] for p in rel["prs"] if p["state"] == "OPEN"]
    merged = sum(1 for p in rel["prs"] if p["state"] == "MERGED")
    if open_prs:
        c.add("build", "warn", f"Construction : {len(open_prs)} PR{_s(len(open_prs))} encore ouverte{_s(len(open_prs))} sur {br}",
              "chacune fusionnée par bin/auto-merge si toutes ses règles tiennent, sinon fermée par le maestro", step="build", nums=open_prs)
    else:
        c.add("build", "ok", f"Construction intégrée : {merged} PR{_s(merged)} fusionnée{_s(merged)} sur {br}", step="build")
    _review_check(c, rel["version"], R, running)
    _vs_main_check(c, rel, "le maestro rebase le lot sur main (norms/L5-quality.md § « Branches auto/<date> » 5)")
    tm = rel.get("to_main")
    _to_main_check(c, tm, "",
                   "le maestro l'ouvre dès que le lot clos n'a plus de PR ouverte (norms/L5-quality.md § « Branches auto/<date> » 5)"
                   if rel.get("closed") else
                   f"le maestro l'ouvre à l'échéance, le {rel['date']}, ou dès qu'il est clos et n'a plus de PR ouverte (norms/L5-quality.md § « Branches auto/<date> » 5)")
    covered = {n for p in rel["prs"] if p["state"] == "MERGED" for n in p["issues"]}
    open_issues = [i["number"] for i in rel.get("issues") or [] if i["state"] == "OPEN" and i["number"] in covered]
    if tm and (miss := [n for n in open_issues if n not in tm.get("closes", [])]):
        c.add("merge_pr_closes", "bad", f"{len(miss)} issue{_s(len(miss))} ne se fermer{'ont' if len(miss) > 1 else 'a'} pas au merge : "
              f"la PR vers main ne {'les' if len(miss) > 1 else 'la'} clôt pas (Closes #N)",
              "chacune liée à une PR fusionnée dans le lot (governor.md § Auto validation)", nums=miss)
    elif tm and open_issues:
        c.add("merge_pr_closes", "ok", f"Le merge fermera les {len(open_issues)} issue{_s(len(open_issues))} des PRs du lot")
    _lot_ci_check(c, rel, now)
    return c.result(rel["head"])


def _deps_ship_view(rel: dict, now: datetime) -> dict:
    """The Livraison of a deps lot: its PR to main present, not a draft, mergeable; its Guildery review without a blocker, on its last
    commit; the branch up to date with main; the last full `make ci` of its head green."""
    c = _Checks()
    tm = rel.get("to_main")
    _to_main_check(c, tm, "build", f"bin/build --deps {rel['month']} l'ouvre, label deps, une fois le lot vert "
                   "(norms/L5-quality.md § « Mises à jour de dépendances » 2)")
    pr = next((p for p in rel["prs"] if tm and p["number"] == tm["number"]), None)
    rv = (pr or {}).get("review")
    n = int(m[1]) if rv and (m := re.search(r"(\d+)\s*blockers?\b", rv["verdict"], re.I)) else 0
    after = rv and pr.get("last_commit") and (_ts(pr["last_commit"]) or datetime.min.replace(tzinfo=timezone.utc)) \
        > (_ts(rv["at"]) or datetime.max.replace(tzinfo=timezone.utc))
    if not pr:
        c.add("review", "warn", "Revue Guildery : pas encore de PR", step="build")
    elif not rv:
        c.add("review", "warn", "Revue Guildery pas encore faite", step="build", nums=[pr["number"]])
    elif n or rv["needs_fixes"] or rv["base_blocked"]:
        c.add("review", "bad", f"Revue Guildery : {n} bloquant{_s(n)}" if n else "Revue Guildery : corrections demandées",
              rv["verdict"], step="build", nums=[pr["number"]])
    elif after:
        c.add("review", "warn", "Commits poussés depuis la revue Guildery, pas encore revus", rv["verdict"], step="build", nums=[pr["number"]])
    else:
        c.add("review", "ok", "Revue Guildery sans bloquant", rv["verdict"], step="build")
    _vs_main_check(c, rel, "le maestro le rebase sur main, puis relance son make ci complet")
    _lot_ci_check(c, rel, now)
    return c.result(rel["head"])


def _ship_view(rel: dict, views: dict, running: set, left: list[dict], inklyne_dir: str, now: datetime) -> dict:
    """The Livraison tab: every condition of his merge into main, each a check; `ready` when all are ok (the merge, re-checked by ship-merge).
    `left`: the commits since the notes' last edit he hasn't said they cover."""
    v, tm, f = rel["version"], rel.get("to_main"), rel.get("ship_facts") or {}
    c = _Checks()
    P, G, R, X = views["scope"], views["grill"], views["review"], views["straight"]
    recheck, added = P.get("recheck") or [], [i["number"] for i in P.get("added") or []]
    if not P.get("agreed"):
        c.add("scope", "warn", "Cadrage à valider", step="scope")
    elif recheck:
        c.add("scope", "warn", f"Cadrage : {len(recheck)} changement{_s(len(recheck))} à revalider depuis ta validation", step="scope", nums=recheck)
    else:
        c.add("scope", "ok", f"Cadrage validé à {len(P['agreed']['covers'])} issues"
              + (f" · +{len(added)} entrée{_s(len(added))} depuis" if added else ""), step="scope", nums=added)
    gate = G.get("gate") or {}
    c.add("grill", "ok" if gate.get("open") else "warn",
          ("Grill levé" if gate.get("waived") else "Grill passé") if gate.get("open") else f"Grill : {gate.get('reason') or 'à faire'}", step="grill")
    merged = sum(1 for p in rel["prs"] if p["state"] == "MERGED")
    if R.get("integrated"):
        c.add("build", "ok", f"Construction : {merged}/{len(rel['prs'])} PRs intégrées", step="build")
    else:
        c.add("build", "warn", f"Construction : {len(R.get('open_prs') or [])} PR ouverte(s), {len(R.get('todo') or [])} issue(s) sans PR",
              step="build", nums=(R.get("open_prs") or []) + (R.get("todo") or []))
    _review_check(c, v, R, running)
    if f"straighten-{v}" in running or X.get("requested") is not None:
        c.add("straight", "warn", "Mise au carré en cours", step="straight")
    elif X.get("open"):
        c.add("straight", "bad" if X.get("level") == "bad" else "warn", f"Mise au carré : {X['open']} point{_s(X['open'])} à reprendre", step="straight")
    else:
        c.add("straight", "ok", "Mise au carré en ordre", step="straight")
    _to_main_check(c, tm, "straight", "la mise au carré la crée")

    L = f.get("ledger") or {}
    redo = "`make ci` sur le dernier commit de la branche, puis un commit du seul ledger (la ligne que le run y écrit)"
    if not L or L.get("error"):
        c.add("ledger", "warn", "Ledger illisible", L.get("error", "pas de tête de branche"))
    elif not (L["only_ledger"] and L["row"]):
        c.add("ledger", "warn", f"Le dernier commit de la branche n'ajoute pas de ligne au ledger ({METRICS_LEDGER})", redo)
    elif not L["run"]:
        c.add("ledger", "warn", f"Ligne « {L['row']} » au ledger, mais aucun `make ci` complet trouvé sur {L['parent'][:8]}",
              f"le commit d'avant le ledger : pas de logs/ci/runs/{L['parent'][:8]}….full dans les worktrees de {inklyne_dir}. "
              "Lance `make ci` sur ce commit depuis l'un d'eux, ou refais le run et le commit du ledger sur la tête")
    elif L["run"]["result"] != "green":
        c.add("ledger", "bad", f"`make ci` rouge sur {L['parent'][:8]} ({L['run']['failed'] or '?'} échec(s), {L['run']['date']})", redo)
    elif L["run"]["dirty"]:
        c.add("ledger", "bad", f"`make ci` vert sur {L['parent'][:8]}, mais l'arbre était modifié", redo)
    else:
        c.add("ledger", "ok", f"Ligne « {L['row']} » au ledger sur un `make ci` vert ({L['parent'][:8]}, {L['run']['date'][:16].replace('T', ' ')} UTC)",
              f"worktree {L['run']['tree']}")

    N = f.get("notes") or {}
    if not N or N.get("error"):
        c.add("notes", "warn", "Release notes illisibles", N.get("error", "pas de tête de branche"))
    elif N["missing"]:
        c.add("notes", "bad", f"Release notes absentes : {', '.join(N['missing'])}", f"{NOTES_DIR}/, skill /release-notes")
    elif left:
        c.add("notes", "warn", f"Release notes plus anciennes que {len(left)} changement{_s(len(left))}",
              f"dernière édition des notes : {N['last'][:8]} ; les changements depuis, hors docs :", nums=[x["pr"] for x in left if x["pr"]])
    else:
        c.add("notes", "ok", "Release notes à jour de la branche"
              + (f" ({len(N['after'])} changement{_s(len(N['after']))} couvert{_s(len(N['after']))} selon toi)" if N["after"] else ""))
    hits = N.get("lexicon") or []
    where = lambda h: f"« {h['term']} » dans {h['file'].removeprefix(NOTES_DIR + '/').removeprefix('frontend/content/')}:{h['line']}"   # noqa: E731
    if not N or N.get("error") or N.get("lexicon_error"):
        c.add("copy", "warn", "Lexique hors app illisible", N.get("lexicon_error") or N.get("error", "pas de tête de branche"))
    elif hits:
        c.add("copy", "bad", f"Lexique hors app : {where(hits[0])}" + (f" et {len(hits) - 1} autre{_s(len(hits) - 1)}" if len(hits) > 1 else "") + " (grill 1.4.0 q8)",
              " · ".join(map(where, hits)) + " : à reformuler (Marketing) ; la liste : operating/copy-lexicon.json")
    else:
        c.add("copy", "ok", "Notes et landings sans mot interdit")
    return c.result(rel["head"], left)


def _release_sessions(rel: dict, sess: list[dict]) -> dict:
    """The recorded sessions that worked on a release: scoped to it, to one of its PRs or issues, or to one of its steps."""
    v = rel["version"]
    nums = {p["number"] for p in rel["prs"]} | {i["number"] for i in rel["issues"]}
    keys = {f"{k}-{n}" for k in ("pr", "issue") for n in nums} | {f"{k}-{v}" for k in ("release", "scope", "grill", "review", "straighten")}
    rows = [s for s in sess if re.sub(r"^(auto|deps)/", r"\1-", str(s["scope"].get("release") or "").removeprefix("release/")).lstrip("v") == v
            or keys & set(s["scope"].get("items") or [])]
    starts = sorted(s["started_at"] for s in rows if s.get("started_at"))
    return {"count": len(rows), "cost_usd": round(sum(s.get("cost_usd") or 0 for s in rows), 2), "first": starts[0] if starts else None}


class _NoName:
    nature = ""


def _no_clock() -> float:
    raise RuntimeError("ReleaseFlow needs a monotonic clock (monotonic=...) to guard duplicates")
