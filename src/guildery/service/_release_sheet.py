"""_release_sheet: one release's sheet: its scope, grill, review, straightening and delivery as the page shows them, the auto and deps lots, the `make ci` runs, from the GitHub cache's row of it and the step files (`bridge/grills`, `bridge/release-reviews`, `bridge/straighten`)."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

from guildery.domain.release_model import VERSION
from guildery.repository.github import GithubError
from guildery.service._release_common import _issue_labels, _subject, _ts
from guildery.service._release_ship import _deps_ship_view, _lot_ship_view, _release_sessions, _ship_view, _straight_view

if TYPE_CHECKING:
    from guildery.service.release_flow import ReleaseFlow


PRIORITY = {"critical": 0, "high": 1, "medium": 2, "low": 3}
UNSETTLED = ("later", "dig")   # an answer that leaves a question open
SHAPE_GATE_SINCE = datetime(2026, 10, 6, 22, 50, tzinfo=timezone.utc)   # scopes validated after it need a shaper's verdict per open issue
GRID_LINE = re.compile(r"^[\s*`>-]*GRID #(\d+):\s*(PASS|BLOCKED)\b", re.M)
MEMO_S = 60            # a shape gate's reading of GitHub: the board asks for every release at each refresh
FULL_KINDS = ("release", "deps", "auto")   # the keys of a full make ci request (verify queue)
_STATE_LINE = re.compile(r"\[(WAITING|RUNNING|SUCCESS|FAIL|WARN|SKIP)\] (.+)")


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


def _cites(q: dict, n: int) -> bool:
    """Whether a grill question is about issue n: in its refs, or #n in its text."""
    refs = {int(r) for r in q.get("refs") or [] if str(r).isdigit()}
    text = f"{q.get('question') or ''} {q.get('context') or ''}"
    return n in refs or re.search(rf"#{n}(?!\d)", text) is not None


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


