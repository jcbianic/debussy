"""Les contextes de production d'une instance : `$INSTANCE_DIR/contexts/<id>.json` et ce que la passerelle en tire (MAPPING.md § 25).
gh est le double du PATH (conftest.FakeGh) : jamais de réseau, et toute commande d'écriture ferait échouer le test."""
import json
import shutil
from datetime import datetime, timedelta, timezone

import pytest
from conftest import HOME, stamp

from guildery_gateway import production
from guildery_gateway.models import FUTURE_FEATURES

SELF_STEPS = ["framing", "awaiting-verdict", "go-sent", "building", "validation", "landing", "delivered", "closed"]
# Ce que la passerelle disait avant les contextes : tout FUTURE_FEATURES sauf ce qu'elle produit.
UNAVAILABLE_NO_CONTEXT = ["conversations", "contexts", "agents-switch", "production-board", "instance-version", "card-runs",
                          "card-pistes", "settings-levers", "settings-write", "settings-assistant", "roles-models",
                          "secrets", "extensions-registry"]
CTX = {"id": "tempo", "label": "Tempo", "repo": {"github": "acme/shop"}, "branches": {"from": "staging", "pr_target": "staging"},
       "workflow": {"steps": [{"id": "framing", "label": "Cadrage"}, {"id": "awaiting-verdict", "label": "Attente du verdict", "waitCause": "verdict"},
                              {"id": "building", "label": "Construction"}, {"id": "review", "label": "Review"}, {"id": "landing", "label": "PR vers staging"},
                              {"id": "delivered", "label": "Livré sur staging"}, {"id": "rejected", "label": "Rejeté"}],
                    "board": [["framing"], ["review"]]}}
DIR = HOME / "contexts"


