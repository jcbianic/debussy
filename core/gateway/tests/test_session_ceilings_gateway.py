"""The ceilings of Session over HTTP: `/sessions/ceilings` is read and set as the Director (a route before `/{key}`, or `ceilings` would be
taken for a session's key); a cap out of its bounds is 422."""


def test_the_cap_is_read_and_set_as_the_director(client, world):
    first = client.get("/sessions/ceilings")
    assert first.status_code == 200
    assert first.json() == {
        "cap": 4,
        "cap_source": "default",
        "cap_min": 1,
        "cap_max": 99,
        "budget_usd": None,
        "period": "day",
        "spent": 0.0,
        "budget_min": 0.01,
        "runner": "",
        "set_by": "",
        "set_at": "",
    }
    put = client.put("/sessions/ceilings", json={"cap": 6})
    assert put.status_code == 200 and (put.json()["cap"], put.json()["cap_source"]) == (6, "ledger")
    assert client.get("/sessions/ceilings").json()["cap"] == 6
    assert world.sessions.capacity().cap == 6  # the barrier reads it, with no restart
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


def test_the_budget_is_read_and_set_as_the_director(client, world):
    put = client.put("/sessions/ceilings", json={"budget_usd": 10, "period": "week"})
    assert put.status_code == 200 and (put.json()["budget_usd"], put.json()["period"]) == (10, "week")
    assert world.sessions.capacity().budget_usd == 10  # the barrier reads it, with no restart
    assert client.get("/sessions").json()["capacity"]["budget_usd"] == 10  # the page the console polls carries it
    assert client.put("/sessions/ceilings", json={"no_budget": True}).json()["budget_usd"] is None


def test_a_budget_out_of_bounds_or_of_an_unknown_period_is_422(client, world):
    zero = client.put("/sessions/ceilings", json={"budget_usd": 0})
    assert zero.status_code == 422 and zero.json()["code"] == "BUDGET"
    year = client.put("/sessions/ceilings", json={"budget_usd": 5, "period": "year"})
    assert year.status_code == 422 and year.json()["code"] == "PERIOD"
    assert client.put("/sessions/ceilings", json={"budget_usd": "ten"}).status_code == 422  # malformed
    assert client.put("/sessions/ceilings", json={"budget_usd": True}).status_code == 422  # not coerced to 1
    assert world.sessions.ceilings().budget_usd is None  # nothing was written


def test_a_runner_s_ceilings_are_read_by_its_id_and_the_hub_s_without(client, world):
    runner = world.runners.join("jc", "laptop").id
    client.put("/sessions/ceilings", json={"cap": 6})
    assert client.get("/sessions/ceilings", params={"runner": runner}).json()["cap"] == 4  # the Hub's cap is the Hub's alone
    assert client.get("/sessions/ceilings", params={"runner": runner}).json()["runner"] == runner
    assert client.get("/sessions/ceilings").json()["cap"] == 6
    refused = client.put("/sessions/ceilings", json={"cap": 2, "runner": runner})
    assert refused.status_code == 409 and refused.json()["code"] == "DIRECTOR_ONLY"  # the anonymous Director is not the runner's