class Sheet:
    """A release's sheet; `o` is the ReleaseFlow that owns the state (store, home, clock, GitHub...)."""

    def __init__(self, o: "ReleaseFlow"):
        self._o = o

    def _doc(self, folder: str, version: str, items: str) -> dict | None:
        """A step's document, or None (not written yet, unreadable, or without its `items` list)."""
        doc = self._o._store.read(f"{folder}/{version}.json")
        return doc if isinstance(doc, dict) and isinstance(doc.get(items), list) else None

    def _step_files(self, folder: str, version: str) -> dict:
        """`requested` (when its request file stands) and `failed` (its text) of a step."""
        d = self._o._home / folder
        return {"requested": self._o._store.read(d / f"{version}.request").strip() if (d / f"{version}.request").exists() else None,
                "failed": self._o._store.read(d / f"{version}.failed").strip()}

    def _queued(self) -> list[dict]:
        """The make ci requests waiting, in the order the worker takes them (front first, then a release's, a deps lot's, an auto lot's, ci-fast)."""
        def order(r: dict) -> tuple:
            ns = str(r.get("id") or "").split("-", 1)[0]
            at = r.get("front_at")
            at = at if isinstance(at, int) and at > 0 else 0
            return (0 if at else 1, -at, next((i for i, k in enumerate(FULL_KINDS) if r.get(k)), len(FULL_KINDS)), int(ns) if ns.isdigit() else 0)
        rows = (self._o._store.read(p) for p in (self._o._runtime / "verify/queue").glob("*.json"))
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
            for line in self._o._store.read(Path(r["output_log"])).splitlines():
                if m := _STATE_LINE.fullmatch(line):
                    last[m[2]] = m[1]
            failed = [re.sub(r"[^a-z0-9]+", "-", n.lower()).rstrip("-") for n, st in last.items() if st == "FAIL"]
        return failed

    def ci_runs(self, branch: str) -> list[dict]:
        """Every full make ci of a release or an auto lot, newest first: the queue's results (`release`/`auto`/`deps` key) and the
        ledgers import-full copied from that branch."""
        kind, key = branch.split("/", 1)   # release/<x.y.z> or auto/<date>
        res = self._o._runtime / "verify/results"
        rows = []
        for p in [*res.glob(f"*-{kind}-{key}-*.json"), *res.glob("full-*.json")]:
            r = self._o._store.read(p)
            if not isinstance(r, dict) or r.get("mode") != "full" or not (r.get(kind) == key or (r.get("source") == "ledger" and r.get("branch") == branch)):
                continue
            rows.append({k: r.get(k) for k in ("id", "sha", "status", "source", "finished_at", "wait_s", "duration_s", "reason")}
                        | {"failed": self._failed_checks(r), "prep": r.get("prep")})
        return sorted(rows, key=lambda x: _ts(x["finished_at"]) or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

    def _lot_closed(self, v: str) -> dict | None:
        """The closing of a lot (its .closed marker): {by: seuil|director, at}; None while it is open. An unreadable marker still closes it."""
        p = self._o._runtime / f"auto-lots/{v}.closed"
        if not p.exists():
            return None
        try:
            d = json.loads(self._o._store.read(p))
        except ValueError:
            d = {}
        d = d if isinstance(d, dict) else {}
        return {"by": d.get("by") if d.get("by") in ("seuil", "director") else "seuil", "at": str(d.get("at") or "")}

    def _ci_pending(self, rel: dict, lot_sess: list[dict]) -> dict | None:
        """A lot's make ci under way, {state, since, sha}: `running` in the queue's slot, `queued`, else `builder` while a session of the
        lot runs and no run is green on the head. None: nothing runs."""
        kind, key = rel["branch"].split("/", 1)
        cur = self._o._store.read("runtime/verify/current.json")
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
        req = self._o._store.read(f"bridge/straighten/{rel['version']}.ci.json")
        at = _ts(req.get("at")) if isinstance(req, dict) and req.get("head") == rel.get("head") else None
        if at and not any((_ts(r.get("finished_at")) or at) > at for r in runs):
            return req["at"]
        cur = self._o._store.read("runtime/verify/current.json")
        pending = [r for r in [*self._queued(), cur] if isinstance(r, dict) and r.get("release") == rel["version"]]
        return pending[0].get("requested_at") if pending else None

    def _final_ci_on(self, v: str, head: str) -> bool:
        """The release's final make ci asked on `head`: queued, in the slot or answered."""
        if not head:
            return False
        vd = self._o._runtime / "verify"
        if any(next((vd / q).glob(f"*-release-{v}-{head[:8]}.json"), None) for q in ("queue", "results")):
            return True
        cur = self._o._store.read(vd / "current.json")
        return isinstance(cur, dict) and cur.get("release") == v and cur.get("sha") == head

    def _notes_left(self, rel: dict) -> list[dict]:
        """The commits since the notes' last edit he hasn't said they cover (by PR number, a rebase keeps it, or sha)."""
        after = ((rel.get("ship_facts") or {}).get("notes") or {}).get("after") or []
        got = self._o._store.read("operating/release-notes-ok.json")
        ok = ((got.get("releases") if isinstance(got, dict) else None) or {}).get(rel["version"]) or {}
        return [c for c in after if c["pr"] not in (ok.get("prs") or []) and c["sha"] not in (ok.get("shas") or [])]

    def _shape(self, version: str, validated: datetime | None, doc: Any, ans: dict) -> dict:
        """The shape gate of a release (see `_shape_gate`): the shaper's verdicts, and the milestone's open issues from GitHub."""
        applies = bool(validated and validated > SHAPE_GATE_SINCE)
        issues = self._open_issues(version) if applies else None
        verdicts: dict[int, str] = {}
        if applies and issues is not None:
            files = sorted((self._o._home / "bridge/meetings").glob("*/shape-*.md"), key=lambda p: (p.parent.name, p.stat().st_mtime, p.name))
            for p in files:
                for m in GRID_LINE.finditer(self._o._store.read(p)):
                    verdicts[int(m[1])] = m[2]
        return _shape_gate(validated, issues, verdicts, doc, ans)

    def _open_issues(self, version: str) -> list[int] | None:
        """The open issues of a release's milestone, None when GitHub cannot say (kept MEMO_S seconds)."""
        def read():
            try:
                ms = next((m["title"] for m in self._o._github.api(f"repos/{self._o._repo}/milestones?state=all&per_page=100")
                           if m["title"].lstrip("v") == version), "") if self._o._repo else ""
                return sorted(i["number"] for i in self._o._github.issues(milestone=ms, fields="number", limit=500)) if ms else None
            except (GithubError, TypeError, KeyError):
                return None
        return self._o._boards.remember(("issues", version), MEMO_S, read)

    def view(self, rel: dict, msgs: list[dict], stks: list[dict], running: set, sess: list[dict], others: list[dict]) -> dict:
        """One release as the page shows it: GitHub's row of it and each step's view (a lot: its review and its Livraison only)."""
        v, now = rel["version"], self._o._clock()
        rs = _release_sessions(rel, sess)
        facts = {"cost_usd": rs["cost_usd"], "count": rs["count"]}
        if rel.get("kind") == "deps":   # a deps lot: its PR and its Livraison only, its make ci read live
            rel = rel | {"ci_runs": self.ci_runs(rel["branch"])}
            rel = rel | {"ci_pending": self._ci_pending(rel, [s for s in sess if s["status"] == "running" and s.get("role") == f"deps-{rel['month']}"])}
            return rel | {"review": {}, "ship": _deps_ship_view(rel, now), "facts": facts,
                          "opened_at": next((p["created"] for p in rel["prs"] if p.get("created")), None)}
        doc = self._doc("bridge/release-reviews", v, "findings")
        auto = None
        if rel.get("kind") == "auto" and doc:   # a skipped round of the lot's review
            try:
                auto = json.loads(self._o._store.read(f"bridge/release-reviews/{v}.auto") or "null")
            except ValueError:
                pass
        rv = _review_view(rel, doc, _answers(msgs, "review", v, "finding"), auto) | self._step_files("bridge/release-reviews", v)
        if rel.get("kind") == "auto":   # a lot: closed by its marker, its make ci read live
            lot_sess = [s for s in sess if s["status"] == "running" and s.get("release") == rel["branch"]]
            rel = rel | {"closed": self._lot_closed(v), "ci_runs": self.ci_runs(rel["branch"])}
            rel = rel | {"ci_pending": self._ci_pending(rel, lot_sess)}
            return rel | {"review": rv, "ship": _lot_ship_view(rel, rv, running, now), "facts": facts, "opened_at": rel["date"]}
        stk = next((s for s in stks if s.get("branch") == rel["branch"]), None)
        gdoc = self._doc("bridge/grills", v, "questions")
        gans = _answers(msgs, "grill", v, "question")
        wf = self._o._home / f"bridge/grills/{v}.waived"
        waived = (self._o._store.read(wf).strip() or "levé par le Directeur") if wf.exists() else ""   # his waiver of the grill (his reason)
        gversion = str((gdoc or {}).get("version") or "")
        # when he first validated the scope (his later re-validations don't move it)
        agreed = [t for m in msgs if m.get("scope") == gversion and m["answer"] == "agree" and m["inbound"] and m["who"] == "director" and (t := _ts(m["at"]))]
        validated = min(agreed, default=None) if VERSION.fullmatch(gversion) else None
        gate = _grill_gate(gdoc, gans, waived, lambda: self._shape(gversion, validated, gdoc, gans))
        grill = {"doc": gdoc, "answers": gans, "follow": _follow(msgs, "grill", v), "gate": gate} | self._step_files("bridge/grills", v)
        straight = _straight_view(rel, stk, rv, lambda: self._final_ci_on(v, rel.get("head") or "")) | self._step_files("bridge/straighten", v)
        views = {"scope": _scope_view(rel, msgs, others), "grill": grill, "review": rv, "straight": straight}
        runs = self.ci_runs(rel["branch"])
        prio = (self._o._store.read("operating/release-priorities.json") or {}).get("releases") or {}
        return rel | {"priority": {"text": (prio.get(v) or {}).get("text", ""), "updated_at": (prio.get(v) or {}).get("updated_at")}, **views,
                      "ship": _ship_view(rel, views, running, self._notes_left(rel), self._o._settings.get("INKLYNE_DIR"), now),
                      "ci_runs": runs, "ci_requested": self._ci_requested(rel, runs), "facts": facts, "opened_at": self._opened_at(v, rel, msgs, rs)}

    @staticmethod
    def _opened_at(v: str, rel: dict, msgs: list[dict], rs: dict) -> str | None:
        """When a release opened: the first message of its cadrage (scope-<v>), else its first recorded session, else its milestone's creation."""
        return min((m["at"] for m in msgs if _subject(m["thread"]) == f"scope-{v}"), default=None) or rs["first"] or (rel.get("milestone") or {}).get("created")
