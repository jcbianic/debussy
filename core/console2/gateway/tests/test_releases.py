"""L'extension « releases » : /api/releases et /api/release/:id sur un état factice. La liste vient du cache GitHub de la v1
(runtime/console-gh.json), les fusionnées des archives, le plan de operating/release-plan.json. Aucun appel réseau."""
import json
import re
from pathlib import Path

import pytest

from conftest import HOME, put
from flow_helpers import finding_answer, gates_of, question_of  # noqa: F401
from guildery_gateway import releases as rel

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[3])


def gh_release(version: str, **extra) -> dict:
    """Une release comme fetch_releases (bin/console) la laisse dans le cache, réduite à ce que release_view lit."""
    prs = [{"number": 11, "title": "feat: a", "url": "u/11", "state": "MERGED", "draft": False, "additions": 10, "deletions": 2, "issues": [101], "labels": [], "milestone": version},
           {"number": 12, "title": "fix: b", "url": "u/12", "state": "OPEN", "draft": True, "additions": 3, "deletions": 1, "issues": [102], "labels": ["pr:in-progress"], "milestone": version}]
    issues = [{"number": 101, "title": "Une issue", "state": "CLOSED", "url": "u/i101", "labels": [{"name": "dept:tech"}, {"name": "type:feature"}]},
              {"number": 102, "title": "Une autre", "state": "OPEN", "url": "u/i102", "labels": [{"name": "dept:design"}]}]
    return {"branch": f"release/{version}", "version": version, "head": "a" * 40, "milestone": {"title": version, "url": "u/ms", "open": 1, "closed": 1, "due": None, "created": "2026-10-01T00:00:00Z"},
            "issues": issues, "prs": prs, "vs_main": {"ahead": 2, "behind": 0, "status": "ahead"}, "to_main": None, "merged_main": None,
            "ship_facts": {}, "foreign": {}, **extra}


@pytest.fixture()
def cache():
    """Le cache GitHub de la v1, écrit puis retiré ; le calcul de la passerelle est oublié avant et après."""
    def write(rels: list[dict], newrel: dict | None = None):
        put("runtime/console-gh.json", json.dumps({"gh": rels, "newrel": newrel, "roadmap": None, "deps": [], "gh_at": 1}))
        rel.forget()
    yield write
    for p in ("runtime/console-gh.json", "operating/release-plan.json"):
        (HOME / p).unlink(missing_ok=True)
    for p in (HOME / "bridge/archives").glob("*") if (HOME / "bridge/archives").exists() else []:
        p.unlink()
    rel.forget()


def test_releases_are_announced_only_when_the_v1_cache_is_readable(client, cache):
    (HOME / "runtime/console-gh.json").unlink(missing_ok=True)
    rel.forget()
    assert not rel.available()
    assert client.get("/api/releases").status_code == 404 and client.get("/api/release/1.4.0").status_code == 404
    assert "releases" not in (client.get("/api/state").json().get("features") or [])
    cache([gh_release("1.4.0")])
    assert "releases" in client.get("/api/state").json()["features"]


def test_the_list_maps_a_running_release(client, cache):
    cache([gh_release("1.4.0")], newrel={"proposals": {"patch": "1.4.1", "minor": "1.5.0", "major": "2.0.0"}})
    body = client.get("/api/releases").json()
    assert body["next"] == {"patch": "1.4.1", "minor": "1.5.0", "major": "2.0.0"}
    assert {"budget", "publish"} <= set(body["unavailable"])   # jamais simulé : nommé
    (r,) = body["releases"]
    assert r["id"] == "1.4.0" and r["kind"] == "release" and r["status"] == "running" and r["type"] == "minor" and r["pinned"] is True
    assert r["branch"] == "release/1.4.0" and r["head"] == "a" * 40 and r["order"] == 0
    assert r["counts"] == {"issues": 2, "issuesClosed": 1, "prs": 2, "prsMerged": 1}
    assert [g["id"] for g in r["gates"]] == ["scope", "grill", "build", "review", "straighten", "ci", "notes", "ship", "publish", "postmortem"]
    assert "budget" not in r and "provisional" not in r   # champs absents, pas des null
    assert json.dumps(body).count("null") == 0
    by = {g["id"]: g for g in r["gates"]}
    assert by["scope"]["status"] == "you"            # cadrage jamais validé
    assert by["grill"]["status"] == "locked"          # le grill suit le cadrage
    assert by["build"]["status"] == "active" and (by["build"]["done"], by["build"]["total"]) == (1, 2)
    assert by["publish"]["status"] == "locked" and by["publish"]["reason"]


