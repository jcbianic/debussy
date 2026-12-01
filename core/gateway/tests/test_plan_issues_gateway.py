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
