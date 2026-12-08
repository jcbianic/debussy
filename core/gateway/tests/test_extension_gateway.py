"""An extension adds a route to the gateway and its input limits to /limits, only while it is loaded, behind the Director's door (ADR 0057)."""

from types import SimpleNamespace

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

from debussy.kernel.director import Directors
from debussy.kernel.instance import read as read_instance
from debussy.kernel.settings import Settings
from debussy_gateway import director
from debussy_gateway.app import create_app


def echo_edge() -> SimpleNamespace:
    """A made-up extension's gateway module: a route that reads its configuration, and one limit."""

    def router(bricks):
        r = APIRouter(tags=["echo"])

        @r.get("/echo/hello")
        def hello() -> dict[str, str]:
            return {"language": str(bricks().settings.instance.extensions["echo"].get("language"))}

        return r

    return SimpleNamespace(router=router, LIMITS={"body_bytes": 100})


@pytest.fixture
def served(world, tmp_path):
    """A client on a gateway whose environment provides `echo`; `toml` is what the instance declares of it."""

    def make(toml: str, **options) -> TestClient:
        folder = tmp_path / "demo"
        folder.mkdir(exist_ok=True)
        (folder / "debussy.toml").write_text(f'[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n{toml}')
        settings = Settings(home=None, runtime=tmp_path / "state", instance=read_instance(folder))
        debussy = world.debussy_for(settings)
        debussy.extensions.load(settings.instance, debussy, found=lambda: {"echo": lambda: lambda _: None})
        app = create_app(
            debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0, found=lambda: {"echo": echo_edge}, **options
        )
        return TestClient(app)

    return make


def test_a_loaded_extension_serves_its_route_and_its_limits(served):
    client = served('[extensions.echo]\nlanguage = "fr"\n')
    assert client.get("/echo/hello").json() == {"language": "fr"}
    assert client.get("/limits").json()["extensions"] == {"echo": {"body_bytes": 100}}


@pytest.mark.parametrize("toml", ["", "[extensions.echo]\nenabled = false\n"], ids=["not declared", "off"])
def test_an_extension_not_loaded_has_no_route_and_no_limits(served, toml):
    client = served(toml)
    assert client.get("/echo/hello").status_code == 404
    assert client.get("/limits").json()["extensions"] == {}


def test_a_module_that_does_not_import_leaves_debussy_serving(world, client):
    def broken():
        raise ImportError("no engine")

    app = create_app(world.debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0, found=lambda: {"echo": broken})
    assert TestClient(app).get("/health").json() == {"ok": True}


def test_without_a_session_the_extension_route_answers_401(served, tmp_path, monkeypatch):
    (tmp_path / "director").mkdir()
    (tmp_path / "director" / "director.key").write_text("la-cle\n")
    monkeypatch.setattr(director, "PAUSE", 0)
    client = served("[extensions.echo]\n", directors=Directors(tmp_path / "director"))
    for path in ("/echo/hello", "/limits"):
        r = client.get(path)
        assert r.status_code == 401 and r.json()["code"] == "UNAUTHENTICATED", path
    assert (
        client.post("/director/found", json={"key": "la-cle", "login": "jc", "password": "un mot de passe assez long"}).status_code == 204
    )
    assert client.get("/echo/hello").status_code == 200


def test_the_extensions_the_instance_declares_are_served_with_their_state_and_a_session_opens_on_one(served):
    client = served("[extensions.echo]\n[extensions.quiet]\nenabled = false\n[extensions.lost]\n")
    states = {e["name"]: (e["state"], e["why"]) for e in client.get("/instance/extensions").json()}
    assert states["echo"] == ("loaded", "") and states["quiet"] == ("off", "")
    assert states["lost"][0] == "absent" and "lost" in states["lost"][1]
    told = client.post("/instance/extensions/sessions", json={"text": "Éteins-la", "extension": "lost"})
    assert told.status_code == 200 and told.json()["outcome"] == "started"
    assert client.get("/instance/upkeep").json()["sessions"][0]["title"] == "Éteins-la"
    assert client.post("/instance/extensions/sessions", json={"text": "x", "extension": "nope"}).status_code == 404
    assert client.post("/instance/extensions/sessions", json={}).status_code == 200  # in general: no text, no extension


def test_bare_there_are_no_extensions_to_talk_about(client):
    assert client.get("/instance/extensions").json() == []
    assert client.post("/instance/extensions/sessions", json={"text": "x"}).status_code == 404
