"""The ceilings of Session over HTTP: `/sessions/ceilings` is read and set as the Director (a route before `/{key}`, or `ceilings` would be
taken for a session's key); a cap out of its bounds is 422."""


def test_the_cap_is_read_and_set_as_the_director(client, world):
    first = client.get("/sessions/ceilings")
    assert first.status_code == 200
    assert first.json() == {"cap": 4, "cap_source": "default", "cap_min": 1, "cap_max": 99}
    put = client.put("/sessions/ceilings", json={"cap": 6})
    assert put.status_code == 200 and (put.json()["cap"], put.json()["cap_source"]) == (6, "ledger")
    assert client.get("/sessions/ceilings").json()["cap"] == 6
    assert world.sessions.capacity().cap == 6  # the gate reads it, with no restart
    back = client.put("/sessions/ceilings", json={"reset_cap": True}).json()
    assert (back["cap"], back["cap_source"]) == (4, "default")


def test_a_cap_out_of_bounds_or_a_request_that_sets_nothing_is_422(client, world):
    out = client.put("/sessions/ceilings", json={"cap": 100})
    assert out.status_code == 422 and out.json()["code"] == "CAP" and "1 à 99" in out.json()["detail"]
    assert client.put("/sessions/ceilings", json={}).json()["code"] == "CEILINGS"
    assert client.put("/sessions/ceilings", json={"cap": "six"}).status_code == 422  # malformed
    assert world.sessions.ceilings().cap_source == "default"  # nothing was written


def test_a_true_is_not_a_cap_and_both_fields_together_are_refused(client, world):
    assert client.put("/sessions/ceilings", json={"cap": True}).status_code == 422  # not coerced to 1
    both = client.put("/sessions/ceilings", json={"cap": 3, "reset_cap": True})
    assert both.status_code == 422 and both.json()["code"] == "CEILINGS"
    assert world.sessions.ceilings().cap_source == "default"  # nothing was written
