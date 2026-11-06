"""GET /api/roles (roles.py) : la page « Rôles et modèles » lit le cœur, en lecture seule. Le tableau est celui de
guildery.service.role_settings (testé seul dans tests/guildery/test_role_settings_service.py) ; ici la route, la forme du JSON et l'annonce
de la capacité `roles-models`. Les valeurs attendues sont écrites à la main d'après model-policy.json, guildery.conf et les lanceurs."""
import json
import shutil

import pytest
from conftest import HOME

from guildery.service.role_settings import RoleSettings

DIR = HOME / "contexts"
KEYS = ["grill", "grill-judge", "shaper", "release-review", "postmortem", "improve", "card", "committee", "governor-ops", "build",
        "review", "straighten", "compact", "demo", "tm", "boardmaster", "dispatch"]


@pytest.fixture(autouse=True)
def clean():
    shutil.rmtree(DIR, ignore_errors=True)
    yield
    shutil.rmtree(DIR, ignore_errors=True)


def declare(name, doc=None, raw=None):
    DIR.mkdir(exist_ok=True)
    steps = {"workflow": {"steps": [{"id": "scope", "label": "Cadrage"}]}}   # a context ProposalFlow accepts
    (DIR / f"{name}.json").write_text(raw if raw is not None else json.dumps({"id": name, "label": name.title(), **steps, **(doc or {})}))


def roles(client):
    r = client.get("/api/roles")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    return r.json()


def test_get_api_roles_serves_the_17_roles_with_sources(client):
    d = roles(client)
    assert set(d) == {"rev", "at", "permission", "models", "skills", "boards", "roles"} and d["rev"] and d["at"]
    assert d["permission"] == "bypassPermissions"
    assert [m["key"] for m in d["models"]] == ["scout", "default", "slow"] and all(m["id"].startswith("claude-") for m in d["models"])
    assert "tdd" in d["skills"]
    assert [r["key"] for r in d["roles"]] == KEYS
    by = {r["key"]: r for r in d["roles"]}
    assert set(by["build"]) == {"key", "dept", "session", "template", "boards"}
    assert by["build"]["dept"] == "tech" and by["build"]["session"] is True and by["governor-ops"]["session"] is False
    t = by["review"]["template"]
    assert t["model"] == {"value": "default", "source": "operating/model-policy.json", "applied": True}
    assert t["effort"]["value"] == "high" and t["modelId"].startswith("claude-")
    assert t["skill"] == {"value": None, "source": "aucun skill", "applied": False}
    assert t["enabled"] == {"value": True, "source": "défaut : aucune clé enabled", "applied": True}
    assert by["compact"]["template"]["model"] == {"value": "default", "source": "défaut du moteur (sessions.py)", "applied": True}
    assert by["committee"]["template"]["budget"]["value"] == 8 and "bin/committee" in by["committee"]["template"]["budget"]["source"]
    assert by["build"]["template"]["model"]["source"] == "guildery.conf BUILD_MODEL"
    assert by["build"]["template"]["alert"]["source"] == "guildery.conf BUILD_ALERT_USD" and by["review"]["template"]["alert"] is None
    assert by["card"]["template"]["total"]["source"] == "guildery.conf CARD_BUDGET_USD" and by["review"]["template"]["total"] is None


def test_without_contexts_only_self_equal_to_the_template(client):
    d = roles(client)
    assert d["boards"] == [{"id": "self", "label": "Self", "wired": True, "why": None, "status": None, "file": "", "faults": [],
                            "summary": {"fields": 0, "disabled": 0, "reenabled": 0}}]
    for r in d["roles"]:
        assert list(r["boards"]) == ["self"]
        on_self = r["boards"]["self"]
        assert on_self["state"] == "inherit" and on_self["model"]["state"] == "inherit"
        assert on_self["model"]["value"] == r["template"]["model"]["value"] and on_self["model"]["source"] == r["template"]["model"]["source"]


def test_a_board_file_with_roles_is_shown_overridden_and_not_wired(client):
    declare("tempo", {"status": "declared-not-wired"})
    declare("data", {"status": "declared-not-wired", "roles": {"review": {"model": "scout", "skill": "tdd"}, "build": {"enabled": False}}})
    d = roles(client)
    boards = {b["id"]: b for b in d["boards"]}
    assert [b["id"] for b in d["boards"]] == ["self", "data", "tempo"]
    assert boards["data"] == {"id": "data", "label": "Data", "wired": False, "why": "aucun lancement ne passe encore ce board",
                              "status": "declared-not-wired", "file": "contexts/data.json", "faults": [],
                              "summary": {"fields": 2, "disabled": 1, "reenabled": 0}}
    assert boards["tempo"]["wired"] is False and boards["tempo"]["why"] and boards["tempo"]["summary"] == {"fields": 0, "disabled": 0, "reenabled": 0}
    by = {r["key"]: r["boards"] for r in d["roles"]}
    assert by["review"]["data"]["state"] == "over"
    assert by["review"]["data"]["model"] == {"value": "scout", "source": "surchargé · contexts/data.json", "state": "over", "applied": False}   # no launch passes the board
    assert by["review"]["data"]["effort"]["state"] == "inherit" and by["review"]["tempo"]["model"]["value"] == "default"
    assert by["review"]["data"]["skill"] == {"value": "tdd", "source": "surchargé · contexts/data.json", "state": "over", "applied": False}
    assert by["build"]["data"]["state"] == "off" and by["build"]["data"]["model"] == {"value": None, "source": "sans objet", "state": "na", "applied": False}
    assert by["build"]["data"]["enabled"]["value"] is False and by["build"]["self"]["state"] == "inherit"


def test_an_invalid_board_is_a_fault_with_no_override_shown(client):
    declare("data", {"roles": {"review": {"model": "opus"}}})
    declare("broken", raw="{pas du json")   # no context for ProposalFlow: no board
    d = roles(client)
    boards = {b["id"]: b for b in d["boards"]}
    assert boards["data"]["faults"] and "opus" in boards["data"]["faults"][0] and boards["data"]["summary"]["fields"] == 0
    assert "broken" not in boards
    assert {r["boards"]["data"]["state"] for r in d["roles"]} == {"inherit"}


def test_a_core_that_cannot_read_its_policy_answers_503(client, monkeypatch):
    def refuse(self):
        raise ValueError("operating/model-policy.json: absent or not an object")
    monkeypatch.setattr(RoleSettings, "table", refuse)
    r = client.get("/api/roles")
    assert r.status_code == 503 and r.json()["error"]["code"] == "unavailable"


def test_roles_models_is_announced_in_features(client):
    assert "roles-models" in client.get("/api/state").json()["features"]