def iso(days_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture(autouse=True)
def clean():
    shutil.rmtree(DIR, ignore_errors=True)
    production.forget()
    yield
    shutil.rmtree(DIR, ignore_errors=True)
    production.forget()


@pytest.fixture()
def gh(monkeypatch, fake_gh):
    monkeypatch.setattr(production, "SYNC", True)
    monkeypatch.setattr(production, "RETRY_S", 0)   # la nouvelle tentative sans attendre
    return fake_gh


def declare(doc=CTX, name="tempo.json", raw: str | None = None):
    DIR.mkdir(exist_ok=True)
    (DIR / name).write_text(raw if raw is not None else json.dumps(doc))


def state(client):
    return client.get("/api/state").json()


def test_without_contexts_folder_the_snapshot_is_what_it_was(client, gh):
    s = state(client)
    assert s["contexts"] == [{"id": "self", "label": "Self", "where": {"mode": "local", "default": "local"}, "cards": "classic", "focus": False}]
    assert [x["id"] for x in s["steps"]] == SELF_STEPS
    assert [x["label"] for x in s["steps"]] == ["Cadrage", "Attente du verdict", "Go transmis", "Construction", "À valider", "En atterrissage", "Livrée", "Fermée"]
    assert sorted(s["unavailable"]) == sorted(UNAVAILABLE_NO_CONTEXT)
    assert [f for f in s["features"] if f not in ("voice", "extensions-registry", "roles-models")] in (["settings-read"], ["releases", "settings-read"])   # voice : l'extension Voix, test_voice.py ; roles-models : test_roles.py
    assert {c["context"] for c in s["cards"]} == {"self"}
    assert gh.calls == []


def test_an_empty_contexts_folder_changes_nothing(client, gh):
    DIR.mkdir()
    s = state(client)
    assert s["contexts"] == [{"id": "self", "label": "Self", "where": {"mode": "local", "default": "local"}, "cards": "classic", "focus": False}] and sorted(s["unavailable"]) == sorted(UNAVAILABLE_NO_CONTEXT)


def test_a_wired_context_carries_its_card_mode_and_an_unwired_one_none(client, gh):
    declare({**CTX, "status": "wired"})
    declare({**CTX, "id": "dormant", "label": "Dormant"}, name="dormant.json")
    ctxs = {c["id"]: c for c in state(client)["contexts"]}
    assert ctxs["tempo"]["cards"] == "classic"      # câblé, rien dans workers.json : classique
    assert "cards" not in ctxs["dormant"]           # déclaré seulement : pas de mode des cartes
    workers = HOME / "operating/workers.json"
    workers.parent.mkdir(parents=True, exist_ok=True)
    workers.write_text(json.dumps({"context_card_mode": {"tempo": "orchestrated", "dormant": "orchestrated"}}))
    try:
        production.forget()
        ctxs = {c["id"]: c for c in state(client)["contexts"]}
        assert ctxs["tempo"]["cards"] == "orchestrated" and "cards" not in ctxs["dormant"]
    finally:
        workers.unlink()


def test_a_context_is_produced_with_its_steps_cards_and_capabilities(client, gh):
    gh.rows.update(issue=[{"number": 7, "title": "Idée", "createdAt": iso(1), "url": "https://github.com/acme/shop/issues/7"}],
                   open=[{"number": 8, "title": "Ajoute X", "createdAt": iso(2), "url": "https://github.com/acme/shop/pull/8"}],
                   merged=[{"number": 5, "title": "Corrige Y", "mergedAt": iso(3), "url": "https://github.com/acme/shop/pull/5"}],
                   closed=[{"number": 4, "title": "Essai Z", "closedAt": iso(4), "url": "https://github.com/acme/shop/pull/4"}])
    declare()
    s = state(client)
    assert [{"id": c["id"], "label": c["label"]} for c in s["contexts"]] == [{"id": "self", "label": "Self"}, {"id": "tempo", "label": "Tempo"}]
    assert s["contexts"][0] == {"id": "self", "label": "Self", "where": {"mode": "local", "default": "local"}, "cards": "classic", "focus": False}   # self : ni étapes propres ni lecture, son mode d'exécution (2026-11-04-d16)
    tempo = s["contexts"][1]
    # les étapes du workflow du contexte, avec ses libellés : les colonnes de son board
    assert [(x["id"], x["label"]) for x in tempo["steps"]] == [(x["id"], x["label"]) for x in CTX["workflow"]["steps"]]
    assert tempo["read"]["state"] == "ok" and tempo["read"]["at"] and "reason" not in tempo["read"]
    assert [x["id"] for x in s["steps"]] == ["framing", "awaiting-verdict", "go-sent", "building", "review", "validation", "landing", "delivered", "rejected", "closed"]
    assert {x["id"]: x["label"] for x in s["steps"]}["delivered"] == "Livrée"   # une étape connue garde son libellé
    # self a son `landing` (2026-11-03-d13) : « PR vers staging » de Tempo garde l'id, le libellé est celui de self
    assert {x["id"]: x["label"] for x in s["steps"]}["landing"] == "En atterrissage"
    assert "contexts" not in s["unavailable"] and "production-board" not in s["unavailable"]
    assert sorted(s["unavailable"] + ["contexts", "production-board"]) == sorted(UNAVAILABLE_NO_CONTEXT)
    cards = {c["task"]: c for c in s["cards"] if c["context"] == "tempo"}
    assert {k: v["step"] for k, v in cards.items()} == {"gh-7": "framing", "gh-8": "landing", "gh-5": "delivered", "gh-4": "rejected"}
    assert cards["gh-8"]["title"] == "Ajoute X" and cards["gh-8"]["publishPr"] == {"url": "https://github.com/acme/shop/pull/8"}
    assert "issues/7" in cards["gh-7"]["description"]
    assert any(c["context"] == "self" for c in s["cards"])
    # l'instance de contextes ne touche pas aux cartes de self
    assert [c["task"] for c in s["cards"] if c["context"] == "self"] == [c["task"] for c in client.get("/api/state").json()["cards"] if c["context"] == "self"]


def test_gh_is_read_only_and_bounded(client, gh):
    declare()
    state(client)
    assert gh.calls and all(a[0] in ("api", "pr") for a in gh.calls)
    # les issues : un GET REST borné du dépôt ; les PR : une liste bornée (--limit) du dépôt
    assert [a for a in gh.calls if a[0] == "api"] == [("api", "repos/acme/shop/issues?state=open&per_page=60")]
    assert all(a[1] == "list" and a[a.index("-R") + 1] == "acme/shop" and "--limit" in a for a in gh.calls if a[0] == "pr")
    forbidden = {"create", "edit", "merge", "close", "comment", "delete", "reopen", "review", "ready", "lock", "transfer", "-X", "--method"}
    assert not [a for a in gh.calls if forbidden & set(a)]
    # les PR sont bornées à la base déclarée
    assert all(a[a.index("--base") + 1] == "staging" for a in gh.calls if a[0] == "pr")


def test_the_read_is_cached(client, gh):
    declare()
    state(client)
    n = len(gh.calls)
    state(client)
    state(client)
    assert len(gh.calls) == n


def test_invalid_context_files_are_ignored_not_fatal(client, gh, capfd):
    declare(raw="{pas du json", name="a.json")
    declare(raw="[]", name="b.json")
    declare({**CTX, "id": "Bad Id"}, name="c.json")
    declare({**CTX, "id": "self"}, name="d.json")
    declare({**CTX, "workflow": {"steps": []}}, name="e.json")
    declare({**CTX, "workflow": {"steps": [{"id": "x"}]}}, name="f.json")
    declare({**CTX, "id": "ok", "label": "Bon"}, name="g.json")
    r = client.get("/api/state")
    assert r.status_code == 200
    assert [c["id"] for c in r.json()["contexts"]] == ["self", "ok"]
    err = capfd.readouterr().err
    assert err.count("context-ignored") == 6


def test_a_context_without_repo_has_no_cards_and_calls_nothing(client, gh):
    declare({k: v for k, v in CTX.items() if k != "repo"})
    s = state(client)
    assert [c["id"] for c in s["contexts"]] == ["self", "tempo"] and gh.calls == []
    assert {c["context"] for c in s["cards"]} == {"self"}


@pytest.mark.parametrize("fail,calls,reason", [("gh: not logged in (gh auth login)", 1, "gh n'est pas authentifié"),
                                               ("gh: HTTP 502", 2, "GitHub répond 502"), ("garbage", 1, "lecture de GitHub en erreur")])
def test_gh_failing_gives_no_card_and_one_log_line(client, gh, capfd, fail, calls, reason):
    gh.fail = fail
    declare()
    r = client.get("/api/state")
    assert r.status_code == 200
    s = r.json()
    assert "tempo" in [c["id"] for c in s["contexts"]] and {c["context"] for c in s["cards"]} == {"self"}
    assert capfd.readouterr().err.count("gh-failed") == 1
    # la première commande échoue : un échec passager (5xx, délai, réseau) est retenté une fois, les autres non
    assert len(gh.calls) == calls
    # échec à froid : pas de carte, et le contexte dit pourquoi (le bandeau du board)
    (read,) = [c["read"] for c in s["contexts"] if c["id"] == "tempo"]
    assert read["state"] == "failed" and read["reason"] == reason and read["failedAt"] and "at" not in read


ROWS = dict(issue=[{"number": 7, "title": "Idée", "createdAt": iso(1), "url": "https://github.com/acme/shop/issues/7"}],
            open=[{"number": 8, "title": "Ajoute X", "createdAt": iso(2), "url": "https://github.com/acme/shop/pull/8"}])


def test_a_failure_after_a_success_keeps_the_last_cards_marked_stale(client, gh, capfd, monkeypatch):
    gh.rows.update(**ROWS)
    declare()
    s = state(client)
    ok_at = next(c["read"]["at"] for c in s["contexts"] if c["id"] == "tempo")
    assert sorted(c["task"] for c in s["cards"] if c["context"] == "tempo") == ["gh-7", "gh-8"]
    monkeypatch.setattr(production, "TTL_S", 0)   # la lecture suivante est due tout de suite
    gh.fail = "gh api repos/acme/shop/issues?state=open&per_page=60: timed out after 30s"
    s = state(client)
    # les cartes de la dernière lecture réussie restent, le contexte dit qu'elles sont périmées, depuis quand et pourquoi
    assert sorted(c["task"] for c in s["cards"] if c["context"] == "tempo") == ["gh-7", "gh-8"]
    read = next(c["read"] for c in s["contexts"] if c["id"] == "tempo")
    assert read["state"] == "stale" and read["at"] == ok_at and read["reason"] == "GitHub n'a pas répondu en 30 s" and read["failedAt"]
    assert capfd.readouterr().err.count("gh-failed") == 1
    # GitHub répond de nouveau : les cartes sont relues, la lecture est ok
    gh.fail = ""
    gh.rows["open"] = []
    s = state(client)
    assert [c["task"] for c in s["cards"] if c["context"] == "tempo"] == ["gh-7"]
    assert next(c["read"] for c in s["contexts"] if c["id"] == "tempo")["state"] == "ok"


def test_a_passing_failure_is_retried_once_before_concluding(client, gh, capfd, monkeypatch):
    real, n = production._fetch, []

    def flaky(ctx):
        n.append(1)
        if len(n) == 1:
            raise RuntimeError("GithubError: gh api graphql: HTTP 504: Gateway Timeout")
        return real(ctx)
    monkeypatch.setattr(production, "_fetch", flaky)
    gh.rows.update(**ROWS)
    declare()
    s = state(client)
    assert len(n) == 2 and sorted(c["task"] for c in s["cards"] if c["context"] == "tempo") == ["gh-7", "gh-8"]
    assert next(c["read"] for c in s["contexts"] if c["id"] == "tempo")["state"] == "ok"
    assert capfd.readouterr().err.count("gh-failed") == 0   # rattrapé : pas d'échec à dire


@pytest.mark.parametrize("text,reason,again", [
    ("gh api repos/x/issues: timed out after 30s", "GitHub n'a pas répondu en 30 s", True),
    ("gh: HTTP 504: Gateway Timeout (https://api.github.com/graphql)", "GitHub répond 504", True),
    ("gh: HTTP 404: Not Found", "GitHub répond 404", False),
    ("error connecting to api.github.com check your internet connection", "GitHub injoignable (réseau)", True),
    ("gh: not logged in (gh auth login)", "gh n'est pas authentifié", False),
])
def test_the_reason_is_said_plainly_and_only_passing_failures_are_retried(text, reason, again):
    e = RuntimeError(text)
    assert production.reason_of(e) == reason and production.transient(e) is again


def test_a_context_without_repo_has_no_read_state(client, gh):
    declare({k: v for k, v in CTX.items() if k != "repo"})
    (tempo,) = [c for c in state(client)["contexts"] if c["id"] == "tempo"]
    assert "read" not in tempo and [x["id"] for x in tempo["steps"]][0] == "framing"


def test_a_missing_gh_gives_no_card_and_one_log_line(client, gh, capfd, monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))   # ni le faux ni le vrai gh : FileNotFoundError
    declare()
    r = client.get("/api/state")
    assert r.status_code == 200 and {c["context"] for c in r.json()["cards"]} == {"self"}
    assert capfd.readouterr().err.count("gh-failed") == 1


