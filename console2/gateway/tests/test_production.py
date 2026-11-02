"""Les contextes de production d'une instance : `$INSTANCE_DIR/contexts/<id>.json` et ce que la passerelle en tire (MAPPING.md § 25).
gh est un double : jamais de réseau, et toute commande d'écriture ferait échouer le test."""
import json
import shutil
from datetime import datetime, timedelta, timezone

import pytest
from conftest import HOME, stamp

from guildery_gateway import production, v1
from guildery_gateway.models import FUTURE_FEATURES

SELF_STEPS = ["framing", "awaiting-verdict", "go-sent", "building", "delivered", "closed"]
# Ce que la passerelle disait avant les contextes : tout FUTURE_FEATURES sauf ce qu'elle produit.
UNAVAILABLE_NO_CONTEXT = ["conversations", "contexts", "agents-switch", "production-board", "instance-version", "card-runs", "card-questions",
                          "card-comments", "card-pistes", "card-visual", "settings-levers", "settings-write", "settings-assistant", "roles-models",
                          "secrets", "extensions-registry"]
CTX = {"id": "tempo", "label": "Tempo", "repo": {"github": "acme/shop"}, "branches": {"from": "staging", "pr_target": "staging"},
       "workflow": {"steps": [{"id": "framing", "label": "Cadrage"}, {"id": "awaiting-verdict", "label": "Attente du verdict", "waitCause": "verdict"},
                              {"id": "building", "label": "Construction"}, {"id": "review", "label": "Review"}, {"id": "landing", "label": "PR vers staging"},
                              {"id": "delivered", "label": "Livré sur staging"}, {"id": "rejected", "label": "Rejeté"}],
                    "board": [["framing"], ["review"]]}}
DIR = HOME / "contexts"


def iso(days_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


class Gh:
    """Le double de gh : rend des lignes par type de requête, note chaque appel."""
    def __init__(self, issues=(), opened=(), merged=(), closed=(), fail: Exception | None = None):
        self.calls, self.fail = [], fail
        self.rows = {"issue": list(issues), "open": list(opened), "merged": list(merged), "closed": list(closed)}

    def __call__(self, *args, timeout=60):
        self.calls.append(args)
        if self.fail:
            raise self.fail
        if args[0] == "issue":
            return self.rows["issue"]
        return self.rows[args[args.index("--state") + 1] if args[args.index("--state") + 1] != "open" else "open"]


@pytest.fixture(autouse=True)
def clean():
    shutil.rmtree(DIR, ignore_errors=True)
    production.forget()
    yield
    shutil.rmtree(DIR, ignore_errors=True)
    production.forget()


@pytest.fixture()
def gh(monkeypatch):
    g = Gh()
    monkeypatch.setattr(v1.load(), "gh", g)
    return g


def declare(doc=CTX, name="tempo.json", raw: str | None = None):
    DIR.mkdir(exist_ok=True)
    (DIR / name).write_text(raw if raw is not None else json.dumps(doc))


def state(client):
    return client.get("/api/state").json()


def test_without_contexts_folder_the_snapshot_is_what_it_was(client, gh):
    s = state(client)
    assert s["contexts"] == [{"id": "self", "label": "Self"}]
    assert [x["id"] for x in s["steps"]] == SELF_STEPS
    assert [x["label"] for x in s["steps"]] == ["Cadrage", "Attente du verdict", "Go transmis", "Construction", "Livrée", "Fermée"]
    assert sorted(s["unavailable"]) == sorted(UNAVAILABLE_NO_CONTEXT)
    assert s["features"] == ["settings-read"] or s["features"] == ["releases", "settings-read"]
    assert {c["context"] for c in s["cards"]} == {"self"}
    assert gh.calls == []


def test_an_empty_contexts_folder_changes_nothing(client, gh):
    DIR.mkdir()
    s = state(client)
    assert s["contexts"] == [{"id": "self", "label": "Self"}] and sorted(s["unavailable"]) == sorted(UNAVAILABLE_NO_CONTEXT)


def test_a_context_is_produced_with_its_steps_cards_and_capabilities(client, gh):
    gh.rows.update(issue=[{"number": 7, "title": "Idée", "createdAt": iso(1), "url": "https://github.com/acme/shop/issues/7"}],
                   open=[{"number": 8, "title": "Ajoute X", "createdAt": iso(2), "url": "https://github.com/acme/shop/pull/8"}],
                   merged=[{"number": 5, "title": "Corrige Y", "mergedAt": iso(3), "url": "https://github.com/acme/shop/pull/5"}],
                   closed=[{"number": 4, "title": "Essai Z", "closedAt": iso(4), "url": "https://github.com/acme/shop/pull/4"}])
    declare()
    s = state(client)
    assert s["contexts"] == [{"id": "self", "label": "Self"}, {"id": "tempo", "label": "Tempo"}]
    assert [x["id"] for x in s["steps"]] == ["framing", "awaiting-verdict", "go-sent", "building", "review", "landing", "delivered", "rejected", "closed"]
    assert {x["id"]: x["label"] for x in s["steps"]}["delivered"] == "Livrée"   # une étape connue garde son libellé
    assert "contexts" not in s["unavailable"] and "production-board" not in s["unavailable"]
    assert sorted(s["unavailable"] + ["contexts", "production-board"]) == sorted(UNAVAILABLE_NO_CONTEXT)
    cards = {c["task"]: c for c in s["cards"] if c["context"] == "tempo"}
    assert {k: v["step"] for k, v in cards.items()} == {"gh-7": "framing", "gh-8": "review", "gh-5": "delivered", "gh-4": "rejected"}
    assert cards["gh-8"]["title"] == "Ajoute X" and cards["gh-8"]["publishPr"] == {"url": "https://github.com/acme/shop/pull/8"}
    assert "issues/7" in cards["gh-7"]["description"]
    assert any(c["context"] == "self" for c in s["cards"])
    # l'instance de contextes ne touche pas aux cartes de self
    assert [c["task"] for c in s["cards"] if c["context"] == "self"] == [c["task"] for c in client.get("/api/state").json()["cards"] if c["context"] == "self"]


def test_gh_is_read_only_and_bounded(client, gh):
    declare()
    state(client)
    assert gh.calls and all(a[0] in ("issue", "pr") and a[1] == "list" for a in gh.calls)
    assert all("-R" in a and a[a.index("-R") + 1] == "acme/shop" and "--limit" in a for a in gh.calls)
    forbidden = {"create", "edit", "merge", "close", "comment", "delete", "reopen", "review", "ready", "lock", "transfer", "-X", "--method", "api"}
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


@pytest.mark.parametrize("fail", [FileNotFoundError("gh"), RuntimeError("gh auth login"), ValueError("sortie illisible"), TimeoutError()])
def test_gh_failing_gives_no_card_and_one_log_line(client, gh, capfd, fail):
    gh.fail = fail
    declare()
    r = client.get("/api/state")
    assert r.status_code == 200
    s = r.json()
    assert "tempo" in [c["id"] for c in s["contexts"]] and {c["context"] for c in s["cards"]} == {"self"}
    assert capfd.readouterr().err.count("gh-failed") == 1
    assert len(gh.calls) == 1   # la première commande échoue : on n'insiste pas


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