def test_a_lot_has_no_gates_and_no_type(client, cache):
    lot = gh_release("auto-2026-10-26", kind="auto", date="2026-10-26", branch="auto/2026-10-26", runs=[], direction="", routines=[])
    cache([lot])
    (r,) = client.get("/api/releases").json()["releases"]
    assert r["kind"] == "auto" and r["gates"] == [] and "type" not in r and r["waiting"] == 0


def test_the_plan_orders_planned_releases_after_the_pinned_ones_with_budgets(client, cache):
    cache([gh_release("1.4.0")], newrel={"proposals": {"patch": "1.4.1", "minor": "1.5.0", "major": "2.0.0"}})
    put("operating/release-plan.json", json.dumps({
        "order": ["p-b", "p-a", "1.4.0"],
        "budgets": {"p-a": {"usd": 30, "days": 28}, "1.4.0": {"usd": 40, "days": 21}},
        "planned": [{"id": "p-a", "type": "minor", "title": "A", "createdAt": "2026-10-30"}, {"id": "p-b", "type": "patch", "title": "B", "direction": "dir B", "createdAt": "2026-10-30"},
                    {"id": "p-x", "type": "huge", "title": "refusé", "createdAt": "x"}]}))
    rel.forget()
    rows = client.get("/api/releases").json()["releases"]
    assert [r["id"] for r in rows] == ["1.4.0", "p-b", "p-a"]    # le plan ne déplace pas ce qui est en route ; le type inconnu est ignoré
    assert [r["pinned"] for r in rows] == [True, False, False] and [r["order"] for r in rows] == [0, 1, 2]
    running, b, a = rows
    assert running["budget"] == {"usd": 40.0, "days": 21}
    assert a["status"] == "planned" and a["provisional"] is True and a["version"] == "1.5.0" and a["type"] == "minor" and a["budget"] == {"usd": 30.0, "days": 28}
    assert b["version"] == "1.4.1" and b["direction"] == "dir B" and "budget" not in b and b["gates"] == []


def test_shipped_releases_come_from_the_archives_and_open_the_list(client, cache):
    cache([gh_release("1.4.0")])
    put("bridge/archives/1.3.9.release.json", json.dumps({"version": "1.3.9", "branch": "release/1.3.9", "archived_at": "2026-10-01T10:00:00+02:00", "priority": "Direction passée",
                                                           "merged_main": {"mergedAt": "2026-10-01T09:00:00Z"}, "issues": [{"number": 1, "state": "CLOSED"}], "prs": [{"number": 2, "state": "MERGED"}],
                                                           "sessions": {"cost_usd": 12.345, "count": 3}}))
    put("bridge/archives/1.3.9.json", "{}")
    body = client.get("/api/releases").json()
    assert [r["id"] for r in body["releases"]] == ["1.3.9", "1.4.0"] and body["base"] == "1.3.9"
    s = body["releases"][0]
    assert s["status"] == "shipped" and s["type"] == "patch" and s["title"] == "Direction passée" and s["spentUsd"] == 12.35 and s["shippedAt"] == "2026-10-01T09:00:00Z"
    d = client.get("/api/release/1.3.9").json()
    assert d["postmortem"] == {"archivedAt": "2026-10-01T10:00:00+02:00", "written": True} and d["facts"] == {"costUsd": 12.35, "sessions": 3}
    assert "grill" not in d and "review" not in d   # une fusionnée n'a pas de vue vivante