def test_the_cap_is_60_cards_per_context(client, gh):
    gh.rows["issue"] = [{"number": i, "title": f"Idée {i}", "createdAt": iso(1 + i / 1000), "url": f"https://github.com/acme/shop/issues/{i}"} for i in range(1, 61)]
    gh.rows["open"] = [{"number": 100 + i, "title": f"PR {i}", "createdAt": iso(2), "url": f"https://github.com/acme/shop/pull/{100 + i}"} for i in range(30)]
    declare()
    mine = [c for c in state(client)["cards"] if c["context"] == "tempo"]
    assert len(mine) == 60
    assert len({c["task"] for c in mine}) == 60


def test_a_step_missing_from_the_workflow_gets_no_card(client, gh):
    gh.rows["merged"] = [{"number": 5, "title": "Livrée", "mergedAt": iso(1), "url": "https://github.com/acme/shop/pull/5"}]
    gh.rows["issue"] = [{"number": 1, "title": "Idée", "createdAt": iso(1), "url": "https://github.com/acme/shop/issues/1"}]
    declare({**CTX, "workflow": {"steps": [{"id": "framing", "label": "Cadrage"}]}})
    assert [c["task"] for c in state(client)["cards"] if c["context"] == "tempo"] == ["gh-1"]


# ── la page Releases : une ligne par contexte, avec les étapes de son train ──
from conftest import put   # noqa: E402

