"""release_flow: the life of a product release, as the console reads and drives it.

One service for what the console's gateway spread over a dozen modules: the board (`list`), one release
(`view`, `pull`) and the Director's commands on a release (`command`): the plan, a new release, the grill
(answer, "show me", free message), the review's findings, the release's own line (its switch). The reads
are assembled from the state files (the GitHub cache `runtime/console-gh.json`, the plan
`operating/release-plan.json`, the archives `bridge/archives/*.release.json`) and from what a `Live` gives
(the per-release views the v1 console computes: scope, grill, review, straightening, Livraison). The
scans themselves (bin/grill, bin/release-review, bin/straighten...) are scripts: this service only reads
their files.

Results are plain JSON-shaped dicts named as the contract's views (the gateway validates them); a refused
command raises `ReleaseRefused(code, message, field)`, the caller maps the code to its status
(invalid, conflict, unavailable). Nothing here reads the environment, the system clock or a subprocess:
the ports (store, GitHub, wake, departments, policy, clocks) are passed in.
"""
from __future__ import annotations

import re
import secrets
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Protocol
from zoneinfo import ZoneInfo

from guildery.domain.policy import Policy
from guildery.domain.release_model import AUTO_LOT, PROVISIONAL, VERSION, parse_name
from guildery.repository.github import Github, GithubError
from guildery.repository.state_store import StateStore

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
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,79}$")
_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
_CTRL = re.compile(r"[\x00-\x1f\x7f]")
_REVIEW_ALIAS = {"issue": "follow-up"}
KINDS = ("release-plan-add", "release-plan-order", "release-new", "grill-answer", "grill-visual", "grill-message",
         "review-answer", "line-set")   # the command kinds `command` serves


class ReleaseRefused(Exception):
    """A command that wrote nothing: `code` is invalid, conflict or unavailable."""

    def __init__(self, code: str, message: str, field_: str | None = None):
        super().__init__(message)
        self.code, self.message, self.field = code, message, field_


@dataclass
class Board:
    """What the v1 console computes per open release, handed over by a `Live`.

    views: the open releases' views (`release_view`), in the v1's order. proposals: the names the next
    release of each nature would take. talk: the grill's free conversation per release. stage: a PR's
    stage (its step on the board). pull_facts: what the v1 knows of a PR (stage, reason, verdict, sessions, demos)."""
    views: dict[str, dict] = field(default_factory=dict)
    proposals: dict | None = None
    talk: dict[str, list[dict]] = field(default_factory=dict)
    stage: Callable[[dict], str | None] = lambda p: None
    pull_facts: Callable[[dict], dict] = lambda p: {}


class Live(Protocol):
    def board(self) -> Board:
        """The board as the v1 console computes it now."""

    def refresh(self) -> None:
        """Ask the v1 to read GitHub again (after a write that changes it)."""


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
    """Public verbs: list, view, pull, command (the kinds it serves are `KINDS`)."""

    def __init__(self, store: StateStore, github: Github, live: Live, *, home: Path | str, repo: str,
                 policy: Policy, departments: Callable[[], Iterable[str]], wake: Callable[[], None],
                 clock: Callable[[], datetime] | None = None, monotonic: Callable[[], float] | None = None):
        self._store, self._github, self._live = store, github, live
        self._home, self._repo = Path(home), repo
        self._policy, self._departments, self._wake = policy, departments, wake
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._mono = monotonic or _no_clock
        self._lock = threading.Lock()         # one write at a time, and the duplicate guard with it
        self._launch = threading.Lock()       # one launch of a release at a time (GitHub calls can be long)
        self._recent: dict[tuple, float] = {}
        self._handlers: dict[str, Callable[[dict], dict]] = {
            "release-plan-add": self._plan_add, "release-plan-order": self._plan_order, "release-new": self._new,
            "grill-answer": self._grill_answer, "grill-visual": self._grill_visual, "grill-message": self._grill_message,
            "review-answer": self._review_answer, "line-set": self._line_set,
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
        return self._board(self._live.board())[0]

    def view(self, ident: str) -> dict | None:
        """One release: its row and its sections (scope, grill, build, review, straighten, ci, notes, ship, facts);
        a shipped or planned one has no live view (post-mortem and cost from its archive). None: unknown."""
        board = self._live.board()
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

    def pull(self, ident: str, n: int) -> dict | None:
        """One PR of an open release (None when it is not one of its PRs): the PR, its reason, CI, TL;DR, review,
        Director's verdict, sessions, demos, stack and the issues it answers."""
        board = self._live.board()
        view = board.views.get(ident)
        p = next((x for x in (view or {}).get("prs") or [] if x.get("number") == n), None)
        if not p:
            return None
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

    # ------------------------------------------------------------- the board

    def _board(self, board: Board) -> tuple[dict, dict]:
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

    def _pull(self, p: dict, board: Board | None) -> dict:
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

    def _sections(self, ident: str, view: dict, board: Board) -> dict:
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
            self._live.refresh()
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

    # -- the release's own line

    def _open_versions(self) -> set[str]:
        d = self._store.read("runtime/console-gh.json")
        return {r["version"] for r in (d.get("gh") if isinstance(d, dict) else None) or [] if isinstance(r, dict) and isinstance(r.get("version"), str)}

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


class _NoName:
    nature = ""


def _no_clock() -> float:
    raise RuntimeError("ReleaseFlow needs a monotonic clock (monotonic=...) to guard duplicates")
