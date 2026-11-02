"""Les releases du produit, lues dans la v1 (bin/console) : lecture seule, jamais simulé.

Sources (console2/MAPPING.md § 20) :
- la liste : le dernier cache GitHub de la v1, `runtime/console-gh.json` (écrit par la boucle de bin/console, rechargé ici par
  `gh_cache_load`) : AUCUN appel réseau de la passerelle ; sans ce fichier, `releases` n'est pas annoncé ;
- une release : `release_view` de la v1 (cadrage, grill, revue, mise au carré, Livraison), la même fonction sur le même état ;
- les fusionnées : les archives `bridge/archives/<v>.release.json` (et `<v>.json` pour le post-mortem) ;
- le plan (ordre, budget, releases planifiées) : `operating/release-plan.json`, que la v1 ne lit pas ; absent, la file suit la v1.
Les portes sont celles de console2/app (utils/releases.ts) ; une porte que la v1 ne peut pas dire est `locked`, avec sa raison.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from pathlib import Path

from . import pr_stage, production, v1
from .clock import now_iso
from .release_commands import HANDLERS
from .release_models import (
    WhyIssueView,
    BudgetView, BuildSection, CheckView, CiRunView, CiSection, Counts, Debt, Dimension, Facts, FindingAnswer, FindingView, GateView,
    GrillAnswer, GrillOption, GrillQuestionView, GrillSection, PostmortemSection, PullDemoView, PullReviewView, PullSessionView, PullVerdictView, PullView, Recommendation, ReleaseDetailView,
    ReleasePullDetailView, ReleaseRowView, ReleasesView, ReviewSection, ScopeSection, ShipSection, StraightenSection, TicketView,
)

# Ce que l'extension ne sait pas dire, nommé comme `unavailable` du snapshot. `budget` et `commands` : voir le contrat.
UNAVAILABLE = ["scope-priorities", "scope-estimates", "budget", "publish", "incidents", "commands"]
TTL_S = 20.0            # une liste calcule release_view de chaque release (le grill de 1.6.0 pèse 58 questions) : pas à chaque requête
LATER = "later"
FINDING_ANSWERS = ("fix", "issue", "follow-up", "accept", "dig")   # les choix de la v1 (/api/review/answer)
FINDING_ALIAS = {"follow-up": "issue"}                              # un seul bouton pour les deux : la lecture rend « issue »
_lock = threading.Lock()
_memo: dict = {"at": 0.0, "key": None, "list": None, "views": {}, "ctx": None}
_diff_lock = threading.Lock()   # un diff à la fois : git sur le checkout du produit
DIFF_CTX = ("3", "fn", "all")  # = DIFF_CTX de bin/console
DIFF_CAP = 2_000_000            # octets de JSON au plus par réponse de diff


def gh_file() -> Path:
    return v1.state_home() / "runtime/console-gh.json"


def plan_file() -> Path:
    return v1.state_home() / "operating/release-plan.json"


def available() -> bool:
    """`releases` est annoncé quand le cache GitHub de la v1 est lisible et porte sa liste, ou dès qu'un contexte de production est déclaré."""
    if production.declared():
        return True
    try:
        d = json.loads(gh_file().read_text())
    except (OSError, ValueError):
        return False
    return isinstance(d, dict) and isinstance(d.get("gh"), list)