from guildery_gateway import releases as rel   # noqa: E402

TRAIN = [{"id": "work", "label": "Branche de travail", "kind": "work"}, {"id": "pr", "label": "PR vers la base", "kind": "pr", "manual": True},
         {"id": "base", "label": "Base déployée", "kind": "base"}, {"id": "promotion", "label": "Promotion", "kind": "promotion", "manual": True,
                                                                     "reason": "promotion manuelle par le Director (staging → main)"}]


@pytest.fixture()
def v1cache():
    yield
    (HOME / "runtime/console-gh.json").unlink(missing_ok=True)
    rel.forget()


def test_releases_page_without_context_is_what_it_was(client, gh, v1cache):
    import hashlib
    from guildery_gateway.release_models import ReleasesView
    (HOME / "runtime/console-gh.json").unlink(missing_ok=True)
    rel.forget()
    assert not rel.available() and client.get("/api/releases").status_code == 404
    assert "releases" not in (client.get("/api/state").json().get("features") or [])
    put("runtime/console-gh.json", json.dumps({"gh": [], "newrel": None, "roadmap": None, "deps": [], "gh_at": 1}))
    rel.forget()
    body = client.get("/api/releases").json()
    assert "production" not in body and body["releases"] == []
    old = hashlib.sha1(json.dumps(ReleasesView.model_validate(body).model_dump(mode="json", exclude={"rev", "at", "production"}), sort_keys=True, default=str).encode()).hexdigest()[:12]
    assert body["rev"] == old   # le rev d'avant : le champ `production` n'y entre pas
    assert gh.calls == []


