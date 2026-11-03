"""_release_pull: one PR of an open release, and the sections of a release's page (scope, grill, build, review...): what the console shows of each."""
from __future__ import annotations

from typing import TYPE_CHECKING

from guildery.service._release_common import _Board, FINDING_ANSWERS, _names

if TYPE_CHECKING:
    from guildery.service.release_flow import ReleaseFlow


FINDING_ALIAS = {"follow-up": "issue"}                              # one button for both: a read says "issue"


class Pulls:
    """One PR and the sections of a release; `o` is the ReleaseFlow that owns the state."""

    def __init__(self, o: "ReleaseFlow"):
        self._o = o

    def one(self, ident: str, n: int, *, diff: str | None = None) -> dict | None:
        """One PR of an open release (None when it is not one of its PRs): the PR, its reason, CI, TL;DR, review,
        Director's verdict, sessions, demos, stack and the issues it answers. With `diff` (`3`, `fn` or `all`: the context lines), its patch instead,
        read from the product's checkout: {n, sha, base, ctx, files: [{path, status, additions, deletions, hunks}]} or {error}."""
        board = self._o._open()
        view = board.views.get(ident)
        p = next((x for x in (view or {}).get("prs") or [] if x.get("number") == n), None)
        if not p:
            return None
        if diff is not None:
            return self._o._sync.diff(n, diff)
        f = board.pull_facts(p)
        rev = p.get("review") or {}
        v = f.get("verdict")
        wanted = set(p.get("issues") or [])
        why = [{"n": i["number"], "title": i.get("title") or "", "reason": [str(x) for x in i.get("reason") or []]}
               for i in view.get("issues") or [] if isinstance(i, dict) and i.get("number") in wanted]
        media = [{"path": d["path"], "kind": d["kind"]} for d in f.get("demos") or []]
        return {
            "release": ident, "pull": self.row(p, board), "reasonKey": f.get("key"),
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

    def row(self, p: dict, board: _Board | None) -> dict:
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
            "settled": self._o._boards.settled(a)}

    def sections(self, ident: str, view: dict, board: _Board) -> dict:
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
        out["build"] = {"pulls": [self.row(p, board) for p in view.get("prs") or []], "integrated": bool(rev.get("integrated")), "todo": rev.get("todo") or []}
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