def _read_plan() -> dict:
    try:
        d = json.loads(plan_file().read_text())
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _mtime(p: Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def _names(labels) -> list[str]:
    return [x["name"] if isinstance(x, dict) else str(x) for x in labels or []]


def _gate(id_, status, done=0, total=0, waiting=None, reason=None) -> GateView:
    progress = 1.0 if status == "done" else (done / total if total else 0.0)
    return GateView(id=id_, status=status, progress=round(min(1.0, progress), 3), done=done, total=total,
                    waiting=waiting or None, reason=(reason or None) and reason[:300])


def _settled(answer) -> bool:
    return bool(answer) and (answer.get("answer") or "") not in ("", LATER)


def gates_of(view: dict) -> list[GateView]:
    """Les huit portes d'une release depuis la vue de la v1. Les contrôles de `ship.checks` disent le niveau (ok/warn/bad), la v1
    dit ce qui reste à faire ; aucune porte n'est inventée : publication et incidents n'ont pas de source (`unavailable`)."""
    checks = {c["id"]: c for c in (view.get("ship") or {}).get("checks", [])}
    lvl = lambda cid: (checks.get(cid) or {}).get("level")   # noqa: E731
    reason = lambda cid: (checks.get(cid) or {}).get("label") or ""   # noqa: E731
    scope, grill, rev, straight = view.get("scope") or {}, view.get("grill") or {}, view.get("review") or {}, view.get("straight") or {}
    agreed = scope.get("agreed")
    out: list[GateView] = []
    issues = scope.get("issues") or []
    out.append(_gate("scope", "done" if lvl("scope") == "ok" else "you", len((agreed or {}).get("covers") or []), len(issues), reason=reason("scope")))
    gate = grill.get("gate") or {}
    qs = (grill.get("doc") or {}).get("questions") or []
    high = [q for q in qs if q.get("stakes") == "high"]
    ans = grill.get("answers") or {}
    open_high = [q for q in high if not _settled(ans.get(q["id"]))]
    if not agreed:
        out.append(_gate("grill", "locked", reason="le cadrage n'est pas validé"))
    else:
        out.append(_gate("grill", "done" if gate.get("open") else "you", len(high) - len(open_high), len(high),
                         waiting=0 if gate.get("open") else len(open_high), reason=gate.get("reason")))
    prs = view.get("prs") or []
    merged = sum(1 for p in prs if p.get("state") == "MERGED")
    integrated = bool(rev.get("integrated"))
    out.append(_gate("build", "done" if integrated else "active", merged, len(prs), reason=reason("build")))
    doc = rev.get("doc") or {}
    findings = doc.get("findings") or []
    ra = rev.get("answers") or {}
    unanswered = [f for f in findings if not ra.get(f["id"], {}).get("answer")]
    if not doc and not integrated:
        out.append(_gate("review", "locked", reason="les PR ne sont pas toutes intégrées"))
    elif lvl("review") == "ok":
        out.append(_gate("review", "done", len(findings), len(findings), reason=reason("review")))
    else:
        out.append(_gate("review", "you", len(findings) - len(unanswered), len(findings), waiting=len(unanswered), reason=reason("review")))
    schecks = straight.get("checks") or []
    sopen = straight.get("open") or 0
    out.append(_gate("straighten", "done" if schecks and not sopen and not straight.get("requested") else "active", len(schecks) - sopen, len(schecks), reason=reason("straight")))
    runs = view.get("ci_runs") or []
    last = next((r for r in runs if r.get("status") in ("green", "red")), None)
    if last and last["status"] == "green":
        out.append(_gate("ci", "done", 1, 1, reason="make ci vert"))
    elif last:
        out.append(_gate("ci", "active", 0, 1, reason="make ci rouge : " + ", ".join(last.get("failed") or [])[:200]))
    else:
        out.append(_gate("ci", "active" if lvl("review") == "ok" and not sopen else "locked", 0, 0, reason="aucun make ci de release"))
    out.append(_gate("notes", "done" if lvl("notes") == "ok" else ("active" if integrated else "locked"), 1 if lvl("notes") == "ok" else 0, 1, reason=reason("notes")))
    shipped = bool(view.get("merged_main"))
    out.append(_gate("ship", "done" if shipped else "you" if (view.get("ship") or {}).get("ready") else "locked", reason=None if shipped else "pas tout vert"))
    out.append(_gate("publish", "done" if shipped else "locked", reason="non modélisé par la v1 : l'archive suppose le déploiement"))
    out.append(_gate("postmortem", "active", reason="journal d'incidents sans source"))
    return out


def _row(view: dict, order: int, plan: dict, base: str | None, nat) -> ReleaseRowView:
    kind = view.get("kind") or "release"
    ver = view["version"]
    prs, issues = view.get("prs") or [], view.get("issues") or []
    direction = ((view.get("priority") or {}).get("text") or "").strip()
    budget = (plan.get("budgets") or {}).get(ver)
    shipped = bool(view.get("merged_main"))
    gates = gates_of(view) if kind == "release" else []
    t = nat(ver) if kind == "release" else ""
    return ReleaseRowView(
        id=ver, kind=kind, status="shipped" if shipped else "running", version=ver, branch=view.get("branch"),
        type=t if t in ("patch", "minor", "major") else None,
        title=direction or ((view.get("milestone") or {}).get("title")) or ver, direction=direction or None,
        openedAt=view.get("opened_at"), head=view.get("head") or None,
        budget=BudgetView(usd=float(budget["usd"]), days=int(budget["days"])) if isinstance(budget, dict) and {"usd", "days"} <= budget.keys() else None,
        spentUsd=round(float((view.get("facts") or {}).get("cost_usd") or 0), 2) or None,
        order=order, pinned=True,
        counts=Counts(issues=len(issues), issuesClosed=sum(1 for i in issues if i.get("state") == "CLOSED"), prs=len(prs),
                      prsMerged=sum(1 for p in prs if p.get("state") == "MERGED")),
        gates=gates, waiting=sum(g.waiting or 0 for g in gates if g.status == "you") or sum(1 for g in gates if g.status == "you"),
    )


def _archives() -> list[dict]:
    d = v1.state_home() / "bridge/archives"
    rows = []
    for p in sorted(d.glob("*.release.json")):
        try:
            rec = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(rec, dict) and rec.get("kind") in (None, "release") and rec.get("version"):
            rows.append(rec)
    rows.sort(key=lambda r: (r.get("merged_main") or {}).get("mergedAt") or r.get("archived_at") or "")
    return rows


def _shipped_row(rec: dict, order: int, nat) -> ReleaseRowView:
    ver = rec["version"]
    prs, issues = rec.get("prs") or [], rec.get("issues") or []
    t = nat(ver)
    return ReleaseRowView(
        id=ver, kind="release", status="shipped", version=ver, branch=rec.get("branch"), type=t if t in ("patch", "minor", "major") else None,
        title=(rec.get("priority") or "").strip() or ((rec.get("milestone") or {}).get("title")) or ver, direction=(rec.get("priority") or "").strip() or None,
        shippedAt=(rec.get("merged_main") or {}).get("mergedAt") or rec.get("archived_at"),
        spentUsd=round(float((rec.get("sessions") or {}).get("cost_usd") or 0), 2) or None, order=order, pinned=True,
        counts=Counts(issues=len(issues), issuesClosed=sum(1 for i in issues if i.get("state") == "CLOSED"), prs=len(prs),
                      prsMerged=sum(1 for p in prs if p.get("state") == "MERGED" or p.get("merged"))),
        gates=[], waiting=0)


def _planned_rows(plan: dict, start: int, v1m) -> list[ReleaseRowView]:
    rows = []
    budgets = plan.get("budgets") or {}
    nxt = ((v1m.CACHE.get("newrel") or {}).get("proposals")) or {}
    for i, p in enumerate(plan.get("planned") or []):
        if not isinstance(p, dict) or not p.get("id") or p.get("type") not in ("patch", "minor", "major"):
            continue
        b = budgets.get(p["id"])
        rows.append(ReleaseRowView(
            id=p["id"], kind="release", status="planned", version=nxt.get(p["type"]) or "?", provisional=True, type=p["type"],
            title=p.get("title") or p["id"], direction=p.get("direction") or None,
            budget=BudgetView(usd=float(b["usd"]), days=int(b["days"])) if isinstance(b, dict) and {"usd", "days"} <= b.keys() else None,
            order=start + i, pinned=False, counts=Counts(issues=0, issuesClosed=0, prs=0, prsMerged=0), gates=[], waiting=0))
    return rows


def _ordered(rows: list[ReleaseRowView], plan: dict) -> list[ReleaseRowView]:
    """Les fusionnées d'abord (les plus anciennes en tête), puis les releases en route dans l'ordre de la v1 (épinglées), puis les
    planifiées dans l'ordre du plan (`order`), à défaut celui de leur création."""
    shipped = [r for r in rows if r.status == "shipped"]
    running = [r for r in rows if r.status == "running"]
    planned = [r for r in rows if r.status == "planned"]
    want = [x for x in (plan.get("order") or []) if isinstance(x, str)]
    planned.sort(key=lambda r: (want.index(r.id) if r.id in want else len(want), r.order))
    out = [*shipped, *running, *planned]
    for i, r in enumerate(out):
        r.order = i
        r.pinned = r.status != "planned"
    return out


def _compute() -> tuple[ReleasesView, dict[str, dict], dict]:
    m = v1.load()
    m.gh_cache_load()
    raw = m.CACHE.get("gh") or []
    msgs, sess, stks = m.messages(), m.sessions(), m.stacks()
    running = {s["role"] for s in sess if s["status"] == "running"}
    nat = m.RS.nature_of
    plan = _read_plan()
    views, rows = {}, []
    for rel in raw:
        try:
            view = m.release_view(rel, msgs, stks, running, sess)
        except Exception:   # une release dont la vue échoue ne retire pas les autres : elle est absente, la v1 la montre en erreur
            continue
        views[view["version"]] = view
        rows.append(_row(view, len(rows), plan, None, nat))
    archived = _archives()
    keep = {r.id for r in rows}
    rows += [_shipped_row(a, len(rows) + i, nat) for i, a in enumerate(archived[-5:]) if a["version"] not in keep]
    rows += _planned_rows(plan, len(rows), m)
    rows = _ordered(rows, plan)
    base = next((r.version for r in reversed(rows) if r.status == "shipped" and r.kind == "release"), None)
    props = (m.CACHE.get("newrel") or {}).get("proposals")
    prod = [production.line_of(c) for c in production.declared()]
    body = ReleasesView(rev="", at=now_iso(), base=base, next=props or None, releases=rows, unavailable=unavailable(), commands=list(HANDLERS) or None,
                        production=prod or None)
    body.rev = hashlib.sha1(json.dumps(body.model_dump(mode="json", exclude={"rev", "at"} | ({"production"} if not prod else set())), sort_keys=True, default=str).encode()).hexdigest()[:12]
    # Les sources de pr_stage, celles de S.running, S.verdicts et des démos de la v1, appelées et non copiées.
    ctx = {"running": [s for s in sess if s["status"] == "running"], "verdicts": m.pr_verdicts(msgs)[0], "demos": m.demos()}
    ctx["talk"] = _talk(msgs, set(views), m)
    return body, views, ctx


def _talk(msgs: list[dict], versions: set, m) -> dict[str, list[dict]]:
    """La conversation libre du grill de chaque release (threads `grill-<version>[-YYYYmmdd-HHMMSS]`, ceux de la v1), du plus ancien au plus récent."""
    out: dict[str, list[dict]] = {}
    tail = m.IDEA_TAIL
    for x in msgs:
        subj = m.subject(x.get("thread") or "")
        if not subj.startswith("grill-") or subj[6:] not in versions:
            continue
        body = (x.get("body") or "").split(tail)[0].strip()
        if body:
            me = x.get("who") == "director"
            out.setdefault(subj[6:], []).append({"from": "director" if me else x.get("from") or x.get("to") or "", "at": x.get("at") or "",
                                                 "text": body if len(body) <= 2000 else body[:2000].rstrip() + "…", "me": me})
    return out


def _ctx_stamp() -> tuple:
    """Les contextes déclarés (les fichiers), pour que la liste soit recalculée quand l'un change."""
    try:
        return tuple(sorted((p.name, p.stat().st_mtime_ns) for p in (v1.load().INSTANCE_DIR / "contexts").glob("*.json")))
    except OSError:
        return ()


def _fresh() -> tuple[ReleasesView, dict[str, dict], dict]:
    key = (_mtime(gh_file()), _mtime(plan_file()), production.version(), _ctx_stamp())
    with _lock:
        if _memo["list"] is not None and _memo["key"] == key and time.time() - _memo["at"] < TTL_S:
            return _memo["list"], _memo["views"], _memo["ctx"]
    body, views, ctx = _compute()
    with _lock:
        _memo.update(at=time.time(), key=key, list=body, views=views, ctx=ctx)
    return body, views, ctx


def unavailable() -> list[str]:
    """UNAVAILABLE, moins « commands » dès que la passerelle sert au moins une commande de release."""
    return [f for f in UNAVAILABLE if f != "commands" or not HANDLERS]


def listing() -> ReleasesView:
    return _fresh()[0]


def forget() -> None:
    """Oublie le calcul (tests, et une commande d'écriture quand il y en aura)."""
    with _lock:
        _memo.update(at=0.0, key=None, list=None, views={}, ctx=None)


# ── détail ──

def _level(c: dict) -> CheckView:
    return CheckView(id=c["id"], level=c["level"], label=c["label"], detail=c.get("detail") or None, nums=c.get("nums") or None)


def _question(q: dict, ans: dict, follow: dict, high_only=False) -> GrillQuestionView:
    a = ans.get(q["id"]) or {}
    rec = q.get("recommendation") or {}
    note = (a.get("note") or "").strip() or None
    thread = [follow[q["id"]]] if isinstance(follow.get(q["id"]), dict) else [x for x in follow.get(q["id"]) or [] if isinstance(x, dict)]
    return GrillQuestionView(
        id=q["id"], round=q.get("round") or 1, theme=q.get("theme"), owner=q.get("owner"), high=q.get("stakes") == "high",
        question=q.get("question") or "", context=q.get("context") or None, approach=q.get("approach") or None,
        options=[GrillOption(key=o["key"], label=o.get("label") or "", effect=o.get("effect") or "") for o in q.get("options") or [] if isinstance(o, dict) and o.get("key")],
        recommendation=Recommendation(key=rec["key"], text=rec.get("text") or "") if rec.get("key") else None,
        refs=[n for n in q.get("refs") or [] if isinstance(n, int)] or None,
        answer=GrillAnswer(key=a["answer"], at=a.get("at") or "", note=note) if a.get("answer") else None,
        thread=[{"from": t.get("from") or "", "at": t.get("at") or "", "text": t.get("text") or ""} for t in thread],
        settled=_settled(a))


def _pull(p: dict, ctx: dict | None = None) -> PullView:
    st = p.get("state")
    state = "merged" if st == "MERGED" or p.get("merged") else "closed" if st == "CLOSED" else "draft" if p.get("draft") else "open"
    return PullView(n=p["number"], title=p.get("title") or "", url=p.get("url"), state=state, additions=p.get("additions"),
                    deletions=p.get("deletions"), labels=_names(p.get("labels")) or None,
                    issues=[n for n in p.get("issues") or [] if isinstance(n, int)] or None, draft=True if p.get("draft") else None,
                    stage=pr_stage.pr_stage(p, ctx["running"], ctx["verdicts"], ctx["demos"])[0] if ctx else None)


def _finding_answer(a: dict | None) -> FindingAnswer | None:
    """La réponse de la v1 à un constat ; `follow-up` est rendu `issue` (un seul bouton pour les deux), `dig` est gardé."""
    v = (a or {}).get("answer")
    if v not in FINDING_ANSWERS:
        return None
    return FindingAnswer(verdict=FINDING_ALIAS.get(v, v), at=a.get("at") or "", note=a.get("note") or None)


def _ticket(i: dict, prs: dict[int, str]) -> TicketView:
    labels = _names(i.get("labels"))
    pick = lambda pre: next((x[len(pre):] for x in labels if x.startswith(pre)), None)   # noqa: E731
    return TicketView(n=i["number"], title=i.get("title") or "", url=i.get("url"), state="closed" if i.get("state") == "CLOSED" else "open",
                      dept=i.get("depts", [None])[0] if i.get("depts") else pick("dept:"), type=i.get("type") or pick("type:"),
                      priority=i.get("priority"), pr=i.get("pr") if i.get("pr") in ("merged", "open", "none") else prs.get(i["number"]), labels=labels or None)


def detail(ident: str) -> ReleaseDetailView | None:
    listing_, views, ctx = _fresh()
    row = next((r for r in listing_.releases if r.id == ident), None)
    if not row:
        return None
    view = views.get(ident)
    if view is None:   # fusionnée (archive) ou planifiée : pas de vue vivante
        arch = next((a for a in _archives() if a["version"] == ident), None)
        pm = (v1.state_home() / f"bridge/archives/{ident}.json").is_file()
        return ReleaseDetailView(rev=listing_.rev, at=now_iso(), row=row, unavailable=unavailable(),
                                 postmortem=PostmortemSection(archivedAt=(arch or {}).get("archived_at"), written=pm) if arch else None,
                                 facts=Facts(costUsd=round(float(((arch or {}).get("sessions") or {}).get("cost_usd") or 0), 2), sessions=int(((arch or {}).get("sessions") or {}).get("count") or 0)) if arch else None)
    scope, grill, rev, straight, ship = (view.get(k) or {} for k in ("scope", "grill", "review", "straight", "ship"))
    pr_of = {n: ("merged" if p.get("state") == "MERGED" else "open") for p in view.get("prs") or [] for n in p.get("issues") or []}
    agreed = scope.get("agreed") or {}
    sections: dict = {}
    sections["scope"] = ScopeSection(
        direction=((view.get("priority") or {}).get("text") or "").strip(), agreedAt=agreed.get("at"), agreed=agreed.get("covers"),
        added=[i["number"] if isinstance(i, dict) else i for i in scope.get("added") or []] or None, recheck=scope.get("recheck") or None,
        tickets=[_ticket(i, pr_of) for i in view.get("issues") or []])
    qs = (grill.get("doc") or {}).get("questions") or []
    if qs or grill.get("gate"):
        gate = grill.get("gate") or {}
        sections["grill"] = GrillSection(open=bool(gate.get("open")), waived=True if gate.get("waived") else None, reason=gate.get("reason") or None,
                                         unanswered=gate.get("unanswered") or [], questions=[_question(q, grill.get("answers") or {}, grill.get("follow") or {}) for q in qs],
                                         discussion=ctx["talk"].get(ident) or None)
    sections["build"] = BuildSection(pulls=[_pull(p, ctx) for p in view.get("prs") or []], integrated=bool(rev.get("integrated")), todo=rev.get("todo") or [])
    doc = rev.get("doc") or {}
    if doc:
        ra = rev.get("answers") or {}
        sections["review"] = ReviewSection(
            verdict=doc.get("verdict"), summary=doc.get("summary"), stale=bool(rev.get("stale")), preview=bool(rev.get("preview")),
            dimensions=[Dimension(id=d["id"], verdict=d.get("verdict") or "", summary=d.get("summary") or "") for d in doc.get("dimensions") or [] if isinstance(d, dict) and d.get("id")],
            findings=[FindingView(id=f["id"], round=f.get("round") or 1, dimension=f.get("dimension") or "", severity=f.get("severity") if f.get("severity") in ("blocker", "major", "minor") else "minor",
                                  title=f.get("title") or "", detail=f.get("detail") or "", evidence=[str(x) for x in f.get("evidence") or []],
                                  refs=[n for n in f.get("refs") or [] if isinstance(n, int)], proposal=f.get("proposal") or None, effort=f.get("effort") or None,
                                  recommendation=(f.get("recommendation") if isinstance(f.get("recommendation"), str) else (f.get("recommendation") or {}).get("text")) or None,
                                  answer=_finding_answer(ra.get(f["id"])))
                      for f in doc.get("findings") or [] if isinstance(f, dict) and f.get("id")],
            debt=Debt(added=[str(x) for x in (doc.get("debt") or {}).get("added") or []], removed=[str(x) for x in (doc.get("debt") or {}).get("removed") or []]) if doc.get("debt") else None,
            metrics=[str(x) for x in doc.get("metrics") or []] or None)
    if straight:
        sections["straighten"] = StraightenSection(level=straight.get("level") or "ok", checks=[_level(c) for c in straight.get("checks") or []])
    runs = view.get("ci_runs") or []
    sections["ci"] = CiSection(runs=[CiRunView(sha=r.get("sha"), state="pass" if r.get("status") == "green" else "fail" if r.get("status") == "red" else "pending",
                                               at=r.get("finished_at"), label=r.get("reason") or None) for r in runs], requested=bool(view.get("ci_requested")))
    sc = {c["id"]: c for c in ship.get("checks") or []}
    sections["notes"] = [_level(sc[k]) for k in ("notes", "ledger", "copy") if k in sc] or None
    sections["ship"] = ShipSection(ready=bool(ship.get("ready")), head=ship.get("head") or view.get("head") or None, pr=(view.get("to_main") or {}).get("number"), checks=[_level(c) for c in ship.get("checks") or []])
    facts = view.get("facts") or {}
    sections["facts"] = Facts(costUsd=round(float(facts.get("cost_usd") or 0), 2), sessions=int(facts.get("count") or 0))
    return ReleaseDetailView(rev=listing_.rev, at=now_iso(), row=row, unavailable=unavailable(), **{k: v for k, v in sections.items() if v is not None})


# ── la fiche d'une PR et son diff ──

def _pr_row(ident: str, n: int) -> tuple[ReleasesView, dict, dict, dict] | None:
    """(liste, vue de la release, contexte, PR) : la PR doit appartenir à la release vivante `ident`, sinon None."""
    listing_, views, ctx = _fresh()
    view = views.get(ident)
    pr = next((p for p in (view or {}).get("prs") or [] if p.get("number") == n), None)
    return (listing_, view, ctx, pr) if pr else None


def pull_detail(ident: str, n: int) -> ReleasePullDetailView | None:
    """Ce que la v1 montre d'une PR au clic : son étape et sa raison (pr_stage), CI, TL;DR, revue, verdict du Directeur, sessions,
    démos, empilement, « Pourquoi ? ». Lu dans la vue mémorisée : aucun appel réseau."""
    hit = _pr_row(ident, n)
    if not hit:
        return None
    listing_, view, ctx, p = hit
    stage, key, args = pr_stage.pr_stage(p, ctx["running"], ctx["verdicts"], ctx["demos"])
    rev = p.get("review") or {}
    v = pr_stage.live_verdict(p, ctx["verdicts"])
    sess = pr_stage.sessions_on(pr_stage.pr_keys(p), ctx["running"], p)
    wanted = set(p.get("issues") or [])
    why = [WhyIssueView(n=i["number"], title=i.get("title") or "", reason=[str(x) for x in i.get("reason") or []])
           for i in view.get("issues") or [] if isinstance(i, dict) and i.get("number") in wanted]
    media = [PullDemoView(path=d["path"], kind=d["kind"]) for d in ctx["demos"] if d.get("num") in pr_stage.pr_keys(p) and d.get("kind") != "md"]
    return ReleasePullDetailView(
        rev=listing_.rev, at=now_iso(), release=ident, pull=_pull(p, ctx), reasonKey=key, reasonArgs={k: v_ for k, v_ in args.items() if v_ is not None},
        ci=p.get("ci") if p.get("ci") in ("ok", "pending", "failing") else None, ciFailing=[str(x) for x in p.get("ci_failing") or [] if x] or None,
        tldr=p.get("tldr") or None, size=p.get("size") or None,
        review=PullReviewView(verdict=rev.get("verdict") or "", at=rev.get("at"), url=rev.get("url"), needsFixes=True if rev.get("needs_fixes") else None,
                              baseBlocked=True if rev.get("base_blocked") else None, baseWait=rev.get("base_wait") or None) if rev else None,
        verdict=PullVerdictView(kind=v["verdict"], at=v.get("at") or "", handled=bool(v.get("handled"))) if v else None,
        sessions=[PullSessionView(id=str(s.get("id") or ""), role=s.get("role") or "", status=s.get("status") or "", startedAt=s.get("started_at")) for s in sess],
        demos=media or None, stackedOn=p.get("stacked_on") if isinstance(p.get("stacked_on"), int) else None, whyIssues=why or None,
        unavailable=unavailable())


def pull_diff(ident: str, n: int, ctx: str) -> dict | None:
    """`pr_diff` de la v1 en processus (mêmes contextes `3|fn|all`, même cache par sha), un à la fois, plafonné à DIFF_CAP octets :
    les fichiers au-delà sont omis (`truncated`, `omitted`). None : PR hors de la release ; {"error"} : la v1 ne peut pas le lire."""
    if not _pr_row(ident, n):
        return None
    m = v1.load()
    with _diff_lock:
        d = m.pr_diff(n, ctx)
    if "error" in d:
        return d
    size, keep = 0, []
    for f in d["files"]:
        size += len(json.dumps(f, ensure_ascii=False))
        if size > DIFF_CAP and keep:
            break
        keep.append(f)
    return d if len(keep) == len(d["files"]) else {**d, "files": keep, "truncated": True, "omitted": len(d["files"]) - len(keep)}