def test_a_context_gives_one_row_with_its_train_even_without_any_release(client, gh, v1cache):
    (HOME / "runtime/console-gh.json").unlink(missing_ok=True)
    rel.forget()
    gh.rows.update(issue=[{"number": 7, "title": "Idée", "createdAt": iso(1), "url": "https://github.com/acme/shop/issues/7"}],
                   open=[{"number": 8, "title": "PR", "createdAt": iso(2), "url": "https://github.com/acme/shop/pull/8"}],
                   merged=[{"number": 5, "title": "Livrée", "mergedAt": iso(3), "url": "https://github.com/acme/shop/pull/5"},
                           {"number": 6, "title": "Livrée 2", "mergedAt": iso(1), "url": "https://github.com/acme/shop/pull/6"}])
    declare({**CTX, "train": TRAIN})
    assert "releases" in state(client)["features"]
    body = client.get("/api/releases").json()
    assert body["releases"] == [] and len(body["production"]) == 1
    (line,) = body["production"]
    assert line["id"] == "ctx-tempo" and line["context"] == "tempo" and line["label"] == "Tempo" and line["base"] == "staging" and line["repo"] == "acme/shop"
    assert [s["id"] for s in line["steps"]] == ["work", "pr", "base", "promotion"]
    work, pr, base, promo = line["steps"]
    assert (work["status"], work["total"]) == ("active", 1)
    assert (pr["status"], pr["total"], pr["waiting"]) == ("you", 1, 1) and line["waiting"] == 1
    assert (base["status"], base["total"], base["at"][:10]) == ("done", 2, iso(1)[:10]) and "gh-6" in base["reason"]
    assert promo["status"] == "locked" and promo["reason"] == "promotion manuelle par le Director (staging → main)" and promo["done"] == 0
    assert client.get("/api/release/ctx-tempo").status_code == 404   # pas de détail de release pour une ligne de contexte
    assert not [a for a in gh.calls if "-X" in a]


def test_the_train_is_locked_with_a_reason_when_gh_fails_and_defaults_when_absent(client, gh, v1cache):
    gh.fail = "offline"
    declare(CTX)   # sans `train` : le train par défaut, sans promotion
    (line,) = client.get("/api/releases").json()["production"]
    assert [s["id"] for s in line["steps"]] == ["work", "pr", "base"] and line["steps"][1]["label"] == "PR vers staging"
    assert all(s["status"] == "locked" and s["reason"] == "lecture GitHub indisponible" for s in line["steps"])


