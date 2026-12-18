"""The draft over HTTP (card 331, T5): what waits and how the last publication went are read, and the Director asks for a publication."""

import dataclasses

import pytest
from fastapi.testclient import TestClient

from conftest import BOARD
from debussy.kernel.caller import DIRECTOR, Caller
from debussy_gateway.app import create_app


def follows(version):
    raise AssertionError(f"the pin moved to {version}")


@pytest.mark.proves("331:C10")
def test_the_gateway_says_what_waits_and_how_the_publication_the_directors_gesture_asked_went(drafted_repo):
    r = drafted_repo
    debussy = r.world.debussy_for(r.settings)
    with TestClient(create_app(debussy, sweep_every=0, update_every=0, watch_every=0)) as client:
        assert client.get("/instance/draft").json() == {"armed": True, "subjects": [], "count": 0, "asked": False, "outcome": None}
        r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
        waiting = client.get("/instance/draft").json()
        assert (waiting["subjects"], waiting["count"], waiting["asked"]) == (["board edit x"], 1, True)
        debussy.instance.publish_asked(follows)
        done = client.get("/instance/draft").json()
        assert (done["subjects"], done["asked"], done["outcome"]["state"]) == ([], False, "published")
        assert "board edit x" in done["outcome"]["title"]


def test_the_director_asks_a_publication_for_what_a_session_wrote_and_nothing_waiting_is_refused(drafted_repo):
    r = drafted_repo
    debussy = r.world.debussy_for(r.settings)
    with TestClient(create_app(debussy, sweep_every=0, update_every=0, watch_every=0)) as client:
        assert client.post("/instance/draft/publish").status_code == 409
        r.world.boards.edit("x", BOARD.format(name="Deux"), Caller(kind="session", ref="s"))
        assert client.get("/instance/draft").json()["asked"] is False  # a session's gesture waits
        asked = client.post("/instance/draft/publish")
        assert asked.status_code == 202 and asked.json()["asked"] is True
        debussy.instance.publish_asked(follows)
        assert client.get("/instance/draft").json()["outcome"]["state"] == "published"


@pytest.mark.proves("331:C14")
def test_the_console_s_update_waits_in_the_draft_as_a_pin_the_publisher_merges_and_the_alignment_asks(drafted_repo, monkeypatch):
    def lock(folder):
        (folder / "uv.lock").write_text("lock\n")

    monkeypatch.setattr("debussy_gateway.instance.locked", lock)
    r = drafted_repo
    r.world.published = ["0.0.2"]
    debussy = r.world.debussy_for(r.settings)

    def follow(version):
        debussy.runtime.update(version, agreed=True)
        return "asked"

    with TestClient(create_app(debussy, sweep_every=0, update_every=0, watch_every=0)) as client:
        asked = client.post("/instance/update", json={"version": "0.0.2"})
        assert asked.status_code == 202 and (asked.json()["subjects"], asked.json()["asked"]) == (["Pin Debussy 0.0.2"], True)
        assert client.get("/instance/upkeep").json()["phase"]["state"] == "nothing"  # nothing is asked of the cycle before the merge
        assert client.get("/instance/upkeep").json()["update"]["step"] == "asked"
        done = debussy.instance.publish_asked(follow)
        assert done.state == "published" and done.title == "Pin Debussy 0.0.2"
        phase = client.get("/instance/upkeep").json()["phase"]
        assert (phase["state"], phase["kind"], phase["target"]) == ("asked", "update", "0.0.2")
        assert client.get("/instance/upkeep").json()["update"]["step"] == "preparing"
        assert debussy.runtime.pin() == "0.0.2"  # the root follows what was merged (`about().pinned` is read once, for what runs)


@pytest.mark.proves("567:C1")
def test_the_three_requests_are_refused_no_taker_when_the_start_that_launched_the_gateway_is_dead(drafted_repo):
    r = drafted_repo
    r.world.published, r.world.start_alive = ["0.0.2"], False
    env = {**r.settings.env, "DEBUSSY_START_PID": "4242"}
    debussy = r.world.debussy_for(dataclasses.replace(r.settings, env=env))
    r.world.boards.edit("x", BOARD.format(name="Deux"), Caller(kind="session", ref="s"))
    with TestClient(create_app(debussy, sweep_every=0, update_every=0, watch_every=0)) as client:
        for route, body in (("/instance/update", {"version": "0.0.2"}), ("/instance/restart", None), ("/instance/draft/publish", None)):
            refused = client.post(route, json=body) if body else client.post(route)
            assert (refused.status_code, refused.json()["code"]) == (409, "NO_TAKER"), route