def test_the_detail_of_a_running_release(client, cache):
    cache([gh_release("1.4.0")])
    d = client.get("/api/release/1.4.0").json()
    assert d["row"]["id"] == "1.4.0" and d["rev"] == client.get("/api/releases").json()["rev"]
    assert [t["n"] for t in d["scope"]["tickets"]] == [101, 102]
    t = d["scope"]["tickets"][0]
    assert t["state"] == "closed" and t["pr"] == "merged" and t["dept"] == "tech" and t["type"] == "feature"
    assert [(p["n"], p["state"]) for p in d["build"]["pulls"]] == [(11, "merged"), (12, "draft")] and d["build"]["integrated"] is False
    pulls = {p["n"]: p for p in d["build"]["pulls"]}
    assert pulls[11]["issues"] == [101] and pulls[12]["issues"] == [102] and pulls[12]["draft"] is True and "draft" not in pulls[11]
    assert d["ship"]["ready"] is False and {c["id"] for c in d["ship"]["checks"]} >= {"scope", "grill", "build"}
    assert all(c["level"] in ("ok", "info", "warn", "bad") for c in d["ship"]["checks"])
    assert d["ci"] == {"runs": [], "requested": False} and d["facts"]["costUsd"] == 0
    assert client.get("/api/release/9.9.9").status_code == 404


def test_gates_from_a_v1_view_grill_and_review_progress():
    """gates_of est pure : les questions à enjeu fort comptent, « later » ne tranche pas, un cadrage validé ouvre le grill."""
    qs = [{"id": f"q{i}", "stakes": "high" if i < 3 else "low"} for i in range(4)]
    view = {"scope": {"agreed": {"at": "t", "covers": [1, 2]}, "issues": [{}, {}, {}]},
            "grill": {"doc": {"questions": qs}, "answers": {"q0": {"answer": "A"}, "q1": {"answer": "later"}}, "gate": {"open": False, "reason": "q1, q2", "unanswered": ["q1", "q2"]}},
            "review": {"doc": {"findings": [{"id": "f1"}, {"id": "f2"}]}, "answers": {"f1": {"answer": "fix"}}, "integrated": True},
            "straight": {"checks": [{}, {}, {}], "open": 1}, "ship": {"checks": [{"id": "scope", "level": "ok", "label": "ok"}, {"id": "review", "level": "bad", "label": "bloquant"}], "ready": False},
            "prs": [{"state": "MERGED"}, {"state": "OPEN"}], "ci_runs": [{"status": "red", "failed": ["lint"]}]}
    g = {x.id: x for x in gates_of(view)}
    assert (g["scope"].status, g["scope"].done, g["scope"].total) == ("done", 2, 3)
    assert (g["grill"].status, g["grill"].done, g["grill"].total, g["grill"].waiting) == ("you", 1, 3, 2)   # q1 « later » compte comme ouverte
    assert (g["build"].status, g["build"].done, g["build"].total) == ("done", 1, 2)
    assert (g["review"].status, g["review"].done, g["review"].total, g["review"].waiting) == ("you", 1, 2, 1) and g["review"].reason == "bloquant"
    assert (g["straighten"].status, g["straighten"].done) == ("active", 2)
    assert g["ci"].status == "active" and "lint" in g["ci"].reason
    assert g["ship"].status == "locked" and g["postmortem"].status == "active"
    view["grill"]["gate"] = {"open": True}
    view["grill"]["answers"]["q1"] = {"answer": "B"}; view["grill"]["answers"]["q2"] = {"answer": "A"}
    assert {x.id: x for x in gates_of(view)}["grill"].status == "done"
    view["scope"]["agreed"] = None
    assert {x.id: x for x in gates_of(view)}["grill"].status == "locked"


def test_a_question_is_mapped_with_its_answer_and_thread():
    q = {"id": "q1", "round": 2, "theme": "portee", "owner": "product", "stakes": "high", "question": "Q ?", "context": "ctx", "refs": [5, "x"],
         "options": [{"key": "A", "label": "Oui", "effect": "e1"}, {"key": "B", "label": "Non", "effect": "e2"}, {"label": "sans clé"}], "recommendation": {"key": "A", "text": "parce que"}}
    v = question_of(q, {"q1": {"answer": "A", "at": "2026-10-05T10:00:00+02:00", "note": " ok "}}, {"q1": {"from": "product", "at": "t", "text": "appliqué"}})
    assert v["high"] is True and v["settled"] is True and v["answer"] == {"key": "A", "at": "2026-10-05T10:00:00+02:00", "note": "ok"}
    assert [o["key"] for o in v["options"]] == ["A", "B"] and v["recommendation"] == {"key": "A", "text": "parce que"} and v["refs"] == [5]
    assert v["thread"] == [{"from": "product", "at": "t", "text": "appliqué"}] and "approach" not in v
    later = question_of(q, {"q1": {"answer": "later", "at": "t"}}, {})
    assert later["settled"] is False and later["answer"]["key"] == "later"