def test_an_invalid_train_falls_back_to_the_default(client, gh, v1cache):
    declare({**CTX, "train": [{"id": "x", "label": "X", "kind": "magic"}]})
    (line,) = client.get("/api/releases").json()["production"]
    assert [s["id"] for s in line["steps"]] == ["work", "pr", "base"]


DATA = {"id": "data", "label": "Data", "repo": {"github": ["acme/flows", "acme/analysis"]}, "branches": {"pr_target": "master"},
        "board": {"issues": False, "prs_of": "me"},
        "intake": {"project": "acme/48", "assignee": "me", "groups": [
            {"id": "frame", "label": "À cadrer", "go": "Partir au cadrage", "statuses": ["Planned", "Selected"]},
            {"id": "resume", "label": "À reprendre", "go": "Récupérer", "statuses": ["In Progress", "In Review"], "resume": True}]},
        "workflow": CTX["workflow"]}


def test_a_context_on_two_repositories_shows_no_issue_only_my_prs_and_ids_carry_the_repository(client, gh):
    gh.rows.update(issue=[{"number": 7, "title": "Une issue", "createdAt": iso(1)}],
                   open=[{"number": 8, "title": "La mienne", "createdAt": iso(2), "author": {"login": "me"}, "assignees": []},
                         {"number": 9, "title": "Assignée", "createdAt": iso(2), "author": {"login": "x"}, "assignees": [{"login": "me"}]},
                         {"number": 10, "title": "D'un autre", "createdAt": iso(2), "author": {"login": "x"}, "assignees": []}])
    declare(DATA, "data.json")
    s = state(client)
    assert sorted(c["task"] for c in s["cards"] if c["context"] == "data") == ["gh-analysis-8", "gh-analysis-9", "gh-flows-8", "gh-flows-9"]
    assert {c["step"] for c in s["cards"] if c["context"] == "data"} == {"landing"}
    assert not [c for c in gh.calls if c[0] == "api"]   # aucune issue lue : elles entrent par les entrées
    assert {c[c.index("-R") + 1] for c in gh.calls} == {"acme/flows", "acme/analysis"}
    d = next(c for c in s["cards"] if c["task"] == "gh-analysis-8")
    assert d["description"].startswith("PR acme/analysis#8")


def test_board_prs_false_shows_no_pr_card_and_the_workflow_keeps_go_sent_and_validation_columns(client, gh):
    gh.rows.update(open=[{"number": 8, "title": "La mienne", "createdAt": iso(2), "author": {"login": "me"}, "assignees": []}])
    declare({**DATA, "board": {**DATA["board"], "prs": False}}, "data.json")
    s = state(client)
    assert [c for c in s["cards"] if c["context"] == "data"] == []   # une PR n'entre que par une carte native
    assert {x["id"] for x in s["steps"]} >= {"go-sent", "validation"}


def test_the_intake_is_served_by_group_with_its_count_and_404_without_one(client, gh, monkeypatch):
    from guildery.service.proposal_flow import ContextIntakes, IntakeItem
    declare(DATA, "data.json")
    declare(name="tempo.json")
    items = (IntakeItem("acme/flows#1", "acme/flows", 1, "Un", "https://github.com/acme/flows/issues/1", "Selected", "frame", iso(1), None),
             IntakeItem("acme/analysis#1", "acme/analysis", 1, "Deux", None, "In Review", "resume", iso(2), "2026-11-04-d9"),
             IntakeItem("acme/flows#2", "acme/flows", 2, "Trois", None, "Planned", "frame", iso(3), None))
    reads = []
    monkeypatch.setattr(ContextIntakes, "items", lambda self, ctx: reads.append(ctx) or items)
    r = client.get("/api/context/data/intake")
    assert r.status_code == 200
    v = r.json()
    assert (v["context"], v["label"], v["project"], v["pending"], v["read"]["state"]) == ("data", "Data", "acme/48", 2, "ok")
    assert [(g["id"], g["label"], g["go"], [i["ref"] for i in g["items"]]) for g in v["groups"]] == [
        ("frame", "À cadrer", "Partir au cadrage", ["acme/flows#1", "acme/flows#2"]), ("resume", "À reprendre", "Récupérer", ["acme/analysis#1"])]
    assert v["groups"][1]["items"][0]["card"] == "2026-11-04-d9"
    client.get("/api/context/data/intake")
    assert reads == ["data"]                              # gardées TTL_S
    client.get("/api/context/data/intake?fresh=1")
    assert reads == ["data", "data"]
    for path in ("/api/context/tempo/intake", "/api/context/nope/intake", "/api/context/Bad..id/intake"):
        assert client.get(path).status_code == 404


