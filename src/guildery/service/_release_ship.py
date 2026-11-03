"""_release_ship: the ship section of a release, as pure functions: the checks of a straightened, auto or deps lot and the verdict "ready to ship". What a read of the step files and of GitHub gave is passed in: nothing here reads a file."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Callable

from guildery.service._release_common import _issue_labels, PARIS, _ts


STATE_LABELS = {"pr:in-progress", "pr:ready-for-review"}   # an open PR's state (builder.md), stale once merged
METRICS_LEDGER = "docs/architecture/metrics-history.md"
NOTES_DIR = "frontend/content/release-notes"


def _standing(doc: Any, ans: dict | None) -> list[str]:
    """The review's blockers not resolved by a later round nor accepted by him."""
    return [f["id"] for f in (doc or {}).get("findings") or []
            if isinstance(f, dict) and f.get("severity") == "blocker" and f.get("status") != "resolved"
            and ((ans or {}).get(f.get("id")) or {}).get("answer") != "accept"]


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