def test_the_python_gates_and_levels_match_the_typescript_contract():
    """Dérive : les portes et les niveaux du contrat TypeScript sont ceux des modèles."""
    ts = (ROOT / "core/console2/contract-guildery/releases.ts").read_text(encoding="utf-8")
    gates = re.search(r"RELEASE_GATES = \[(.*?)\] as const", ts, re.S)[1]
    assert tuple(re.findall(r'"(\w+)"', gates)) == rel_models().RELEASE_GATES
    level = re.search(r"export type CheckLevel = ([^;]*);", ts)[1]
    assert set(re.findall(r'"(\w+)"', level)) == {"ok", "info", "warn", "bad"}
    status = re.search(r"export type GateStatus = ([^;]*);", ts)[1]
    assert set(re.findall(r'"(\w+)"', status)) == {"done", "active", "you", "bad", "locked"}
    pull = re.search(r"export type PullView = \{(.*?)\};", ts, re.S)[1]
    assert set(re.findall(r"(\w+)\??:", pull)) == set(rel_models().PullView.model_fields)
    feats = re.search(r"export type ReleaseFeature =(.*?);", ts, re.S)[1]
    assert set(re.findall(r'^\s*\| "([\w-]+)"', feats, re.M)) == set(rel.UNAVAILABLE)


def rel_models():
    from guildery_gateway import release_models
    return release_models


# ── la fiche d'une PR et son diff (B2b) ──

def open_release(version="1.4.0", **pr_extra):
    r = gh_release(version)
    r["prs"][1] = {**r["prs"][1], "head": "b12", "sha": "c" * 40, "ci": "failing", "ci_failing": ["lint"], "tldr": "Le résumé", "size": "app code 3 lines",
                   "last_commit": "2026-10-22T10:00:00Z", "review": {"at": "2026-10-21T10:00:00Z", "needs_fixes": False, "base_blocked": False, "base_wait": "",
                                                                      "verdict": "verdict: ok", "url": "https://github.com/o/r/pull/12#c"}, **pr_extra}
    return r


def test_the_pr_sheet_carries_the_stage_and_what_the_v1_shows(client, cache):
    cache([open_release(draft=False)])
    body = client.get("/api/release/1.4.0/pr/12").json()
    assert body["release"] == "1.4.0" and body["pull"]["n"] == 12 and body["pull"]["issues"] == [102]
    assert (body["pull"]["stage"], body["reasonKey"]) == ("review", "commits_unreviewed")   # un commit après la revue
    assert body["ci"] == "failing" and body["ciFailing"] == ["lint"] and body["tldr"] == "Le résumé" and body["size"] == "app code 3 lines"
    assert body["review"]["verdict"] == "verdict: ok" and body["sessions"] == [] and "verdict" not in body
    assert body["whyIssues"] == [{"n": 102, "title": "Une autre", "reason": []}]
    assert json.dumps(body).count("null") == 0


def test_the_stage_follows_the_sessions_the_verdicts_and_the_demos(client, cache):
    from conftest import session
    cache([open_release(last_commit="2026-10-01T10:00:00Z", draft=False)])
    assert client.get("/api/release/1.4.0/pr/12").json()["pull"]["stage"] == "ready"
    put("runtime/sessions/demo.json", json.dumps({"id": "demo", "role": "demo-12", "status": "running", "started_at": "2026-10-21T11:00:00Z", "scope": {"items": ["pr-12"]}, "cwd": "/x"}))
    rel.forget()
    try:
        b = client.get("/api/release/1.4.0/pr/12").json()
        assert (b["pull"]["stage"], b["reasonKey"]) == ("proving", "demo_running")
        assert [(s["id"], s["role"], s["status"]) for s in b["sessions"]] == [("demo", "demo-12", "running")]
        assert client.get("/api/release/1.4.0").json()["build"]["pulls"][1]["stage"] == "proving"
    finally:
        (HOME / "runtime/sessions/demo.json").unlink()
        rel.forget()
    assert client.get("/api/release/1.4.0").json()["build"]["pulls"][0]["stage"] == "merged"