def test_an_intake_without_project_is_one_group_without_status_and_the_board_has_no_issue(client, gh, monkeypatch):
    from guildery.service.proposal_flow import ContextIntakes, IntakeItem
    gh.rows.update(issue=[{"number": 7, "title": "Une issue", "createdAt": iso(1)}],
                   open=[{"number": 8, "title": "Une PR", "createdAt": iso(2), "headRefName": "b8"}])
    declare({**CTX, "board": {"issues": False}, "intake": {"groups": [{"id": "frame", "label": "À cadrer", "go": "Partir au cadrage"}]}})
    s = state(client)
    assert [(c["task"], c["step"]) for c in s["cards"] if c["context"] == "tempo"] == [("gh-8", "landing")]
    items = (IntakeItem("acme/shop#3", "acme/shop", 3, "Exporter", None, "", "frame", iso(1)),)
    monkeypatch.setattr(ContextIntakes, "items", lambda self, ctx: items)
    r = client.get("/api/context/tempo/intake")
    assert r.status_code == 200   # sans projet ni assigné, le contexte a ses entrées
    v = r.json()
    assert (v["project"], v["pending"]) == ("", 1)
    assert [(g["label"], g["go"], g["statuses"], [(i["ref"], i["status"]) for i in g["items"]]) for g in v["groups"]] == [
        ("À cadrer", "Partir au cadrage", [], [("acme/shop#3", "")])]


def test_an_intake_github_cannot_read_says_why_and_keeps_the_last_items(client, gh, monkeypatch, capfd):
    from guildery.service.proposal_flow import ContextIntakes, FlowRefused, IntakeItem
    declare(DATA, "data.json")
    answer = {"fail": "GithubError: gh api graphql: Your token has not been granted the required scopes to execute this query. The 'id' field requires one of the following scopes: ['read:project']"}

    def read(ctx):
        if answer["fail"]:
            raise FlowRefused("unavailable", answer["fail"])
        return (IntakeItem("acme/flows#1", "acme/flows", 1, "Un", None, "Selected", "frame", iso(1)),)
    monkeypatch.setattr(ContextIntakes, "items", lambda self, ctx: read(ctx))
    v = client.get("/api/context/data/intake").json()
    assert (v["read"]["state"], v["read"]["reason"], v["pending"]) == ("failed", "gh n'a pas le scope read:project (gh auth refresh -s read:project)", 0)
    assert "intake-failed" in capfd.readouterr().err
    answer["fail"] = ""
    assert client.get("/api/context/data/intake?fresh=1").json()["pending"] == 1
    answer["fail"] = "GithubError: gh api graphql: HTTP 502"
    v = client.get("/api/context/data/intake?fresh=1").json()
    assert (v["read"]["state"], v["pending"], v["read"]["reason"]) == ("stale", 1, "GitHub répond 502")


def test_a_context_card_whose_go_no_session_took_is_blocked_so_that_relancer_is_offered(client, gh):
    import os
    import time
    from conftest import message, proposal, stamp
    declare()
    proposal("2026-11-04-z1", "Un chantier Tempo", context="tempo", issue=379)
    message("z1-go", {"proposal": "2026-11-04-z1", "answer": "go", "at": stamp(180), "thread": "proposal-2026-11-04-z1"}, "Go.")
    old = time.time() - 3 * 3600   # la quiétude se lit à la date du fichier
    os.utime(HOME / "bridge/inbox/processed/z1-go.md", (old, old))
    try:
        c = next(c for c in state(client)["cards"] if c["task"] == "2026-11-04-z1")
        assert c["step"] == "go-sent" and c["blocked"]["kind"] == "delivery" and "aucune session" in c["blocked"]["reason"]
    finally:   # le dossier d'état est partagé par les tests du module : la carte ne reste pas
        for f in (HOME / "memory/log/proposals/2026-11-04-z1.json", HOME / "bridge/inbox/processed/z1-go.md"):
            f.unlink(missing_ok=True)


