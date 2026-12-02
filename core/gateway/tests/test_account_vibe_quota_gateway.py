"""The quota of Mistral Vibe through HTTP (card 286): `?harness=vibe` on the quota routes, Claude's answer unchanged without it, the key
in no answer. Mistral is played by `FakeMistral` (core/conftest.py), which sends the key back in every body."""

import json

KEY = "sk-good-1234abcd"
VIBE = {"harness": "vibe"}
BUDGET = {"vibe_budget": {"usage_percentage": 42.0, "initial_budget": 510.0, "reset_at": "2027-01-01T00:00:00Z", "payg_enabled": False}}


def keyed(world) -> None:
    _ = world.accounts
    world.vibe_dir.mkdir(parents=True, exist_ok=True)
    (world.vibe_dir / ".env").write_text(f"MISTRAL_API_KEY={KEY}\n")


def test_the_month_is_read_through_the_probe_route_and_kept_for_the_get(client, world):
    keyed(world)
    world.mistral.serve("billing/budget", BUDGET)
    assert client.get("/account/quota", params=VIBE).json()["reading"] is None  # cheap: nothing is asked of Mistral
    assert world.mistral.calls == []
    q = client.post("/account/quota/probe", params=VIBE, json={"force": True}).json()
    w = q["reading"]["windows"][0]
    assert (w["kind"], w["used"], w["resets_at"], w["level"], w["beyond"]) == ("month", 0.42, "2027-01-01T00:00:00Z", "ok", "refused")
    assert q["reading"]["source"] == "provider" and q["reading"]["blank"] == "" and q["pacing"] is None
    assert client.get("/account/quota", params=VIBE).json()["reading"] == q["reading"]
    assert KEY not in json.dumps(q)


def test_an_unknown_harness_is_422_on_both_routes(client):
    assert client.get("/account/quota", params={"harness": "x"}).status_code == 422
    r = client.post("/account/quota/probe", params={"harness": "x"}, json={})
    assert r.status_code == 422 and r.json()["code"] == "HARNESS"


def test_a_failed_reading_is_said_without_the_key(client, world):
    keyed(world)
    world.mistral.serve("billing/budget", {"detail": KEY}, 500)
    q = client.post("/account/quota/probe", params=VIBE, json={"force": True}).json()
    assert q["problem"] and KEY not in json.dumps(q)


def test_claude_s_answer_is_the_same_without_the_parameter_and_with_claude(client, world):
    world.claude(quota={"status": "allowed", "rateLimitType": "five_hour", "utilization": 0.25, "resetsAt": 1794236400})
    asked = client.post("/account/quota/probe", json={"force": True}).json()
    plain, named = client.get("/account/quota").json(), client.get("/account/quota", params={"harness": "claude"}).json()
    assert plain == named
    assert set(plain) == {"reading", "level", "fresh", "closed", "probed_at", "problem", "expected", "pacing"}
    # what was there, as it was: the window and the reading keep their fields and values; two fields come with their default
    w = plain["reading"]["windows"][0]
    assert {k: v for k, v in w.items() if k != "beyond"} == {
        "kind": "five_hour", "used": 0.25, "resets_at": "2026-11-09T15:00:00Z", "status": "allowed", "reset": False, "level": "ok",
        "target": w["target"], "pace": w["pace"],
    }  # fmt: skip
    assert w["beyond"] == "refused" and plain["reading"]["blank"] == ""
    assert plain["pacing"] == {"mode": "burn", "kind": "seven_day", "set_at": None, "held": ""} and asked["probed_at"] == plain["probed_at"]
