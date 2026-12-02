"""The plan's issues over HTTP: what the boards' groups offer to triage, asked anew only with `fresh`, and an issue taken into the plan."""

from debussy.board import GroupIssues
from debussy.git import Issue

BOARD = '[board]\nname = "Produit"\n\n[[types]]\nid = "idea"\n\n[[states]]\nid = "framing"\n'


def test_the_issues_are_offered_taken_and_never_offered_again(client, world):
    world.define("p", BOARD)
    world.boards.group("p", GroupIssues(id="backlog", label="À cadrer"))
    world.on_github["acme/produit"] = [Issue(12, "Le tableau", "https://x/12"), Issue(7, "Une autre", "https://x/7")]
    got = client.get("/plan/issues").json()
    assert [i["source"] for i in got["issues"]] == ["acme/produit#12", "acme/produit#7"] and got["failure"] == ""
    assert world.fresh_asked == []
    client.get("/plan/issues", params={"fresh": "true"})
    assert world.fresh_asked == ["acme/produit"]
    taken = client.post("/plan/issues", json={"board": "p", "group": "backlog", "number": 12})
    assert (taken.status_code, taken.json()["source"], taken.json()["triage"]) == (201, "issue:acme/produit#12", "raw")
    assert [i["number"] for i in client.get("/plan/issues").json()["issues"]] == [7]
    refused = client.post("/plan/issues", json={"board": "p", "group": "backlog", "number": 99})
    assert (refused.status_code, refused.json()["code"]) == (409, "NOT_IN_GROUP")


def ready(client, world, title="Un tri des idées"):
    world.define("p", BOARD)
    made = client.post("/plan/ideas", json={"title": title, "brief": "Pour ne pas les perdre"}).json()["key"]
    change = {"kind": "triaged", "triage": "ready", "board": "p", "type": "idea", "brief": "Pour ne pas les perdre"}
    assert client.post("/plan/changes", json={"key": made, "change": change}).status_code == 200
    return made.split(":")[1]


def test_a_ready_intake_is_armed_into_a_card_and_read_in_the_live_column(client, world):
    n = ready(client, world)
    load = client.get(f"/plan/intakes/{n}/arming")
    assert (load.status_code, load.json()["board"], load.json()["full"]) == (200, "p", False)
    armed = client.post(f"/plan/intakes/{n}/arm")
    assert (armed.status_code, armed.json()["title"], armed.json()["board"]) == (201, "Un tri des idées", "p")
    live = next(c for c in client.get("/plan").json()["columns"] if c["key"] == "live")
    assert live["live"] and [t["intake"]["card"] for t in live["tiles"]] == [armed.json()["id"]]
    assert live["tiles"][0]["intake"]["progress"]["phase"] == "working"


def test_the_refusals_of_arming_have_their_codes(client, world):
    n = ready(client, world)
    raw = client.post("/plan/ideas", json={"title": "Brute"}).json()["key"].split(":")[1]
    for path, code, status in (
        (f"/plan/intakes/{raw}/arm", "NOT_READY", 409),
        (f"/plan/intakes/{raw}/arming", "NOT_READY", 409),
        ("/plan/intakes/99/arm", "NOT_FOUND", 404),
    ):
        got = client.get(path) if path.endswith("arming") else client.post(path)
        assert (got.status_code, got.json()["code"]) == (status, code), path
    assert client.post(f"/plan/intakes/{n}/arm").status_code == 201
    again = client.post(f"/plan/intakes/{n}/arm")
    assert (again.status_code, again.json()["code"]) == (409, "ARMED")


def test_a_blocked_intake_is_409_blocked_on_arm_and_on_arming_and_a_cycle_is_409(client, world):
    a, b = ready(client, world, "A"), ready(client, world, "B")
    block = {"kind": "blocked", "by": [f"intake:{b}"]}
    assert client.post("/plan/changes", json={"key": f"intake:{a}", "change": block}).status_code == 200
    for got in (client.post(f"/plan/intakes/{a}/arm"), client.get(f"/plan/intakes/{a}/arming")):
        assert (got.status_code, got.json()["code"]) == (409, "BLOCKED")
    loop = client.post("/plan/changes", json={"key": f"intake:{b}", "change": {"kind": "blocked", "by": [f"intake:{a}"]}})
    assert (loop.status_code, loop.json()["code"]) == (409, "CYCLE")
    seen = next(t["intake"] for c in client.get("/plan").json()["columns"] for t in c["tiles"] if t["intake"]["key"] == f"intake:{a}")
    assert (seen["blocked"], [x["key"] for x in seen["blockers"]]) == (True, [f"intake:{b}"])
