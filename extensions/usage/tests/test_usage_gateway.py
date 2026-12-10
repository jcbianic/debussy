"""The route: served while the extension is loaded, behind the Director's door, bounded, and writing nothing when it is not."""

import json

import pytest
from fastapi.testclient import TestClient

import debussy_usage
import debussy_usage.gateway as edge
from debussy.build import Debussy, build, init_ledger
from debussy.kernel.instance import read
from debussy.kernel.settings import Settings
from debussy_gateway.app import create_app

CLICK = {"type": "click", "page": "cards-id", "el": None, "role": "field"}


@pytest.fixture
def make(tmp_path):
    """`make(toml)`: a Debussy whose instance declares `toml`, with `usage` provided by the environment; home is none."""

    def _make(toml: str = "[extensions.usage]\n") -> Debussy:
        folder = tmp_path / "demo"
        folder.mkdir(exist_ok=True)
        (folder / "debussy.toml").write_text(f'[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n{toml}')
        settings = Settings(home=None, runtime=tmp_path / "state", instance=read(folder))
        settings.runtime.mkdir(exist_ok=True)
        init_ledger(settings)
        debussy = build(settings)
        debussy.extensions.load(settings.instance, debussy, found=lambda: {"usage": lambda: debussy_usage.wire})
        return debussy

    return _make


@pytest.fixture
def served(make, tmp_path):
    def _served(toml: str = "[extensions.usage]\n") -> TestClient:
        return TestClient(create_app(make(toml), sweep_every=0, update_every=0, found=lambda: {"usage": lambda: edge}))

    return _served


def written(tmp_path):
    return (
        list((tmp_path / "state" / "extensions" / "usage").glob("*.jsonl"))
        if (tmp_path / "state" / "extensions" / "usage").exists()
        else []
    )


@pytest.mark.parametrize("toml", ["", "[extensions.usage]\nenabled = false\n"], ids=["not declared", "off"])
def test_off_the_route_answers_404_and_nothing_is_written(served, tmp_path, toml):
    client = served(toml)
    assert client.post("/usage/events", json={"events": [CLICK]}).status_code == 404
    assert written(tmp_path) == [] and "usage" not in client.get("/limits").json()["extensions"]


def test_a_batch_over_the_limits_is_refused(served, tmp_path):
    client = served()
    assert client.post("/usage/events", json={"events": [CLICK] * 201}).status_code == 422
    big = json.dumps({"events": [{**CLICK, "el": "a" * 100}] * 100}).encode()
    assert len(big) < 65536 and client.post("/usage/events", content=big).status_code == 204
    over = b" " * 65537
    assert client.post("/usage/events", content=over).status_code == 422
    assert len(written(tmp_path)[0].read_text().splitlines()) == 100


def test_the_limits_are_served_while_loaded(served):
    assert served().get("/limits").json()["extensions"]["usage"] == {"batch_events": 200, "batch_bytes": 65536}


def test_a_valid_batch_is_stored(served, tmp_path):
    client = served()
    r = client.post("/usage/events", json={"events": [CLICK, {"type": "command", "page": "index", "id": "card.pause", "via": "palette"}]})
    assert r.status_code == 204 and r.content == b""
    (file,) = written(tmp_path)
    assert [json.loads(line)["type"] for line in file.read_text().splitlines()] == ["click", "command"]
    assert client.post("/usage/events", json={"events": [{"type": "capped"}]}).status_code == 422
    assert len(file.read_text().splitlines()) == 2


def test_the_digest_is_read_on_demand_within_the_kept_days(served, tmp_path):
    client = served("[extensions.usage]\ndays = 7\n")
    client.post("/usage/events", json={"events": [CLICK]})
    got = client.get("/usage/digest")
    assert got.status_code == 200
    body = got.json()
    assert (body["days"], body["kept"], body["events"], body["board"]) == (7, 7, 1, "")
    assert "board" in body["why"] and "cards-id" in body["markdown"]
    assert client.get("/usage/digest?days=1").json()["days"] == 1
    for bad in ("0", "8", "x"):
        assert client.get(f"/usage/digest?days={bad}").status_code == 422


def test_delete_empties_the_folder(served, tmp_path):
    client = served()
    client.post("/usage/events", json={"events": [CLICK]})
    assert written(tmp_path)
    r = client.delete("/usage/events")
    assert r.status_code == 204 and r.content == b"" and written(tmp_path) == []
    assert client.get("/usage/digest").json()["events"] == 0


def test_an_analysis_without_a_board_is_refused_with_its_reason(served):
    r = served().post("/usage/analyses", json={"days": 7, "markdown": "# x"})
    assert r.status_code == 409 and "board" in r.json()["detail"] and r.json()["code"] == "USAGE_BOARD"


def test_an_analysis_on_a_board_that_does_not_exist_is_card_s_404(served):
    r = served('[extensions.usage]\nboard = "zzzzzz"\n').post("/usage/analyses", json={"days": 7, "markdown": "# x"})
    assert r.status_code == 404


def test_off_the_three_new_routes_answer_404(served):
    client = served("")
    assert client.get("/usage/digest").status_code == 404
    assert client.delete("/usage/events").status_code == 404
    assert client.post("/usage/analyses", json={"days": 7, "markdown": "x"}).status_code == 404


def test_the_digest_carries_its_figures_the_same_digest_the_text_says(served):
    client = served("[extensions.usage]\ndays = 7\n")
    visit = {"type": "visit", "page": "cards-id", "active_ms": 90_000, "width": "wide", "rail": "open", "lang": "fr", "depth": 9}
    draft = {
        "type": "draft",
        "page": "cards-id",
        "surface": "card-handler",
        "outcome": "abandoned",
        "reword": "none",
        "first_ms": 1,
        "active_ms": 10,
        "files": 0,
    }
    command = {"type": "command", "page": "index", "id": "go.home", "via": "palette"}
    client.post("/usage/events", json={"events": [visit, CLICK, draft, command]})
    f = client.get("/usage/digest?days=7").json()["figures"]
    assert (f["days"], f["events"], f["capped"]) == (7, 4, 0) and f["first"] == f["last"] != ""
    assert len(f["by_day"]) == 7 and f["by_day"][-1] == {"day": f["last"], "events": 4, "active_ms": 90_000}
    (page, _) = f["pages"]
    assert page == {
        "page": "cards-id",
        "visits": 1,
        "active_ms": 90_000,
        "depth": 9,
        "clicked": [],
        "unnamed": [{"role": "field", "n": 1}],
        "blocks": [],
        "unseen": [],
    }
    assert f["commands"] == [{"id": "go.home", "key": 0, "palette": 1}]
    assert f["surfaces"][0]["abandoned_pct"] == 100
    assert f["widths"] == [{"value": "wide", "n": 1}] and isinstance(f["never"], list)


@pytest.mark.proves("446:C2")
def test_an_analysis_is_signed_by_the_director_who_clicked(make):
    from types import SimpleNamespace

    from fastapi import FastAPI

    from debussy.kernel.caller import director
    from debussy_gateway import director as door

    made = []
    cards = SimpleNamespace(create=lambda req, caller: made.append(caller) or SimpleNamespace(id=7))
    bricks = SimpleNamespace(settings=make('[extensions.usage]\nboard = "auto"\n').settings, cards=cards)
    app = FastAPI()
    app.include_router(edge.router(lambda: bricks))
    app.dependency_overrides[door.caller] = lambda: director("alice")
    r = TestClient(app).post("/usage/analyses", json={"days": 7, "markdown": "# x"})
    assert r.status_code == 201, r.text
    assert made == [director("alice")]
