"""The Plan brick over HTTP: the plan read, an idea typed in (201), a decision taken (`Changed`), and the refusals' codes."""

IDEA = {"title": "Un tri des idées", "brief": "Pour ne pas les perdre"}


def test_the_plan_is_read_with_its_columns_in_order_and_what_waits_to_be_sorted(client):
    empty = client.get("/plan").json()
    assert [c["key"] for c in empty["columns"]] == ["live", "now", "next", "later", ""]
    assert empty["triage"] == []
    made = client.post("/plan/ideas", json=IDEA)
    assert made.status_code == 201
    assert (made.json()["key"], made.json()["triage"], made.json()["card"]) == ("intake:1", "raw", None)
    got = client.get("/plan").json()
    assert [i["key"] for i in got["triage"]] == ["intake:1"]
    assert got["columns"][4]["tiles"][0] == {"kind": "intake", "intake": got["triage"][0]}


def test_an_idea_signed_as_the_one_who_typed_it_in(client):
    assert client.post("/plan/ideas", json=IDEA).json()["created_by_name"] == "director"


def test_a_decision_answers_the_change_that_undoes_it_and_that_change_restores_the_plan(client):
    client.post("/plan/ideas", json=IDEA)
    before = client.get("/plan").json()
    drop = {"kind": "dropped", "reason": "en double"}
    changed = client.post("/plan/changes", json={"key": "intake:1", "change": drop})
    assert changed.status_code == 200
    assert (changed.json()["after"]["reason"], changed.json()["before"]["kind"]) == ("en double", "triaged")
    assert client.get("/plan").json()["triage"] == []
    client.post("/plan/changes", json={"key": "intake:1", "change": changed.json()["before"]})
    assert client.get("/plan").json() == before


def test_a_refused_decision_has_its_code_and_an_unknown_intake_is_404(client):
    client.post("/plan/ideas", json=IDEA)
    nothing = client.post("/plan/changes", json={"key": "intake:1", "change": {"kind": "dropped", "reason": " "}})
    assert (nothing.status_code, nothing.json()["code"]) == (422, "REASON")
    merged = client.post("/plan/changes", json={"key": "intake:1", "change": {"kind": "merged", "into": "intake:1"}})
    assert (merged.status_code, merged.json()["code"]) == (422, "MERGE_SELF")
    gone = client.post("/plan/changes", json={"key": "intake:9", "change": {"kind": "dropped", "reason": "x"}})
    assert (gone.status_code, gone.json()["code"]) == (404, "NOT_FOUND")


def test_a_cut_the_plan_does_not_admit_is_422(client):
    refused = client.get("/plan", params={"columns": "release"})
    assert (refused.status_code, refused.json()["code"]) == (422, "CUT")