def test_a_context_card_whose_builder_awaits_a_scope_verdict_is_to_validate_with_its_scope_and_takes_the_verdict(client, gh):
    import os
    import time
    from conftest import message, proposal, put, session, stamp
    declare()
    proposal("2026-11-04-z2", "Un chantier Tempo", context="tempo", issue=380)
    message("z2-go", {"proposal": "2026-11-04-z2", "answer": "go", "at": stamp(180), "thread": "proposal-2026-11-04-z2"}, "Go.")
    session("s-z2", "build-380", "done", 20, 10)
    rec = HOME / "runtime/sessions/s-z2.json"
    doc = json.loads(rec.read_text())
    rec.write_text(json.dumps(doc | {"result": "AWAITING-VERDICT: .scopes/scope-z2.md\n\n**Intent**: un petit changement."}))
    old = time.time() - 3 * 3600
    os.utime(HOME / "bridge/inbox/processed/z2-go.md", (old, old))
    try:
        c = next(c for c in state(client)["cards"] if c["task"] == "2026-11-04-z2")
        assert c["step"] == "validation" and "blocked" not in c or not c.get("blocked")
        assert c["scopeWait"]["session"] == "s-z2" and "Intent" in c["scopeWait"]["text"]
        assert client.get("/api/card/2026-11-04-z2").status_code == 200
    finally:   # le dossier d'état est partagé par les tests du module : la carte ne reste pas
        for f in (HOME / "memory/log/proposals/2026-11-04-z2.json", HOME / "bridge/inbox/processed/z2-go.md", HOME / "runtime/sessions/s-z2.json"):
            f.unlink(missing_ok=True)


# ── l'adoption d'une PR par une carte native : la branche porte le tag de l'instance (`<carte>-<tag>-…`) quand le contexte en a un ──
def _adoption(client, fake_gh, tag: str, *suffixes: str):
    """Une carte native du contexte `tempo` (tag `tag` ou aucun) et une PR ouverte par suffixe, de branche `<carte>-<suffixe>` (numéro 50, 51…).
    Rend (la carte, les tâches `gh-<n>` affichées)."""
    from conftest import proposal
    pid = "2026-11-04-z9"
    declare(CTX | ({"branches": {"from": "staging", "pr_target": "staging", "tag": tag}} if tag else {}))
    proposal(pid, "Un chantier Tempo", context="tempo", issue=390)
    rows = [{"number": 50 + i, "title": s, "createdAt": f"{iso(1)[:10]}T10:00:00Z", "url": f"https://github.com/acme/shop/pull/{50 + i}", "headRefName": f"{pid}-{s}"}
            for i, s in enumerate(suffixes)]
    fake_gh.rows.update({"open": rows, "merged": [], "closed": []})
    production.forget()
    try:
        cards = state(client)["cards"]
        return next(c for c in cards if c["task"] == pid), sorted(c["task"] for c in cards if c["task"].startswith("gh-"))
    finally:
        (HOME / f"memory/log/proposals/{pid}.json").unlink(missing_ok=True)


def test_a_context_with_a_tag_adopts_only_the_pr_of_its_tagged_branch(client, gh):
    c, shown = _adoption(client, gh, "g2", "fix", "g2-fix")
    assert c["step"] == "landing" and c["publishPr"] == {"url": "https://github.com/acme/shop/pull/51"}
    assert shown == ["gh-50"]   # the untagged branch is not this card's: its PR stays a card of its own


def test_a_context_with_a_tag_does_not_adopt_an_untagged_branch(client, gh):
    c, shown = _adoption(client, gh, "g2", "fix")
    assert c["step"] != "landing" and "publishPr" not in c
    assert shown == ["gh-50"]


def test_a_context_without_a_tag_keeps_adopting_a_branch_named_after_the_card(client, gh):
    c, shown = _adoption(client, gh, "", "fix")
    assert c["step"] == "landing" and c["publishPr"] == {"url": "https://github.com/acme/shop/pull/50"}
    assert shown == []