def test_the_pr_sheet_is_found_only_inside_its_release(client, cache):
    cache([open_release(), gh_release("1.5.0") | {"prs": [{"number": 99, "title": "x", "url": "u", "state": "OPEN", "draft": False, "issues": [], "labels": [], "milestone": "1.5.0"}]}])
    assert client.get("/api/release/1.4.0/pr/99").status_code == 404      # la PR d'une autre release
    assert client.get("/api/release/1.5.0/pr/99").status_code == 200
    for bad in ("abc", "-1", "1234567", "12.5"):
        assert client.get(f"/api/release/1.4.0/pr/{bad}").status_code == 404
        assert client.get(f"/api/release/1.4.0/pr/{bad}/diff").status_code == 404
    assert client.get("/api/release/9.9.9/pr/12").status_code == 404


def test_the_diff_validates_ctx_checks_the_release_and_reports_a_missing_diff(client, cache, monkeypatch):
    cache([open_release()])
    assert client.get("/api/release/1.4.0/pr/12/diff?ctx=zzz").status_code == 400
    assert client.get("/api/release/1.4.0/pr/99/diff").status_code == 404
    r = client.get("/api/release/1.4.0/pr/12/diff")   # pas de dépôt local dans l'état factice : le diff est absent
    assert r.status_code == 404 and "error" in r.json()
    calls = []
    from guildery.service._gh_sync import GhSync
    monkeypatch.setattr(GhSync, "diff", lambda self, n, ctx: calls.append((n, ctx)) or {"n": n, "ctx": ctx, "files": [{"path": "a", "hunks": []}]})
    ok = client.get("/api/release/1.4.0/pr/12/diff?ctx=fn")
    assert ok.status_code == 200 and ok.json()["files"][0]["path"] == "a" and calls == [(12, "fn")]


def test_a_huge_diff_is_capped(client, cache, monkeypatch):
    from guildery.service._gh_sync import GhSync
    cache([open_release()])
    monkeypatch.setattr(rel, "DIFF_CAP", 300)
    files = [{"path": f"f{i}", "hunks": [{"header": "@@", "lines": [{"t": "+", "text": "x" * 100}]}]} for i in range(5)]
    monkeypatch.setattr(GhSync, "diff", lambda self, n, ctx: {"n": n, "ctx": ctx, "files": files})
    d = client.get("/api/release/1.4.0/pr/12/diff").json()
    assert d["truncated"] is True and 1 <= len(d["files"]) < 5 and d["omitted"] == 5 - len(d["files"])


def test_the_pr_sheet_models_match_the_typescript_contract():
    ts = (ROOT / "core/console2/contract-guildery/releases.ts").read_text(encoding="utf-8")
    m = rel_models()
    for name in ("PullSessionView", "PullReviewView", "PullVerdictView", "PullDemoView", "WhyIssueView"):
        body = re.search(rf"export type {name} = \{{(.*?)\}};", ts, re.S)[1]
        assert set(re.findall(r"(\w+)\??:", body)) == set(getattr(m, name).model_fields), name
    sheet = re.search(r"export type ReleasePullDetailView = \{(.*?)\n\};", ts, re.S)[1].replace("PullView & { stage: PullStage }", "PullView")
    assert set(re.findall(r"(\w+)\??:", sheet)) - {"string", "unknown"} == set(m.ReleasePullDetailView.model_fields)
    stage = re.search(r'export type PullStage = ([^;]*);', ts)[1]
    assert tuple(re.findall(r'"(\w+)"', stage)) == pr_stage_stages()


def pr_stage_stages():
    from guildery_gateway.pr_stage import STAGES
    return STAGES
