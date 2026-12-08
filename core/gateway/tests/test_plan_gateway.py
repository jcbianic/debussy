"""The Plan brick over HTTP: the plan read, an idea typed in (201), a decision taken (`Changed`), and the refusals' codes."""

from conftest import write_agent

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
    assert got["columns"][4]["tiles"][0] == {"kind": "intake", "intake": got["triage"][0], "feature": None, "row": ""}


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
    refused = client.get("/plan", params={"columns": "board"})
    assert (refused.status_code, refused.json()["code"]) == (422, "CUT")


def test_a_feature_is_made_attached_to_and_dragged_and_each_cut_of_it_is_read(client):
    made = client.post("/plan/features", json={"title": "Un tri", "destination": "Les idées ne se perdent plus"})
    assert made.status_code == 201
    assert (made.json()["key"], made.json()["destination"]) == ("feature:1", "Les idées ne se perdent plus")
    client.post("/plan/ideas", json=IDEA)
    attached = client.post("/plan/changes", json={"key": "intake:1", "change": {"kind": "attached", "feature": "feature:1"}})
    assert attached.status_code == 200
    client.post("/plan/changes", json={"key": "feature:1", "change": {"kind": "placed", "horizon": "now"}})
    grid = client.get("/plan").json()
    assert [(c["key"], [t["kind"] for t in c["tiles"]]) for c in grid["columns"] if c["tiles"]] == [("now", ["feature"])]
    assert grid["columns"][1]["tiles"][0]["feature"]["progress"]["total"] == 1
    rows = client.get("/plan", params={"rows": "feature"}).json()
    assert [r["key"] for r in rows["rows"]] == ["feature:1", ""]
    one = client.get("/plan", params={"scope": "feature:1"}).json()
    assert [i["key"] for i in one["feature"]["intakes"]] == ["intake:1"] and one["feature"]["intakes"][0]["horizon"] == "now"


def test_a_feature_without_a_title_is_422_and_an_unknown_one_is_404(client):
    assert client.post("/plan/features", json={"title": " "}).status_code == 422
    gone = client.post("/plan/changes", json={"key": "feature:9", "change": {"kind": "placed", "horizon": "now"}})
    assert (gone.status_code, gone.json()["code"]) == (404, "NOT_FOUND")
    assert client.get("/plan", params={"scope": "feature:9"}).status_code == 404


def test_a_release_is_made_filled_read_and_delivered_and_leaves_the_read(client):
    made = client.post("/plan/releases", json={"name": "1.0", "date": "2027-03-01"})
    assert (made.status_code, made.json()["key"], made.json()["state"]) == (201, "release:1", "open")
    assert client.post("/plan/releases", json={"name": " "}).status_code == 422
    assert client.post("/plan/releases", json={"name": "x", "date": "bientôt"}).json()["code"] == "DATE"
    client.post("/plan/features", json={"title": "Un tri"})
    filed = client.post("/plan/changes", json={"key": "feature:1", "change": {"kind": "filed", "release": "release:1"}})
    assert filed.status_code == 200
    seen = client.get("/plan", params={"columns": "release"}).json()
    assert [c["key"] for c in seen["columns"]] == ["live", "release:1", ""]
    assert [(r["key"], r["features"]) for r in seen["releases"]] == [("release:1", ["feature:1"])]
    delivered = client.post("/plan/changes", json={"key": "release:1", "change": {"kind": "delivered"}})
    assert delivered.status_code == 200
    assert client.get("/plan", params={"columns": "release"}).json()["releases"] == []
    again = client.post("/plan/changes", json={"key": "release:1", "change": {"kind": "delivered"}})
    assert (again.status_code, again.json()["code"]) == (409, "DELIVERED")
    assert client.post("/plan/changes", json={"key": "release:9", "change": {"kind": "delivered"}}).status_code == 404


def team(world, *ids):
    folder = world.folder.parent / "agents"
    for id in ("satie", "ravel"):
        write_agent(folder, id, persona=f'name = "{id.title()}"\n')
    file = world.folder.parent / "plans" / "plan.toml"
    file.parent.mkdir(exist_ok=True)
    file.write_text(f"recruits = {list(ids)!r}\n".replace("'", '"'))
    world.plans.sync()


def test_346_c1_the_team_is_read_with_names_and_faces(client, world):
    assert client.get("/plan/recruits").json() == []
    team(world, "satie")
    assert client.get("/plan/recruits").json() == [
        {"agent": "satie", "agent_name": "Satie", "has_face": False, "title": "", "description": "", "working": False, "awaits": False}
    ]


def test_346_c2_a_recruit_is_talked_to_and_its_conversations_listed_with_how_it_is_held_to_read(client, world):
    team(world, "satie")
    assert client.post("/plan/recruits/ravel/conversations", json={"text": "x"}).json()["code"] == "NOT_RECRUIT"
    assert client.post("/plan/recruits/ravel/conversations", json={"text": "x"}).status_code == 409
    r = client.post("/plan/recruits/satie/conversations", json={"text": "Où en est le plan ?"})
    assert r.status_code == 201 and r.json()["name"] == "talk-plan-satie"
    client.post("/plan/recruits/satie/conversations", json={"text": "Autre", "new": True})
    listed = client.get("/plan/recruits/satie/conversations").json()
    assert listed["read_only"] == "declared"
    assert [c["name"] for c in listed["conversations"]] == ["talk-plan-satie.2", "talk-plan-satie"]
    assert client.post("/plan/recruits/satie/conversations", json={"text": "x", "conversation": "nope"}).status_code == 404


def test_an_intake_is_addressed_to_an_active_director_and_the_addressees_are_listed(client, world):
    from debussy.kernel.director import Login

    world.logins = [Login("boris", "Boris", "active", False), Login("carl", "Carl", "revoked", False)]
    client.post("/plan/ideas", json=IDEA)
    assert client.get("/plan/addressees").json() == [{"login": "boris", "name": "Boris"}]
    ok = client.post("/plan/changes", json={"key": "intake:1", "change": {"kind": "addressed", "addressee": "boris"}})
    assert (ok.status_code, ok.json()["before"]["addressee"]) == (200, "")
    assert client.get("/plan").json()["triage"][0]["addressee"] == "boris"
    no = client.post("/plan/changes", json={"key": "intake:1", "change": {"kind": "addressed", "addressee": "carl"}})
    assert (no.status_code, no.json()["code"]) == (422, "ADDRESSEE")
