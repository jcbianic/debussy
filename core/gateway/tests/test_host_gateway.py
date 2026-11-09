"""The Host brick over HTTP: the machine now, and its history; an unknown period is 422."""

from fastapi.testclient import TestClient

from debussy_gateway.app import create_app


def client(world):
    return TestClient(create_app(world.debussy, sweep_every=0))


def test_the_machine_now_with_its_measures_and_its_level(world):
    v = client(world).get("/host").json()
    assert (v["cores"], v["load"], v["level"]) == (4, 1.0, "ok")
    assert v["measures"] == [{"key": "cpu", "pct": 25.0, "level": "ok", "warn": 50.0, "bad": 80.0}]
    assert v["mem_total"] is None  # not read: there, as null


def test_the_history_of_a_period_and_an_unknown_one(world):
    c = client(world)
    empty = c.get("/host/history").json()
    assert (empty["period"], empty["step"], empty["since"], empty["points"]) == ("24h", 300, None, [])
    assert empty["start"] < empty["end"]
    world.host.sample()
    h = c.get("/host/history", params={"period": "7d"}).json()
    assert (h["step"], len(h["points"]), h["points"][0]["cpu"], h["points"][0]["gap"]) == (1800, 1, 25.0, False)
    bad = c.get("/host/history", params={"period": "1y"})
    assert bad.status_code == 422 and bad.json()["code"] == "PERIOD"
