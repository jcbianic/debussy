"""_release_board: the board: what the console reads (messages, sessions, stacks, demos), the memoized computation of every open release's view, then the list itself: rows, order, plan, archives and the gates."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Callable

from guildery.domain.release_model import parse_name, pr_facts, pr_stage
from guildery.repository.state_store import StateStore
from guildery.service._release_common import _Board, _NoName, PARIS, SHIP_BASE, _subject, _ts

if TYPE_CHECKING:
    from guildery.service.release_flow import ReleaseFlow


LATER = "later"
BOARD_TTL_S = 20.0     # a computed board is kept this long (until the cache or the plan changes)
DEMO_EXT = {".png": "image", ".jpg": "image", ".jpeg": "image", ".gif": "image", ".webp": "image", ".webm": "video", ".mp4": "video", ".md": "md"}
IDEA_TAIL = "\n\n— Idée déposée sur le tableau Auto-amélioration"


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).astimezone(PARIS).isoformat(timespec="seconds")


class Board:
    """The board and what it is computed from; `o` is the ReleaseFlow that owns the state (memo, store, home, clock...)."""

    def __init__(self, o: "ReleaseFlow"):
        self._o = o

    def one(self, ident: str) -> dict | None:
        """One release: its row and its sections (scope, grill, build, review, straighten, ci, notes, ship, facts);
        a shipped or planned one has no live view (post-mortem and cost from its archive). None: unknown."""
        board = self._o._open()
        listing, plan = self.board(board)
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
                                     "written": (self._o._home / SHIP_BASE / f"{ident}.json").is_file()}
                out["facts"] = {"costUsd": round(float(sessions.get("cost_usd") or 0), 2), "sessions": int(sessions.get("count") or 0)}
            return out
        return {"row": row, **self._o._pulls.sections(ident, view, board)}

    def _stamp_of(self, rel: str) -> float:
        try:
            return (self._o._home / rel).stat().st_mtime
        except OSError:
            return 0.0

    def remember(self, key: tuple, ttl: float, make: Callable[[], Any]) -> Any:
        """`make()`, kept `ttl` seconds under `key`; a None result (a failed read) is not kept."""
        now = self._o._clock().timestamp()
        hit = self._o._memo.get(key)
        if hit and now - hit[0] < ttl:
            return hit[1]
        val = make()
        if val is not None:
            self._o._memo[key] = (now, val)
        return val

    def open(self) -> _Board:
        key = ("board", self._stamp_of("runtime/console-gh.json"), self._stamp_of("operating/release-plan.json"))
        for k in [k for k in self._o._memo if k[0] == "board" and k != key]:
            del self._o._memo[k]
        return self.remember(key, BOARD_TTL_S, self._compute)

    def _compute(self) -> _Board:
        d = self._o._store.read("runtime/console-gh.json")
        raw = d["gh"] if isinstance(d, dict) and isinstance(d.get("gh"), list) else []
        msgs, sess, stks = self.messages(), self.sessions(), self.stacks()
        running = {s["role"] for s in sess if s["status"] == "running"}
        views: dict[str, dict] = {}
        for rel in raw:
            try:
                view = self._o._view(rel, msgs, stks, running, sess, raw)
            except Exception:   # a release whose view fails does not remove the others: it is absent, the v1 shows it in error
                continue
            views[view["version"]] = view
        live = [s for s in sess if s["status"] == "running"]
        verdicts, demos = self._pr_verdicts(msgs), self._demos()
        return _Board(views=views, proposals=((d.get("newrel") if isinstance(d, dict) else None) or {}).get("proposals") or None,
                      talk=self.talk(msgs, set(views)), stage=lambda p: pr_stage(p, live, verdicts, demos)[0],
                      pull_facts=lambda p: pr_facts(p, live, verdicts, demos))

    def messages(self) -> list[dict]:
        """Every conversation message, the Director's (inbox) and the Guildery's (outbox), oldest first. An inbox message `from:` a
        department (one asking another in a thread) is the Guildery's; `inbound` marks what waits for a turn until handled."""
        inbox, outbox = self._o._home / "bridge/inbox", self._o._home / "bridge/outbox"
        boxes = [(inbox, "director", False), (inbox / "processed", "director", True), (outbox, "guildery", False), (outbox / "sent", "guildery", True)]
        boxes += [(d, "director", False) for d in sorted(inbox.glob("to-*"))]   # waiting for a head
        out = []
        for d, who, handled in boxes:
            for p in d.glob("*.md") if d.is_dir() else ():
                try:
                    mtime = p.stat().st_mtime
                except OSError:
                    continue
                meta, body = StateStore.frontmatter(self._o._store.read(p))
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

    def sessions(self) -> list[dict]:
        """The sessions' records, newest first, as the page reads them: a record that declared no scope has one guessed from its
        thread or its role."""
        out = []
        for s in self._o._sess.list(settle=False):
            sc = dict(s.scope)
            dept, item = self._o._policy.role_scope(s.role)
            if not sc.get("items"):
                subj = s.thread and _subject(s.thread)
                sc["items"] = [subj] if subj and not subj.startswith("dept-") else [item] if item else []
            if not sc.get("dept"):
                sc["dept"] = dept
            out.append({"id": s.id, "role": s.role, "status": s.status, "started_at": s.started_at or None, "ended_at": s.ended_at, "cwd": s.cwd,
                        "release": s.release or None, "cost_usd": s.cost_usd, "worker": s.worker, "scope": sc})
        return out

    def stacks(self) -> list[dict]:
        out = []
        for env in sorted((self._o._runtime / "stacks").glob("*/env")):
            d = env.parent
            vals = dict(l.partition("=")[::2] for l in self._o._store.read(env).splitlines() if "=" in l)
            st = self._o._store.read(d / "status.json")
            out.append({"slug": d.name, "release": vals.get("RELEASE"), "branch": vals.get("BRANCH"), "fe_port": vals.get("FE_PORT"),
                        **(st if isinstance(st, dict) else {"status": "new"}),
                        "deployed": self._o._store.read(d / "deployed").strip()[:8], "want": self._o._store.read(d / "want").strip() or None})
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
        root, out = self._o._home / "bridge/review", []
        for p in root.rglob("*") if root.is_dir() else ():
            rel = p.relative_to(root)
            kind = DEMO_EXT.get(p.suffix.lower())
            if not p.is_file() or not kind or p.name == "README.md" or any(d.startswith(("src-", "__")) for d in rel.parts[:-1]):
                continue
            num = re.search(r"(?:^|[-_])(?:pr|issue)-?(\d{3,5})(?=\D|$)", p.stem, re.I)
            out.append({"path": str(p.relative_to(self._o._home)), "kind": kind, "num": int(num.group(1)) if num else None})
        return out

    @staticmethod
    def talk(msgs: list[dict], versions: set) -> dict[str, list[dict]]:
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

    def board(self, board: _Board) -> tuple[dict, dict]:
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
        d = self._o._store.read("operating/release-plan.json")
        return d if isinstance(d, dict) else {}

    def _archives(self) -> list[dict]:
        rows = []
        for p in sorted((self._o._home / SHIP_BASE).glob("*.release.json")):
            rec = self._o._store.read(p)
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

    @staticmethod
    def _gate(id_: str, status: str, done: int = 0, total: int = 0, waiting: int | None = None, reason: str | None = None) -> dict:
        progress = 1.0 if status == "done" else (done / total if total else 0.0)
        return {"id": id_, "status": status, "progress": round(min(1.0, progress), 3), "done": done, "total": total,
                "waiting": waiting or None, "reason": (reason or None) and reason[:300]}

    @staticmethod
    def settled(answer: Any) -> bool:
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
        open_high = [q for q in high if not self.settled(ans.get(q["id"]))]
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
