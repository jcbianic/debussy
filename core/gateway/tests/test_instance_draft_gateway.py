"""The draft over HTTP (card 331, T5): what waits and how the last publication went are read, and the Director asks for a publication."""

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
