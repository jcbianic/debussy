"""The Card brick over HTTP: each route calls `Cards` as the Director and serves its view; refusals become 404, 422, 409."""

import time

import pytest

from conftest import card_branch, git
from debussy.agent import AssignmentTell, Birth
from debussy.card import Change, NewCard, Split, SubCard, Write
from debussy.git import Issue, IssueProject, Pull
from debussy.kernel.caller import Caller
from debussy.session import Start, Tell

AUTO = """
[board]
name = "Auto"
[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "demo"
label = "La démo"
[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"
[[types.decisions]]
id = "validation"
label = "Validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }, { id = "fix", label = "Corriger", note = true }]
[[states]]
id = "review"
[[states]]
id = "delivered"
when = [{ decision = "validation" }, { demanded = true }]
demandable = ["demo", "pr"]
[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"
[[types.journal]]
id = "answer"
label = "Réponse"
by = "director"
"""

QUESTIONS = "[[questions]]\nid = 'tri'\ntext = 'Quel tri ?'\ncontext = 'Ce qui est demandé, et ce qui change selon l option.'\noptions = [{id='a', label='Activité'}, {id='c', label='Création'}]\n"


def test_a_card_is_created_from_a_brief_alone_and_refused_with_neither_title_nor_brief(client):
    r = client.post("/cards", json={"brief": "Une page qui liste\nles sessions."})
    assert r.status_code == 201 and r.json()["title"] == "Une page qui liste"
    assert client.post("/cards", json={}).status_code == 422


OWN = '[board]\nname = "Auto-amélioration"\nself = true\n[[types]]\nid = "work"\nhandler = "card-handler"\n[[states]]\nid = "framing"\n[[states]]\nid = "done"\nend = "success"\n'


def test_a_request_is_a_card_of_the_own_board_asked_from_a_place_and_refused_as_the_brick_says(client, world):
    world.add_board("garden", "todo")
    body = {"text": "Un filtre\n\nSur la liste.", "asked_from": "board:garden"}
    r = client.post("/cards/requests", json=body)
    assert r.status_code == 409 and r.json()["code"] == "NO_SELF_BOARD"  # the instance has no board `self`
    world.define("own", OWN)
    r = client.post("/cards/requests", json=body)
    assert r.status_code == 201
    got = r.json()
    assert (got["card"]["board"], got["card"]["asked_from"], got["card"]["asked_from_name"], got["card"]["title"]) == (
        "own",
        "board:garden",
        "garden",
        "Un filtre",
    )
    assert got["session"] and got["session"] == client.get(f"/cards/{got['card']['id']}").json()["handler"]["id"]
    assert client.post("/cards/requests", json={**body, "asked_from": "nowhere"}).status_code == 422
    assert client.post("/cards/requests", json={**body, "asked_from": "board:ghost"}).status_code == 404
    assert client.post("/cards/requests", json={"text": " "}).status_code == 422
    assert client.post("/cards/requests", json={"text": "Du neuf"}).json()["card"]["asked_from"] == "instance"  # the default origin


def test_the_listing_filters_the_requests_of_a_place_and_the_open_ones(client, world):
    world.add_board("garden", "todo")
    world.define("own", OWN)
    ask = lambda text, origin: client.post("/cards/requests", json={"text": text, "asked_from": origin}).json()["card"]["id"]  # noqa: E731
    one, two, three = ask("Un", "board:garden"), ask("Deux", "board:garden"), ask("Trois", "instance")
    world.cards.set(str(two), Change.to_state("done"))
    ids = lambda **params: [x["id"] for x in client.get("/cards", params=params).json()["cards"]]  # noqa: E731
    assert ids(asked_from="board:garden") == [two, one] and ids(asked_from="board:garden", open="true") == [one]
    assert ids(asked_from="instance") == [three] and ids(open="true") == [three, one]
    assert client.get("/cards", params={"asked_from": "nowhere"}).status_code == 422


def test_a_card_is_created_archived_and_unarchived_as_the_director(client, world):
    world.add_board("self", "todo", "draft")
    r = client.post("/cards", json={"title": "Le tableau", "brief": "Une page.", "board": "self"})
    assert r.status_code == 201 and (r.json()["id"], r.json()["state"]) == (1, "todo")
    world.cards.set("1", Change.to_state("draft"))  # its handler moves it: no route for the Director (ADR 0065)
    archived = client.post("/cards/1/archive", json={"reason": "en double"}).json()
    assert archived["id"] == 1 and archived["archived_at"]
    back = client.post("/cards/1/unarchive", json={"reason": "pas en double"}).json()
    assert back["id"] == 1 and back["archived_at"] is None
    assert client.post("/cards/1/archive").status_code == 200  # a reason is optional
    assert {line["actor"] for line in client.get("/cards/1").json()["journal"]} == {"director"}


def test_the_listing_passes_its_filters_and_the_archive_flags_to_the_brick(client, world):
    world.add_board("self", "todo")
    world.add_board("garden", "todo")
    for title, board in (("Un", "self"), ("Deux", "garden"), ("Trois", "self")):
        client.post("/cards", json={"title": title, "board": board})
    client.post("/cards/3/archive")
    titles = lambda **params: [x["title"] for x in client.get("/cards", params=params).json()["cards"]]  # noqa: E731
    assert titles() == ["Deux", "Un"] and titles(archived=True) == ["Trois"] and sorted(titles(all=True)) == ["Deux", "Trois", "Un"]
    assert titles(board="self") == ["Un"] and titles(q="deu") == ["Deux"] and titles(state="todo", limit=1, offset=1) == ["Un"]
    assert client.get("/cards", params={"limit": 200}).status_code == 200
    assert client.get("/cards", params={"limit": 201}).status_code == 422  # a page is never the whole ledger


def test_the_search_is_served_before_the_card_route_and_bounds_its_limit(client, world):
    world.add_board("self", "todo")
    client.post("/cards", json={"title": "Évolution du plan", "board": "self"})
    client.post("/cards", json={"title": "Autre", "board": "self"})
    found = client.get("/cards/search", params={"q": "#1"})  # `#` encoded by the client: not read as a fragment
    assert found.status_code == 200
    card = found.json()["cards"][0]
    assert card["id"] == 1 and card["board_name"] == "self" and card["archived"] is False and "brief" not in card
    assert [c["id"] for c in client.get("/cards/search", params={"q": "evolution"}).json()["cards"]] == [1]
    assert client.get("/cards/search").status_code == 200  # no text: the latest cards, never `/{id}` told "search"
    assert client.get("/cards/search", params={"limit": 1}).json()["cards"][0]["id"] == 2
    assert client.get("/cards/search", params={"limit": 0}).status_code == 422
    assert client.get("/cards/search", params={"limit": 51}).status_code == 422


def test_the_listing_carries_what_each_card_is_doing(client, world):
    world.add_board("self", "todo")
    client.post("/cards", json={"title": "Un", "board": "self"})
    client.post("/cards", json={"title": "Deux", "board": "self"})
    client.post("/cards/2/archive")
    listing = client.get("/cards", params={"all": True}).json()
    assert list(listing["activity"]) == ["1"] and listing["activity"]["1"]["word"]  # the archived one has none


def test_the_detail_shows_a_card_and_its_sessions_and_the_board_its_cards(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    d = client.get("/cards/1").json()
    assert {"card", "journal", "sessions", "handler", "awaited", "groups", "course", "activity", "moves"} <= set(d)
    assert [c["card"]["id"] for c in client.get("/cards/board/auto").json()["columns"][0]["states"][0]["cards"]] == [1]


def test_what_waits_on_a_board_is_listed_with_its_reason(client, world):
    world.define("auto", AUTO)
    assert client.get("/cards/board/auto/waiting").json() == {"board": "auto", "cards": [], "paused": False}
    world.paused = True  # the pass is held: the card's handler is not started
    client.post("/cards", json={"title": "T", "board": "auto"})
    waits = client.get("/cards/board/auto/waiting").json()["cards"]
    assert [(w["card"], w["title"], w["reason"], w["rank"]) for w in waits] == [(1, "T", "start", 0)] and waits[0]["since"]
    assert client.get("/cards/board/ghost/waiting").status_code == 404


def test_what_a_board_has_delivered_is_served_in_clusters_and_a_board_unknown_is_not_found(client, world):
    world.define("auto", AUTO)
    assert client.get("/cards/board/auto/delivered").json() == {
        "board": "auto", "board_name": "Auto", "total": 0, "themes": [], "cards": [], "parents": [],
    }  # fmt: skip
    assert client.get("/cards/board/auto/delivered", params={"q": "rien"}).status_code == 200
    assert client.get("/cards/board/ghost/delivered").status_code == 404


def test_the_release_of_the_delivered_cards_is_served_and_says_when_nothing_could_be_read(client, world):
    world.define("auto", AUTO)  # no repository: no tag to read
    found = client.get("/cards/board/auto/releases").json()
    assert (found["board"], found["tags"], found["cards"], found["answered"]) == ("auto", [], {}, False) and found["read_at"]
    assert client.get("/cards/board/ghost/releases").status_code == 404


def test_what_a_board_has_cost_and_delivered_is_served(client, world):
    world.define("auto", AUTO)
    got = client.get("/cards/board/auto/stats").json()
    by_type = got.pop("by_type")
    assert got == {
        "board": "auto", "cost_24h_usd": 0, "cost_7d_usd": 0, "cost_usd": 0, "budget_per_card_usd": None,
        "delivery_median_s": None, "failure_rate": None, "delivered": 0, "failed": 0, "running": 0,
    }  # fmt: skip
    assert [t["type"] for t in by_type] == ["work"]  # every type, with or without a target
    client.post("/cards", json={"title": "T", "board": "auto"})
    assert client.get("/cards/board/auto/stats").json()["running"] == 1
    assert client.get("/cards/board/ghost/stats").status_code == 404


def test_the_stays_of_a_board_are_served_state_by_state(client, world):
    world.define("auto", AUTO)
    got = client.get("/cards/board/auto/stays").json()
    assert (got["board"], got["board_name"]) == ("auto", "Auto") and got["since"] < got["until"]
    states = got["states"]
    assert [s["state"] for s in states] == ["review", "delivered"]  # in the board's order
    assert all(s["entries"] == 0 and s["net_median_s"] is None and s["over"] is None for s in states)
    assert client.get("/cards/board/ghost/stays").status_code == 404


def test_the_stays_serve_the_drain_of_the_columns_that_ask_for_it(client, world):
    world.define(
        "auto",
        AUTO.replace('id = "review"', 'id = "review"', 1)
        + '[[columns]]\nid = "review"\nstates = ["review"]\ndrain = true\n\n[[columns]]\nid = "delivered"\nstates = ["delivered"]\n',
    )
    got = client.get("/cards/board/auto/stays").json()
    assert got["drains"] == [{"column": "review", "cards": 0, "exits": 0, "places": 0, "median": None, "seconds": 0}]
    assert [c["drain"] for c in client.get("/cards/board/auto").json()["columns"]] == [True, False]


def test_the_targets_of_a_card_and_the_medians_of_a_type_are_served(client, world):
    world.define("auto", AUTO + "[targets]\ncost = { work = 2.0 }\n")
    client.post("/cards", json={"title": "T", "board": "auto"})
    assert [(g["measure"], g["target"], g["over"]) for g in client.get("/cards/1").json()["targets"]] == [("cost", 2.0, False)]
    work = client.get("/cards/board/auto/stats").json()["by_type"][0]
    assert {k: work[k] for k in ("type", "label", "cards")} == {"type": "work", "label": "work", "cards": 0}
    assert not {"cost_median_usd", "cost_target_usd", "lead_median_s", "lead_target_s"} & work.keys()  # the figures carry them now
    assert work["cost"] == {
        "median": None,
        "low": None,
        "high": 2.0,
        "n": 0,
        "kind": "target",
        "short": False,
        "need": 8,
        "count": 0,
        "points": [],
    }
    assert work["lead"] == {
        "median": None,
        "low": None,
        "high": None,
        "n": 0,
        "kind": "",
        "short": False,
        "need": 8,
        "count": 0,
        "points": [],
    }


def test_the_trend_of_a_board_is_served_from_the_ledger(client, world):
    world.define("auto", AUTO)
    assert client.get("/cards/board/auto/quality").json() == {
        "board": "auto",
        "points": [],
        "hot": [],
        "hot_share": 0,
        "time_median_s": None,
        "usual": [],
    }
    assert client.get("/cards/board/ghost/quality").status_code == 404


def test_the_tracked_figures_of_a_board_are_served_with_its_trend(client, world):
    world.define("auto", AUTO + '[targets.usual]\ncoverage = { side = "both", low = 80, high = 95 }\ndebts = { side = "high" }\n')
    assert client.get("/cards/board/auto/quality").json()["usual"] == [
        {
            "name": "coverage",
            "side": "both",
            "low": 80,
            "high": 95,
            "suite": "",
            "range": {"low": 80, "high": 95, "n": 0, "need": 8},
            "points": [],
        },
        {
            "name": "debts",
            "side": "high",
            "low": None,
            "high": None,
            "suite": "",
            "range": {"low": None, "high": None, "n": 0, "need": 8},
            "points": [],
        },
    ]


def test_the_cards_awaiting_the_director_are_listed_across_boards(client, world, tmp_path):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    assert client.get("/cards/awaiting").json() == {"cards": [], "boards": {}, "answered": []}
    f = tmp_path / "demo.gif"
    f.write_bytes(b"GIF89a")
    world.cards.deposit("1", "demo", [f])
    waits = client.get("/cards/awaiting").json()["cards"]
    assert [(a["card"]["id"], a["card"]["board"], a["word"], a["late"]) for a in waits] == [(1, "auto", "awaits", False)] and waits[0][
        "since"
    ]
    tally = {"board": "auto", "total": 1, "asks": 0, "awaits": 1, "failed": 0, "verdict": 1}
    assert client.get("/cards/awaiting").json()["boards"] == {"auto": tally}
    assert client.get("/cards/awaiting", params={"board": "auto"}).json()["boards"] == {"auto": tally}  # one board's, the same figure
    assert client.get("/cards/awaiting", params={"board": "ailleurs"}).json() == {"cards": [], "boards": {}, "answered": []}


def test_the_cards_of_every_board_are_counted_by_state(client, world):
    world.add_board("self", "todo", "draft")
    assert client.get("/cards/counts").json() == {"boards": {}, "awaiting": {}}
    client.post("/cards", json={"title": "Un", "board": "self"})
    client.post("/cards", json={"title": "Deux", "board": "self"})
    assert client.get("/cards/counts").json() == {"boards": {"self": {"todo": 2}}, "awaiting": {}}


def test_the_handler_the_journal_and_the_relaunch_are_told_as_the_director(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    assert client.post("/cards/1/handler", json={"text": "Merci."}).json()["name"] == "card-1"
    written = client.post("/cards/1/journal", json={"kind": "answer", "text": "Une seule."}).json()
    assert (written["entry"]["kind"], written["entry"]["actor"]) == ("answer", "director")
    assert client.post("/cards/1/relaunch").json()["name"] == "card-1"
    assert {m.sender for m in world.sessions.get("card-1").messages} == {"director"}


def test_the_former_route_to_the_handler_is_gone_and_leaves_no_session_behind(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    assert client.post("/cards/1/orchestrator", json={"text": "Merci."}).status_code in (404, 405)  # no alias (ADR 0073)
    assert client.post("/cards/1/handler", json={"text": "Merci."}).status_code == 200


def test_a_line_that_waits_is_answered_by_naming_it_as_the_director(client, world):
    world.define("auto", AUTO.replace('label = "Réponse"\nby = "director"', 'label = "Réponse"\nby = "director"\nanswers = "question"'))
    client.post("/cards", json={"title": "T", "board": "auto"})
    handler = world.cards.get("1").handler
    assert handler is not None
    asked = world.cards.write("1", Write(kind="question", text="Une page ?"), Caller("session", handler.id)).entry
    d = client.get("/cards/1").json()
    [waiting] = d["waiting"]
    assert (waiting["id"], waiting["kind"], waiting["text"], waiting["by"]) == (asked.id, "question", "Une page ?", "director")
    assert [k["id"] for k in waiting["answerable"]] == ["answer"] and d["activity"]["word"] == "asks"
    assert client.get("/cards/board/auto").json()["columns"][0]["states"][0]["cards"][0]["activity"]["word"] == "asks"
    post = lambda **body: client.post("/cards/1/journal", json={"kind": "answer", "text": "Une seule.", **body})  # noqa: E731
    assert post().status_code == 422  # it names no line
    assert post(to=-1).status_code == 422  # not a place
    assert post(to=d["journal"][0]["id"]).status_code == 422  # a line (its first), but not a question
    assert post(to=99).status_code == 404  # no such line
    answered = post(to=asked.id)
    assert answered.status_code == 200 and (answered.json()["entry"]["to"], answered.json()["entry"]["actor"]) == (asked.id, "director")
    assert post(to=asked.id).status_code == 409  # one answer to a line
    assert client.get("/cards/1").json()["waiting"] == [] and client.get("/cards/1").json()["activity"]["word"] == "running"


def test_a_decision_and_an_answer_are_taken_as_the_director(client, world, tmp_path):
    world.define("auto", AUTO + '[[types.artifacts]]\nid = "questions"\nform = "questionnaire"\n')
    client.post("/cards", json={"title": "T", "board": "auto"})
    f = tmp_path / "demo.gif"
    f.write_bytes(b"GIF89a")
    q = tmp_path / "q.toml"
    q.write_text(QUESTIONS)
    deposit, questions = world.cards.deposit("1", "demo", [f])[0], world.cards.deposit("1", "questions", [q])[0]
    d = client.get("/cards/1").json()
    assert d["seen"] == d["journal"][-1]["id"] and 0 < d["gate"] <= d["seen"]  # what the page reads, to decide on it
    body = {"decision": "validation", "option": "ok"}
    assert client.post("/cards/1/decisions", json=body).status_code == 422  # no seen: a decision is taken on a reading
    decided = client.post("/cards/1/decisions", json={**body, "seen": d["seen"]}).json()
    assert decided["taken"]["actor"] == "director" and decided["taken"]["green"] is True
    late = client.post("/cards/1/decisions", json={**body, "seen": d["seen"]})  # the same reading again: a line passed since
    assert late.status_code == 409 and late.json()["code"] == "STALE"
    answered = client.post("/cards/1/answers", json={"artifact": questions.id, "question": "tri", "option": "c"})
    assert answered.status_code == 200 and answered.json()["text"] == "Quel tri ? : Création"
    assert deposit.id != questions.id


@pytest.mark.proves("349:C7")
def test_a_decision_carries_its_comments_and_writes_them_before_it(client, world, tmp_path):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    f = tmp_path / "demo.gif"
    f.write_bytes(b"GIF89a")
    shown = world.cards.deposit("1", "demo", [f])[0]
    seen = client.get("/cards/1").json()["seen"]
    body = {"decision": "validation", "option": "fix", "note": "À reprendre.", "seen": seen}
    comments = [{"artifact": shown.id, "text": "Trop bas."}]
    too_many = client.post("/cards/1/decisions", json={**body, "comments": comments * 101})
    assert too_many.status_code == 422 and too_many.json()["code"] == "COMMENT"
    decided = client.post("/cards/1/decisions", json={**body, "comments": comments})
    assert decided.status_code == 200 and decided.json()["taken"]["note"] == "À reprendre.\n- demo.gif : « Trop bas. »"
    kinds = [e["kind"] for e in client.get("/cards/1").json()["journal"]]
    assert kinds[-2:] == ["comment", "decision"]


def test_answers_come_in_a_batch_or_free_all_or_none(client, world, tmp_path):
    world.define("auto", AUTO + '[[types.artifacts]]\nid = "questions"\nform = "questionnaire"\n')
    client.post("/cards", json={"title": "T", "board": "auto"})
    q = tmp_path / "q.toml"
    q.write_text(QUESTIONS)
    asked = world.cards.deposit("1", "questions", [q])[0]
    free = client.post("/cards/1/answers", json={"artifact": asked.id, "question": "tri", "note": "Autre tri."})
    assert free.status_code == 200 and free.json()["text"] == "Quel tri ? : Autre tri." and free.json()["count"] == 1
    mine = {"artifact": asked.id, "question": "tri", "option": "c"}
    sent = client.post("/cards/1/answers", json=[mine, {"artifact": asked.id, "question": "tri", "note": "Finalement."}])
    assert sent.status_code == 200 and sent.json()["count"] == 2 and sent.json()["text"].count("\n") == 1
    assert client.post("/cards/1/answers", json=[mine, {**mine, "option": "z"}]).status_code == 422  # one is wrong: none is written
    assert client.post("/cards/1/answers", json=[]).status_code == 422
    assert len([e for e in client.get("/cards/1").json()["journal"] if e["kind"] == "reply"]) == 3
    closed = client.post("/cards/1/answers", json={"answers": [mine], "closing": "Voilà."})
    assert closed.status_code == 200 and closed.json()["count"] == 1
    assert [e["text"] for e in client.get("/cards/1").json()["journal"] if e["kind"] == "closing"] == ["Voilà."]
    assert client.post("/cards/1/answers", json={"answers": []}).status_code == 422


def test_a_send_carries_its_files_in_base64_and_the_journal_serves_them(client, world, tmp_path):
    world.define("auto", AUTO + '[[types.artifacts]]\nid = "questions"\nform = "questionnaire"\n')
    client.post("/cards", json={"title": "T", "board": "auto"})
    q = tmp_path / "q.toml"
    q.write_text(QUESTIONS)
    asked = world.cards.deposit("1", "questions", [q])[0]
    mine = {"artifact": asked.id, "question": "tri", "option": "c"}
    sent = client.post("/cards/1/answers", json={"answers": [mine], "files": [{"name": "photo.png", "data": "iVBORw0K"}]})
    assert sent.status_code == 200
    [closing] = [e for e in client.get("/journal", params={"scope": "card:1"}).json()["lines"] if e["kind"] == "closing"]
    [f] = closing["files"]
    served = client.get(f"/cards/1/files/{f['name']}")
    assert served.status_code == 200 and served.content == b"\x89PNG\r\n"  # the bytes it was sent
    bad = client.post("/cards/1/answers", json={"answers": [mine], "files": [{"name": "x", "data": ""}]})
    assert bad.status_code == 422 and bad.json()["code"] == "FILES"


def test_an_artifact_is_served_inline_with_its_type_and_a_missing_one_is_404(client, world, tmp_path):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    f = tmp_path / "demo.gif"
    f.write_bytes(b"GIF89a")
    a = world.cards.deposit("1", "demo", [f])[0]
    got = client.get(f"/cards/1/artifacts/{a.id}")
    assert got.status_code == 200 and got.content == b"GIF89a" and got.headers["content-type"] == "image/gif"
    assert got.headers["content-disposition"].startswith("inline")
    assert client.get("/cards/1/artifacts/99").status_code == 404


def test_a_video_is_served_inline_and_can_be_sought(client, world, tmp_path):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    f = tmp_path / "parcours.mp4"
    f.write_bytes(b"0123456789")
    a = world.cards.deposit("1", "demo", [f])[0]
    whole = client.get(f"/cards/1/artifacts/{a.id}")
    assert whole.status_code == 200 and whole.headers["content-type"] == "video/mp4" and whole.headers["accept-ranges"] == "bytes"
    part = client.get(f"/cards/1/artifacts/{a.id}", headers={"Range": "bytes=2-5"})
    assert part.status_code == 206 and part.content == b"2345"


def test_an_artifact_is_never_served_with_the_right_to_run_a_script(client, world, tmp_path):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    for name in ("page.html", "image.svg"):
        f = tmp_path / name
        f.write_text("<script>document.cookie</script>")
        a = world.cards.deposit("1", "demo", [f])[0]
        got = client.get(f"/cards/1/artifacts/{a.id}")
        policy = got.headers["content-security-policy"]
        assert "sandbox" in policy.split("; ") and "allow-scripts" not in policy and "allow-same-origin" not in policy
        assert got.headers["x-content-type-options"] == "nosniff"


def test_a_prototype_runs_scripts_but_in_an_opaque_origin(client, world, tmp_path):
    world.define("auto", AUTO + '[[types.artifacts]]\nid = "maquette"\nform = "prototype"\n')
    client.post("/cards", json={"title": "T", "board": "auto"})
    page, other = tmp_path / "p.html", tmp_path / "o.html"
    page.write_text("<script>1</script>")
    other.write_text("<script>1</script>")
    proto = client.get(f"/cards/1/artifacts/{world.cards.deposit('1', 'maquette', [page])[0].id}")
    plain = client.get(f"/cards/1/artifacts/{world.cards.deposit('1', 'demo', [other])[0].id}")
    policy = proto.headers["content-security-policy"]
    assert policy.split("; ")[0] == "sandbox allow-scripts" and "allow-same-origin" not in policy and "connect-src 'none'" in policy
    assert "default-src 'none'" in policy and proto.headers["x-content-type-options"] == "nosniff"
    assert "allow-scripts" not in plain.headers["content-security-policy"]  # another form still runs nothing


def test_the_links_of_a_card_are_read_on_demand_and_the_card_read_by_the_console_carries_no_state(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    url = "https://github.com/acme/produit/pull/12"
    a = world.cards.deposit("1", "pr", url=url, title="Le tableau")[0]
    world.on_pulls[url] = Pull("open", "Le tableau")
    assert client.get("/cards/1/links").json() == {"links": [{"id": a.id, "kind": "pull", "state": "open", "title": "Le tableau"}]}
    assert world.fresh_asked == []
    client.get("/cards/1/links", params={"fresh": 1})
    assert world.fresh_asked == [url]
    assert client.get("/cards/1").json()["artifacts"][-1]["url"] == url and "state" not in client.get("/cards/1").json()["artifacts"][-1]
    assert client.get(f"/cards/1/artifacts/{a.id}").status_code == 404  # a link is no file
    assert client.get("/cards/9/links").status_code == 404


def test_each_kind_of_refusal_has_its_status_and_its_code(client, world):
    world.add_board("self", "todo", "draft")
    client.post("/cards", json={"title": "T", "board": "self"})
    assert client.get("/cards/7").status_code == 404 and client.get("/cards/abc").status_code == 404  # not found
    assert client.post("/cards/7/archive").status_code == 404 and client.post("/cards/9/relaunch").status_code == 404
    assert client.post("/cards/1/answers", json={"artifact": 99, "question": "q", "option": "a"}).status_code == 404
    assert client.post("/cards", json={"title": ""}).status_code == 422
    assert client.post("/cards/1/handler", json={"text": " "}).json()["code"] == "TEXT"
    client.post("/cards/1/archive")
    refused = client.post("/cards/1/type", json={"to": "card"})
    assert refused.status_code == 409 and refused.json()["detail"]


ISSUES = '[board]\nname = "P"\n[[states]]\nid = "todo"\n[[types]]\nid = "card"\n'


def test_a_group_whose_repository_left_the_file_is_a_conflict_when_read(client, world):
    world.define(
        "p",
        ISSUES
        + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n[[repositories]]\nid = "api"\nrepository = "acme/api"\n',
    )
    assert client.put("/boards/p/groups", json={"id": "back", "repository": "api"}).status_code == 200
    world.define("p", ISSUES + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n')
    r = client.get("/cards/board/p/issues", params={"group": "back"})
    assert r.status_code == 409 and r.json()["code"] == "REPOSITORY"
    assert client.put("/boards/p/groups", json={"id": "x", "repository": "web"}).status_code == 422  # setting one it lacks: malformed


def test_a_groups_issues_are_read_and_one_arms_a_card(client, world):
    world.define("p", ISSUES)
    assert client.put("/boards/p/groups", json={"id": "backlog", "label": "À cadrer"}).json()["groups"][0]["assignee"] == "@me"
    world.on_github["acme/produit"] = [
        Issue(12, "Le tableau", "https://github.com/acme/produit/issues/12", "Une page.", projects=(IssueProject("Roadmap", "Todo"),))
    ]
    found = client.get("/cards/board/p/issues").json()
    assert (found["repository"], found["group"]["criteria"]) == ("acme/produit", "ouvertes · assignées à vous (@me)")
    assert [(x["issue"]["ref"], x["card"]) for x in found["issues"]] == [("acme/produit#12", None)]
    assert (found["statuses"], found["issues"][0]["issue"]["projects"]) == (["Todo"], [{"project": "Roadmap", "status": "Todo"}])
    assert world.fresh_asked == []
    client.get("/cards/board/p/issues", params={"fresh": 1})
    assert world.fresh_asked == ["acme/produit"]
    r = client.post("/cards/arm", json={"board": "p", "issue": 12})
    assert r.status_code == 201 and (r.json()["title"], r.json()["brief"], r.json()["issue"]) == (
        "Le tableau",
        "Une page.",
        "acme/produit#12",
    )
    assert r.json()["issue_url"] == "https://github.com/acme/produit/issues/12"
    assert client.get("/cards/board/p/issues", params={"group": "backlog"}).json()["issues"][0]["card"] == 1
    assert client.post("/cards/arm", json={"board": "p", "issue": 12}).status_code == 409  # it has its card
    assert client.post("/cards/arm", json={"board": "p", "issue": 99}).status_code == 409  # not in the group
    assert client.post("/cards/arm", json={"board": "p", "issue": 0}).status_code == 422
    assert client.get("/cards/board/p/issues", params={"group": "nope"}).status_code == 422
    assert client.get("/cards/board/zz/issues").status_code == 404
    world.github_down = "gh auth login"
    assert client.get("/cards/board/p/issues").status_code == 409


def test_a_cards_type_changes_through_its_route_and_is_refused_what_its_board_does_not_allow(client, world):
    world.define(
        "flux",
        '[board]\nname = "F"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nend = "success"\n'
        '[[types]]\nid = "a"\n[[types]]\nid = "b"\nstates = ["done"]\n',
    )
    made = client.post("/cards", json={"title": "T", "board": "flux"}).json()
    detail = client.get(f"/cards/{made['id']}").json()
    assert (detail["outcome"], detail["stray"], [(t["type"], bool(t["refused"])) for t in detail["retypes"]]) == ("", False, [("b", True)])
    refused = client.post(f"/cards/{made['id']}/type", json={"to": "b"})
    assert refused.status_code == 409 and refused.json()["code"] == "PATH"
    world.cards.set(str(made["id"]), Change.to_state("done"))
    assert client.post(f"/cards/{made['id']}/type", json={"to": "b"}).json()["type"] == "b"
    assert client.get(f"/cards/{made['id']}").json()["outcome"] == "success"


def test_a_line_comment_and_the_source_it_counts_on(client, world, tmp_path):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    f = tmp_path / "notes.md"
    f.write_text("un\ndeux\n")
    n = world.cards.deposit("1", "demo", [f])[0].id
    assert client.get(f"/cards/1/artifacts/{n}/source").json() == {"lines": ["un", "deux"], "revision": None}
    assert client.get("/cards/1/artifacts/99/source").status_code == 404
    whole = client.post("/cards/1/comments", json={"artifact": n, "line": 0, "text": "Dans l'ensemble."})
    assert whole.status_code == 200 and whole.json()["count"] == 1
    assert client.post("/cards/1/comments", json={"artifact": n, "mark": "conform"}).status_code == 422  # a mark is a capture's
    ok = client.post("/cards/1/comments", json={"artifact": n, "line": 2, "text": "Pourquoi ?"})
    assert ok.status_code == 200 and "ligne 2" in ok.json()["text"]
    [demo] = [a for a in client.get("/cards/1").json()["artifacts"] if a["id"] == n]
    assert [(c["line"], c["anchor"], c["text"]) for c in demo["comments"]] == [
        (0, "", "Dans l'ensemble."),
        (2, "deux", "Pourquoi ?"),
    ]
    past = client.post("/cards/1/comments", json={"artifact": n, "line": 3, "text": "x"})
    assert (past.status_code, past.json()["code"]) == (422, "COMMENT_LINE")
    assert client.post("/cards/1/comments", json={"artifact": n, "line": -1, "text": "x"}).status_code == 422
    span = client.post("/cards/1/comments", json={"artifact": n, "line": 1, "end_line": 2, "text": "Les deux"})
    assert span.status_code == 200 and "lignes 1-2" in span.json()["text"]
    assert client.post("/cards/1/comments", json={"artifact": n, "line": 1, "end_line": 0, "text": "x"}).status_code == 422
    marked = client.post("/cards/1/comments", json={"artifact": n, "line": 2, "mark": "adjust"})
    assert marked.status_code == 200 and "invalidée" in marked.json()["text"]


def test_a_card_is_renamed_through_its_route_and_refused_when_invalid_unknown_or_archived(client, world):
    world.add_board("self", "todo", "draft")
    client.post("/cards", json={"title": "Idée", "board": "self"})
    got = client.post("/cards/1/title", json={"title": "Un titre précis"})
    assert got.status_code == 200 and got.json()["title"] == "Un titre précis"
    assert [(x["kind"], x["actor"]) for x in client.get("/cards/1").json()["journal"]][-1] == ("renamed", "director")
    assert client.post("/cards/1/title", json={"title": ""}).status_code == 422
    assert client.post("/cards/1/title", json={"title": "x" * 121}).status_code == 422
    assert client.post("/cards/9/title", json={"title": "Autre"}).status_code == 404
    client.post("/cards/1/archive")
    assert client.post("/cards/1/title", json={"title": "Autre"}).status_code == 409


def test_a_card_takes_its_theme_through_its_route_even_archived_and_the_views_carry_it(client, world):
    world.add_board("self", "todo", "draft")
    client.post("/cards", json={"title": "Idée", "board": "self"})
    got = client.post("/cards/1/theme", json={"to": "La conversation"})
    assert got.status_code == 200 and got.json()["theme"] == "La conversation"
    assert client.get("/cards/1").json()["card"]["theme"] == "La conversation"
    assert client.post("/cards/1/theme", json={"to": "x" * 41}).status_code == 422
    assert client.post("/cards/9/theme", json={"to": "Autre"}).status_code == 404
    client.post("/cards/1/archive")
    assert client.post("/cards/1/theme", json={"to": "Le quota"}).json()["theme"] == "Le quota"
    assert client.post("/cards/1/theme", json={"to": ""}).json()["theme"] == ""


def test_a_comment_on_a_capture_is_written_as_the_director_and_a_missing_capture_is_404(client, world, tmp_path):
    world.define(
        "auto",
        AUTO.replace(
            '[[types.artifacts]]\nid = "demo"', '[[types.artifacts]]\nid = "screens"\nform = "captures"\n[[types.artifacts]]\nid = "demo"'
        ),
    )
    client.post("/cards", json={"title": "T", "board": "auto"})
    plan, png = tmp_path / "plan.toml", tmp_path / "a.png"
    head = "abc1234"  # the commit the manifest declares
    plan.write_text(f"commit = '{head}'\n[[shots]]\nfile = 'a.png'\nkey = 'home'\ndescription = 'Accueil'\nside = 'before'\nref = 'v5'\n")
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    [shot] = world.cards.deposit("1", "screens", [plan, png])
    ok = client.post("/cards/1/comments", json={"artifact": shot.id, "text": "Le bandeau déborde."})
    assert ok.status_code == 200 and ok.json()["text"].endswith("« Le bandeau déborde. »")
    [screens] = [t for g in client.get("/cards/1").json()["groups"] for t in g["types"] if t["type"] == "screens"]
    [version] = screens["versions"]
    assert version["commit"] == head
    [proof] = version["proofs"]
    assert (proof["key"], proof["before"]["ref"], proof["before"]["comments"][0]["actor"], proof["after"]) == (
        "home",
        "v5",
        "director",
        None,
    )
    assert client.post("/cards/1/comments", json={"artifact": 99, "text": "x"}).status_code == 404
    batch = client.post("/cards/1/comments", json=[{"artifact": shot.id, "mark": "conform"}, {"artifact": shot.id, "text": "Vu"}])
    assert batch.status_code == 200 and batch.json()["count"] == 2
    assert (
        client.post("/cards/1/comments", json=[{"artifact": shot.id, "mark": "conform"}, {"artifact": 99, "text": "x"}]).status_code == 404
    )
    assert client.post("/cards/1/comments", json=[{"artifact": shot.id}]).status_code == 422  # neither a text nor a mark
    old = client.post("/cards/1/comments", json={"artifact": shot.id, "validated": True})
    assert old.status_code == 422 and "mark" in old.text  # the old key points to its replacement
    assert client.post("/cards/1/comments", json={"artifact": shot.id, "mark": "foo"}).status_code == 422
    [version] = next(t for g in client.get("/cards/1").json()["groups"] for t in g["types"] if t["type"] == "screens")["versions"]
    assert (
        (version["conform"], version["adjust"]) == (1, 0)
        and version["proofs"][0]["mark"] == "conform"
        and len(version["proofs"][0]["before"]["comments"]) == 3
    )


def test_a_card_without_a_branch_has_an_empty_diff_whatever_its_sessions_edited(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    world.agent.edit(world.sessions.get("card-1").runs[-1].id, "/w/a.py", "x\n", "y\n")
    body = client.get("/cards/1/diff").json()
    assert {k: body[k] for k in ("card", "branch", "files")} == {"card": 1, "branch": "", "files": []}
    assert client.get("/cards/9/diff").status_code == 404


def test_the_diff_answers_a_source_per_repository_with_what_is_missing(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    [source] = client.get("/cards/1/diff").json()["sources"]
    assert source["head"] == "card-1" and source["base"] == "origin/HEAD" and source["source"] == "default"
    assert source["missing"] in ("clone", "head", "base") and source["missing_from"] in ("", "default")
    assert set(source) >= {"repository", "repository_name", "clone", "looked", "files", "added", "removed"}
    assert (source["repository"], source["repository_name"]) == ("product", "acme/produit")


def test_a_sessions_home_is_its_card_and_board(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    h = client.get("/cards/home", params={"session": "card-1"}).json()
    assert (h["card"], h["card_title"], h["board"]) == (1, "T", "auto")
    assert client.get("/cards/home", params={"session": "nope"}).status_code == 404


def test_a_cards_timeline_is_read_apart(client, world):
    world.add_board("self", "todo", "draft")
    client.post("/cards", json={"title": "Le tableau", "board": "self"})
    world.cards.set("1", Change.to_state("draft"))
    t = client.get("/cards/1/timeline").json()
    assert (t["card"], t["live"], [p["state"] for p in t["phases"]]) == (1, True, ["todo", "draft"])
    assert t["total_s"] == sum(t["split"].values()) and t["phases"][1]["open"]
    assert client.get("/cards/9/timeline").status_code == 404


def test_a_cards_cost_is_read_apart_and_splits_three_ways(client, world):
    world.add_board("self", "todo", "draft")
    client.post("/cards", json={"title": "Le tableau", "board": "self"})
    world.sessions.tell(Tell(name="aide", text="Lis.", start=Start(owner="card:1")))
    world.agent.finish(world.sessions.get("aide").runs[0].id, cost=0.5)
    world.sessions.sweep()
    c = client.get("/cards/1/cost").json()
    assert (c["card"], c["total_usd"], [(p["part"], p["cost_usd"]) for p in c["parts"]]) == (1, 0.5, [("direct", 0.5)])
    assert (
        sum(m["cost_usd"] for m in c["models"])
        == sum(f["cost_usd"] for f in c["families"])
        == sum(p["cost_usd"] for p in c["phases"])
        == 0.5
    )
    assert client.get("/cards/9/cost").status_code == 404


def test_a_cards_tree_is_its_handlers_family_with_its_delegations(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    key = world.assignments.owned_by(["card:1"])["card:1"].assignments[0].key
    world.assignments.tell(AssignmentTell(name="relecture", text="Lis.", birth=Birth(role="reviewer", owner=key)))
    t = client.get("/cards/1/tree").json()
    assert [(s["name"], s["depth"]) for s in t["sessions"]] == [("card-1", 0), ("relecture", 1)]
    assert t["sessions"][1]["link"] == 0 and t["links"][0]["session"] == t["sessions"][1]["id"]
    world.add_board("plain", "todo")
    client.post("/cards", json={"title": "U", "board": "plain"})
    assert client.get("/cards/2/tree").status_code == 404 and client.get("/cards/9/tree").status_code == 404


def test_a_card_says_its_agents_at_work_on_its_page_and_on_its_board(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    key = world.assignments.owned_by(["card:1"])["card:1"].assignments[0].key
    world.assignments.tell(AssignmentTell(name="relecture", text="Lis.", birth=Birth(role="reviewer", owner=key)))
    mine = world.sessions.get("relecture").session.id
    expected = [{"agent": "reviewer", "agent_name": "reviewer", "session": mine}]
    assert client.get("/cards/1").json()["activity"]["at_work"] == expected
    tiles = [p for col in client.get("/cards/board/auto").json()["columns"] for s in col["states"] for p in s["cards"]]
    assert [p["activity"]["at_work"] for p in tiles if p["card"]["id"] == 1] == [expected]


def test_a_demand_is_asked_as_the_director_at_creation_alone_or_with_a_decision(client, world, tmp_path):
    world.define("auto", AUTO)
    born = client.post("/cards", json={"title": "T", "board": "auto", "ask": {"required": ["demo"], "optional": ["pr"]}})
    assert born.status_code == 201
    asked = client.post("/cards/1/demand", json={"to": "delivered", "required": ["demo"]})
    assert asked.status_code == 200 and asked.json()["entry"]["kind"] == "demand" and asked.json()["entry"]["actor"] == "director"
    demands = client.get("/cards/1").json()["demands"]
    assert [(x["state"], x["type"], x["required"], x["missing"]) for x in demands] == [("delivered", "demo", True, True)]
    f = tmp_path / "demo.gif"
    f.write_bytes(b"GIF89a")
    world.cards.deposit("1", "demo", [f])
    body = {"decision": "validation", "option": "ok", "ask": {"optional": ["pr"]}, "seen": client.get("/cards/1").json()["seen"]}
    assert client.post("/cards/1/decisions", json=body).json()["taken"]["green"] is True
    assert [(x["type"], x["required"]) for x in client.get("/cards/1").json()["demands"]] == [("pr", False)]


def test_a_demand_refused_is_404_422_or_409(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    assert client.post("/cards/9/demand", json={"required": ["demo"]}).status_code == 404
    assert client.post("/cards/1/demand", json={"required": ["plan"]}).status_code == 422  # a type the card does not carry
    assert client.post("/cards/1/demand", json={}).status_code == 422  # nothing asked
    assert client.post("/cards/1/demand", json={"to": "review", "required": ["demo"]}).status_code == 422  # not ahead
    assert client.post("/cards", json={"title": "U", "board": "auto", "ask": {"required": ["plan"]}}).status_code == 422
    client.post("/cards/1/archive")
    assert client.post("/cards/1/demand", json={"required": ["demo"]}).status_code == 409


def test_a_review_is_one_route_for_one_comment_or_a_list_and_the_diff_shows_them(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    card_branch(world, "1")
    one = client.post("/cards/1/review", json={"path": "a.py", "line": 2, "text": "Pourquoi ?"})
    assert one.status_code == 200 and one.json()["count"] == 1
    both = client.post(
        "/cards/1/review", json=[{"path": "a.py", "line": 2, "side": "old", "text": "Avant"}, {"path": "b.py", "line": 1, "text": "Ok"}]
    )
    assert both.json()["count"] == 2
    [a, b] = client.get("/cards/1/diff").json()["files"]
    assert [(c["line"], c["side"], c["text"], c["actor"], c["outdated"]) for c in a["comments"]] == [
        (2, "new", "Pourquoi ?", "director", False),
        (2, "old", "Avant", "director", False),
    ]
    assert [c["text"] for c in b["comments"]] == ["Ok"]
    assert (
        client.post("/cards/1/review", json=[{"path": "a.py", "line": 2, "text": "x"}, {"path": "zz", "line": 1, "text": "x"}]).status_code
        == 422
    )
    assert client.post("/cards/1/review", json={"path": "a.py", "line": 99, "text": "x"}).status_code == 422
    assert client.post("/cards/1/review", json=[]).status_code == 422
    assert client.post("/cards/1/review", json={"path": "a.py", "line": -1, "text": "x"}).status_code == 422
    assert client.post("/cards/9/review", json={"path": "a.py", "line": 2, "text": "x"}).status_code == 404
    assert len([e for e in client.get("/cards/1").json()["journal"] if e["kind"] == "comment"]) == 3


@pytest.mark.proves("332:C3")
def test_a_review_without_a_line_comments_the_whole_file_and_the_diff_carries_it_with_line_0(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    card_branch(world, "1")
    r = client.post("/cards/1/review", json={"path": "a.py", "text": "Tout le fichier"})
    assert r.status_code == 200 and r.json()["count"] == 1
    client.post("/cards/1/review", json={"path": "a.py", "line": 2, "text": "Une ligne"})
    [a, _] = client.get("/cards/1/diff").json()["files"]
    assert [(c["line"], c["end_line"], c["side"], c["anchor"], c["outdated"]) for c in a["comments"]] == [
        (0, 0, "new", "", False),
        (2, 2, "new", "deux", False),
    ]
    assert client.post("/cards/1/review", json={"path": "a.py", "side": "old", "text": "x"}).status_code == 422


def test_a_review_range_is_posted_with_end_line_and_the_diff_carries_it(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    repo = card_branch(world, "1")
    (repo / "a.py").write_text("one\ndeux\ntrois\nquatre\n")
    git(repo, "commit", "-qam", "more")
    r = client.post("/cards/1/review", json={"path": "a.py", "line": 2, "end_line": 4, "text": "Ces trois"})
    assert r.status_code == 200 and r.json()["count"] == 1
    client.post("/cards/1/review", json={"path": "a.py", "line": 1, "text": "Une"})
    [a, _] = client.get("/cards/1/diff").json()["files"]
    assert [(c["line"], c["end_line"], c["anchor"]) for c in a["comments"]] == [(2, 4, "deux\ntrois\nquatre"), (1, 1, "one")]
    assert client.post("/cards/1/review", json={"path": "a.py", "line": 2, "end_line": 9, "text": "x"}).status_code == 422
    assert client.post("/cards/1/review", json={"path": "a.py", "line": 2, "end_line": 0, "text": "x"}).status_code == 422


def test_a_finished_card_s_recap_is_served_apart_from_the_card_null_when_it_has_none(client, world):
    world.define(
        "recaps", '[board]\nname = "R"\n[[states]]\nid = "build"\n[[states]]\nid = "done"\nend = "success"\n[[types]]\nid = "work"\n'
    )
    n = str(world.cards.create(NewCard(title="Une carte", board="recaps")).id)
    assert client.get(f"/cards/{n}/recap").json() is None and client.get(f"/cards/{n}").json()["recapped_at"] == ""
    world.cards.set(n, Change.to_state("done"))
    world.cards.recap(n, "Ce qui a été fait.")
    got = client.get(f"/cards/{n}/recap").json()
    assert got["text"].startswith("Ce qui a été fait.") and "## Chiffres" in got["text"] and got["by"] == "director"
    assert client.get(f"/cards/{n}").json()["recapped_at"] == got["at"]
    assert client.get("/cards/99/recap").status_code == 404


def test_a_finished_card_is_pruned_once_it_has_a_recap_and_the_route_says_what_left(client, world):
    world.define(
        "prunes", '[board]\nname = "P"\n[[states]]\nid = "build"\n[[states]]\nid = "done"\nend = "success"\n[[types]]\nid = "work"\n'
    )
    n = str(world.cards.create(NewCard(title="Une carte", board="prunes")).id)
    world.cards.set(n, Change.to_state("done"))
    assert client.post(f"/cards/{n}/prune").status_code == 409  # no recap
    world.cards.recap(n, "Fait.")
    assert client.post(f"/cards/{n}/prune").json() == {"card": int(n), "dropped": [], "kept": []}
    assert client.post("/cards/99/prune").status_code == 404


def test_the_card_view_says_who_made_each_artifact(client, world, tmp_path):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    f = tmp_path / "demo.gif"
    f.write_bytes(b"GIF89a")
    world.cards.deposit("1", "demo", [f])
    shelf = next(t for g in client.get("/cards/1").json()["groups"] for t in g["types"] if t["type"] == "demo")
    assert [(a["actor"], a["actor_kind"]) for v in shelf["versions"] for a in v["deposits"]] == [("director", "director")]


def test_a_card_is_put_aside_and_resumed_as_the_director(client, world):
    world.add_board("self", "todo")
    client.post("/cards", json={"title": "Le tableau", "board": "self"})
    assert client.post("/cards/1/pause", json={"reason": "le temps de réfléchir"}).status_code == 200
    activity = client.get("/cards/1").json()["activity"]
    assert (activity["word"], activity["paused_reason"]) == ("paused", "le temps de réfléchir") and activity["paused_since"]
    assert client.post("/cards/1/pause").status_code == 200  # a reason is optional, a second pause changes nothing
    assert client.post("/cards/1/resume").status_code == 200
    assert client.get("/cards/1").json()["activity"]["paused_since"] == ""
    assert [x["kind"] for x in client.get("/cards/1").json()["journal"][-2:]] == ["paused", "resumed"]


def test_pausing_a_card_unknown_or_archived_answers_404_and_409(client, world):
    world.add_board("self", "todo")
    assert client.post("/cards/9/pause").status_code == 404 and client.post("/cards/9/resume").status_code == 404
    client.post("/cards", json={"title": "Le tableau", "board": "self"})
    client.post("/cards/1/archive")
    assert client.post("/cards/1/pause").status_code == 409 and client.post("/cards/1/resume").status_code == 409


def test_the_director_talks_to_an_agent_with_the_card_in_its_context(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "reviewer.toml").write_text('instructions = "Tu relis."\n')
    r = client.post("/cards/1/agents/reviewer/conversations", json={"text": "Alors ?"})
    assert (r.status_code, r.json()["outcome"]) == (201, "started")
    [talk] = world.assignments.agent("reviewer").conversations
    assert "debussy card show --id 1" in world.sessions.get(talk.current.id).messages[0].body
    assert client.post("/cards/9/agents/reviewer/conversations", json={"text": "x"}).status_code == 404
    files = {"files": [{"name": "n.txt", "data": "bm90ZXM="}]}  # base64, files alone make a message
    assert client.post("/cards/1/agents/reviewer/conversations", json=files).status_code == 201
    assert (
        world.sessions.attachment(talk.current.id, world.sessions.get(talk.current.id).messages[-1].files[0].name).read_bytes() == b"notes"
    )


def test_the_cards_of_an_agent_are_read_by_both_routes_and_a_list_without_a_board_refuses(client, world):
    world.define("ms", '[board]\nname = "ms"\n[[types]]\nid = "work"\nhandler = "bach"\n[[states]]\nid = "build"\n')
    n = client.post("/cards", json={"title": "Une", "board": "ms"}).json()["id"]
    client.post("/cards", json={"title": "Deux", "board": "ms"})
    own = client.get("/cards", params={"board": "ms", "agent": "bach", "limit": 1}).json()
    assert own["total"] == 2 and len(own["cards"]) == 1
    assert client.get("/cards", params={"board": "ms", "agent": "ravel"}).json()["total"] == 0
    assert client.get("/cards", params={"agent": "bach"}).status_code == 422
    on = client.get("/cards/board/ms", params={"agent": "bach", "query": "Une"}).json()
    assert [c["card"]["id"] for c in on["columns"][0]["states"][0]["cards"]] == [n] and on["total"] == 1
    assert client.get("/cards/board/ms", params={"agent": "ravel"}).json()["total"] == 0


def test_a_cards_relations_are_read_apart_from_the_registry_and_an_unknown_card_is_not_found(client, world):
    world.add_board("self", "todo", "draft")
    client.post("/cards", json={"title": "Le tableau", "board": "self"})
    c = client.get("/cards/1/relations")
    assert c.status_code == 200
    got = c.json()
    assert (got["card"], got["live"], [p["kind"] for p in got["parties"]]) == (1, True, ["director"])
    assert client.get("/cards/9/relations").status_code == 404


def test_a_partys_instruments_are_read_apart_and_an_unknown_card_or_party_is_not_found(client, world):
    world.add_board("self", "todo", "draft")
    client.post("/cards", json={"title": "Le tableau", "board": "self"})
    assert client.get("/cards/1/instruments").status_code == 404  # no handler on this board: no party to default to
    assert client.get("/cards/1/instruments", params={"party": "nobody"}).json()["code"] == "PARTY"
    assert client.get("/cards/9/instruments").status_code == 404


def test_a_partys_instruments_accept_the_key_of_any_of_its_missions(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "Le tableau", "board": "auto"})
    me = world.sessions.get("card-1").session.id
    key = world.assignments.owned_by(["card:1"])["card:1"].assignments[0].key
    for name in ("dev-1", "dev-2"):
        world.assignments.tell(AssignmentTell(name=name, text="Fais-le.", birth=Birth(role="developer", owner=key)), Caller("session", me))
    newer = world.assignments.get("dev-2").assignment.key
    got = client.get("/cards/1/instruments", params={"party": newer}).json()
    assert got["party_name"] == "dev-1"


DAG = """
[board]
name = "Dag"
[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "plan"
label = "Le DAG"
form = "dag"
interactive = "always"
[[states]]
id = "framing"
"""
BOX = "[[nodes.questions]]\nid = '{}'\ntext = '{}'\ncontext = 'Ce qui est demandé.'\noptions = [{{id='x', label='X'}}, {{id='y', label='Y'}}]\n"
PLAN = (
    "[[nodes]]\nid = 'a'\nlabel = 'Périmètre'\nneeds = []\n"
    + BOX.format("q1", "Quelle cible ?")
    + BOX.format("q2", "Quel délai ?")
    + "[[nodes]]\nid = 'b'\nlabel = 'Données'\nneeds = ['a']\n"
    + BOX.format("q3", "Quel stockage ?")
)


def test_a_dag_box_is_sent_by_the_gateway_a_blocked_one_answers_409_and_a_partial_one_422(client, world, tmp_path):
    world.define("dag", DAG)
    client.post("/cards", json={"title": "T", "board": "dag"})
    f = tmp_path / "plan.toml"
    f.write_text(PLAN)
    handler = world.cards.get("1").handler
    assert handler is not None
    place = world.cards.deposit("1", "plan", [f], Caller("session", handler.id))[0].id
    answer = lambda *qs: client.post("/cards/1/answers", json=[{"artifact": place, "question": q, "option": "x"} for q in qs])  # noqa: E731
    assert answer("q3").status_code == 409  # `b` needs `a`
    assert answer("q1").status_code == 422  # `a` asks two questions
    assert answer("q1", "q3").status_code == 422  # two boxes
    sent = answer("q1", "q2")
    assert sent.status_code == 200 and sent.json()["count"] == 2
    assert client.post("/cards/1/comments", json={"artifact": place, "box": "b", "text": "Et le cache ?"}).status_code == 200
    plan = next(a for a in client.get("/cards/1").json()["artifacts"] if a["type"] == "plan")
    assert {n["id"]: n["state"] for n in plan["nodes"]} == {"a": "done", "b": "ready"}
    assert plan["nodes"][1]["comments"][0]["text"] == "Et le cache ?"


def test_an_handler_is_relieved_as_the_director_and_refused_while_it_works(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    assert client.post("/cards/1/relieve", json={"reason": "x"}).status_code == 409  # at work: refused
    world.agent.finish(world.sessions.get("card-1").runs[-1].id)
    world.sessions.sweep()
    assert client.post("/cards/1/relieve", json={"reason": "une version plus claire"}).status_code == 200
    last = client.get("/cards/1").json()["journal"][-1]
    assert (last["kind"], last["text"], last["actor"]) == ("relieved", "une version plus claire", "director")


# A board whose last state waits for the sub-cards: a card cut there has a gate to be reunited at (card 418).
SPLITTABLE = '[board]\nname = "self"\n[[states]]\nid = "todo"\n[[states]]\nid = "draft"\nwhen = { children = "ended" }\n[[types]]\nid = "card"\nlabel = "Carte"\n'


def test_a_card_read_over_http_carries_its_split_and_its_parent(client, world):
    world.define("self", SPLITTABLE)
    client.post("/cards", json={"title": "Regrouper", "board": "self"})
    assert client.get("/cards/1").json()["split"] is None
    world.cards.split("1", Split(cards=[SubCard(title="Lien"), SubCard(title="Rendu")]))
    world.cards.set("3", Change.archived())
    mother, sub = client.get("/cards/1").json(), client.get("/cards/2").json()
    assert mother["card"]["parent"] == 0 and sub["card"]["parent"] == 1
    for s in (mother["split"], sub["split"]):
        assert (s["parent"], s["title"], s["done"], s["total"], s["waiting"]) == (1, "Regrouper", 0, 1, 0)
        assert [(c["id"], c["title"], c["state"], c["column"], c["outcome"], c["word"]) for c in s["cards"]] == [
            (2, "Lien", "todo", "todo", "", s["cards"][0]["word"])
        ]


def test_a_board_draws_a_split_as_groups_in_its_columns_and_says_it_in_splits(client, world):
    world.define("self", SPLITTABLE)
    for title in ("Mère", "Seule"):
        client.post("/cards", json={"title": title, "board": "self"})
    world.cards.split("1", Split(cards=[SubCard(title="A"), SubCard(title="B")]))
    world.cards.set("4", Change.to_state("draft"))
    on = client.get("/cards/board/self").json()
    (split,) = on["splits"]
    assert (split["parent"], split["title"], split["done"], split["total"], split["waiting"]) == (1, "Mère", 0, 2, 0)
    assert [x["id"] for x in split["cards"]] == [3, 4] and split["columns"] == ["todo", "draft"]
    todo, draft = on["columns"]
    assert [c["card"]["id"] for c in todo["states"][0]["cards"]] == [2] and todo["states"][0]["grouped"] == 1
    assert [(g["parent"], g["here"], [c["card"]["id"] for c in g["cards"]]) for g in todo["groups"]] == [(1, 1, [1, 3])]
    assert [(g["here"], [c["card"]["id"] for c in g["cards"]]) for g in draft["groups"]] == [(1, [4])] and draft["states"][0]["cards"] == []
    narrowed = client.get("/cards/board/self", params={"query": "B"}).json()
    assert narrowed["splits"][0]["total"] == 2 and narrowed["columns"][0]["groups"] == []


def test_counts_answer_while_the_ledger_is_held(file_world, gateway):
    import threading

    client = gateway(file_world.debussy)
    held, release = threading.Event(), threading.Event()

    def hold():
        with file_world.ledger.lock:
            held.set()
            release.wait(5)

    t = threading.Thread(target=hold)
    t.start()
    held.wait(5)
    try:
        counts = client.get("/cards/counts")
        timing = dict(part.strip().split(";dur=") for part in counts.headers["server-timing"].split(","))
        assert counts.status_code == 200 and float(timing["lock-wait"]) < 50
        threading.Timer(0.3, release.set).start()
        began = time.perf_counter()  # the witness: a take of the real lock waits for the release
        file_world.ledger.mark()
        assert time.perf_counter() - began > 0.1
    finally:
        release.set()
        t.join()


SERVED = """
[board]
name = "Serveur"
[[states]]
id = "draft"
[[types]]
id = "work"
[[types.artifacts]]
id = "app"
label = "L'application"
form = "server"
recipe = "serve"
[[recipes]]
id = "serve"
run = "python3 -m http.server {port} --bind 127.0.0.1"
[[types.artifacts]]
id = "notes"
label = "Les notes"
"""


def test_a_card_s_server_is_launched_read_and_stopped_over_http(client, world, tmp_path):
    world.define("served", SERVED)
    world.cards.create(NewCard(title="T", board="served"))
    sites = world.with_servers(tmp_path / "cards")
    work = sites.open("1", [r.id for r in world.boards.repositories("served")])
    assert work is not None
    world.cards.deposit("1", "app", [], Caller("session", "x"), commit="0123abc", path="/panier")
    read = client.get("/cards/1/servers/app")
    assert read.status_code == 200
    assert {
        "name",
        "state",
        "port",
        "started_at",
        "up_at",
        "until",
        "why",
        "code",
        "tail",
        "commit",
        "path",
        "run",
        "cwd",
        "within",
    } <= read.json().keys()
    assert (read.json()["state"], read.json()["commit"], read.json()["path"], read.json()["within"]) == ("off", "0123abc", "/panier", 60)
    started = client.post("/cards/1/servers/app")
    assert started.status_code == 200 and started.json()["state"] == "starting" and started.json()["port"] > 0
    stopped = client.delete("/cards/1/servers/app")
    assert stopped.status_code == 200 and (stopped.json()["state"], stopped.json()["why"]) == ("off", "manual")


def test_a_card_s_server_refusals_are_404_409_and_422(client, world, tmp_path):
    world.define("served", SERVED)
    world.cards.create(NewCard(title="T", board="served"))
    world.with_servers(tmp_path / "cards")
    assert client.get("/cards/9/servers/app").status_code == 404  # no such card
    assert client.post("/cards/1/servers/notes").status_code == 422  # a type that is no server
    assert client.get("/cards/1/servers/notes").status_code == 422
    assert client.post("/cards/1/servers/app").status_code == 409  # NOT_DEPOSITED
    world.cards.deposit("1", "app", [], Caller("session", "x"), commit="0123abc")
    assert client.post("/cards/1/servers/app").status_code == 200  # deposited: launched in the worktree's root
    assert client.delete("/cards/1/servers/app").status_code == 200


def test_the_servers_of_the_instance_are_listed_and_a_third_launch_is_a_409_naming_the_two(client, world, tmp_path):
    world.define("served", SERVED)
    sites = world.with_servers(tmp_path / "cards")
    assert client.get("/cards/servers").json() == {"servers": []}  # declared before `/{id}`, not read as a card
    for n in "123":
        world.cards.create(NewCard(title=f"Carte {n}", board="served"))
        assert sites.open(n, [r.id for r in world.boards.repositories("served")])
        world.cards.deposit(n, "app", [], Caller("session", f"id-000{n}"), commit="0123abc")
    assert client.post("/cards/1/servers/app").status_code == 200
    assert client.post("/cards/2/servers/app").status_code == 200
    refused = client.post("/cards/3/servers/app")
    assert (refused.status_code, refused.json()["code"]) == (409, "SERVERS")
    assert "1/app" in refused.json()["detail"] and "2/app" in refused.json()["detail"]
    listed = client.get("/cards/servers").json()["servers"]
    assert [(s["card"], s["title"], s["type"], s["label"]) for s in listed] == [
        (1, "Carte 1", "app", "L'application"),
        (2, "Carte 2", "app", "L'application"),
    ]
    assert client.delete("/cards/1/servers/app").status_code == 200  # the one of another card, stopped from here
    assert [s["card"] for s in client.get("/cards/servers").json()["servers"]] == [2]
    client.delete("/cards/2/servers/app")


def test_the_gateway_going_down_stops_every_server(world, tmp_path):
    from starlette.testclient import TestClient

    from debussy_gateway.app import create_app

    world.define("served", SERVED)
    sites = world.with_servers(tmp_path / "cards")
    world.cards.create(NewCard(title="T", board="served"))
    assert sites.open("1", [r.id for r in world.boards.repositories("served")])
    world.cards.deposit("1", "app", [], Caller("session", "x"), commit="0123abc")
    with TestClient(create_app(world.debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0)):
        assert world.cards.servers.switch("1", "app", True).state == "starting"
        assert [s.card for s in world.cards.servers.live().servers] == [1]
    assert world.cards.servers.live().servers == []  # `debussy stop`, a restart, an update: the lifespan ends, nothing runs on
    assert world.cards.servers.read("1", "app").why == "stop"


def test_a_zone_comment_gives_200_and_its_count_and_a_zone_with_a_mark_gives_422(client, world, tmp_path):
    world.define(
        "auto",
        AUTO.replace(
            '[[types.artifacts]]\nid = "demo"', '[[types.artifacts]]\nid = "screens"\nform = "captures"\n[[types.artifacts]]\nid = "demo"'
        ),
    )
    client.post("/cards", json={"title": "T", "board": "auto"})
    plan, png = tmp_path / "plan.toml", tmp_path / "a.png"
    plan.write_text("commit = 'abc1234'\n[[shots]]\nfile = 'a.png'\nkey = 'home'\ndescription = 'Accueil'\nside = 'after'\n")
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    [shot] = world.cards.deposit("1", "screens", [plan, png])
    zone = {"x": 0.34, "y": 0.12, "w": 0.24, "h": 0.08}
    ok = client.post("/cards/1/comments", json={"artifact": shot.id, "zone": zone, "text": "Déborde."})
    assert ok.status_code == 200 and ok.json()["count"] == 1 and "zone 34–58 % × 12–20 %" in ok.json()["text"]  # noqa: RUF001
    assert client.post("/cards/1/comments", json={"artifact": shot.id, "zone": "0.1,0.1,0,0", "text": "Ici"}).status_code == 200
    assert client.post("/cards/1/comments", json={"artifact": shot.id, "zone": zone, "text": "x", "mark": "conform"}).status_code == 422
    assert client.post("/cards/1/comments", json={"artifact": shot.id, "zone": {**zone, "w": 0.9}, "text": "x"}).status_code == 422
    [version] = next(t for g in client.get("/cards/1").json()["groups"] for t in g["types"] if t["type"] == "screens")["versions"]
    assert [c["zone"] for c in version["proofs"][0]["after"]["comments"]] == [zone, {"x": 0.1, "y": 0.1, "w": 0.0, "h": 0.0}]


STEWARDED = """
[board]
name = "Steward"
[[types]]
id = "work"
handler = "card-handler"
[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"
[[types.journal]]
id = "answer"
label = "Réponse"
by = "director"
answers = "question"
[[states]]
id = "build"
[[states]]
id = "landing"
steward = "lander"
"""


def test_an_answer_not_received_is_told_again_by_its_line_and_a_line_that_is_none_is_refused(client, world):
    world.define("sw", STEWARDED)
    client.post("/cards", json={"title": "T", "board": "sw"})
    world.cards.set("1", Change.to_state("landing"))
    world.cards.sweep()
    lander = Caller("session", world.assignments.get("stage-sw-landing").assignment.current.id)
    asked = world.cards.write("1", Write(kind="question", text="Une page ?"), lander).entry
    answer = client.post("/cards/1/journal", json={"kind": "answer", "text": "Une seule.", "to": asked.id}).json()["entry"]
    again = client.post(f"/cards/1/journal/{answer['id']}/retell", json={})
    assert again.status_code == 200 and (again.json()["session"], again.json()["name"]) == (lander.ref, "stage-sw-landing")
    assert client.post(f"/cards/1/journal/{asked.id}/retell").status_code == 422  # a question, not an answer told to whom asked
    handled = world.cards.get("1").handler
    assert handled is not None
    own = world.cards.write("1", Write(kind="question", text="Et le reste ?"), Caller("session", handled.id)).entry
    mine = client.post("/cards/1/journal", json={"kind": "answer", "text": "Rien.", "to": own.id}).json()["entry"]
    assert client.post(f"/cards/1/journal/{mine['id']}/retell", json={}).status_code == 422  # the handler's own


def test_every_working_board_has_a_line_and_stats_is_not_taken_for_a_card(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    got = client.get("/cards/stats")
    assert got.status_code == 200
    [line] = got.json()["boards"]
    assert (line["board"], line["running"], line["awaiting"], line["delivered_7d"], line["paused"], line["problem"]) == (
        "auto",
        1,
        0,
        0,
        False,
        "",
    )


CLONED = """
[board]
name = "Cloned"

[[types]]
id = "idea"
handler = "card-handler"

[[states]]
id = "framing"

[[repositories]]
id = "app"
repository = "acme/app"
default = true

[[repositories]]
id = "api"
repository = "acme/api"
"""


def test_a_boards_clone_is_read_by_repository_and_an_unknown_board_or_repository_is_a_404(client, world):
    for r in ("acme/app", "acme/api"):
        world.remote(r)
    world.define("cloned", CLONED)
    assert client.get("/cards/board/cloned/clone").json()["state"] == "missing"  # not cloned yet: said, not raised
    world.clone("cloned"), world.clone("cloned", repository="api")
    got = client.get("/cards/board/cloned/clone")
    assert got.status_code == 200
    body = got.json()
    assert (body["state"], body["board_name"], body["repository"], body["repositories"]) == ("read", "Cloned", "app", ["app", "api"])
    assert client.get("/cards/board/cloned/clone", params={"repository": "api"}).json()["repository"] == "api"
    assert client.get("/cards/board/cloned/clone", params={"repository": "nope"}).status_code == 404
    assert client.get("/cards/board/nobody/clone").status_code == 404  # and `clone` is not taken for a card's id


def test_the_detail_of_a_card_never_measured_says_measure_is_null(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    assert client.get("/cards/1").json()["measure"] is None


def test_the_trend_serves_the_suite_the_band_and_the_points_of_a_tracked_figure(client, world):
    world.define("auto", AUTO + '[targets.usual]\ncoverage = { side = "both", low = 80, high = 95 }\ncost = { side = "high" }\n')
    body = client.get("/cards/board/auto/quality").json()
    assert "range_min" not in body
    cost, coverage = body["usual"]  # in the vocabulary's order
    assert (
        coverage["suite"] == "" and coverage["points"] == [] and coverage["range"] == {"low": 80, "high": 95, "n": 0, "need": 8}
    )  # a fixed target is the band
    assert cost["range"] is None and cost["points"] == []


def test_the_card_s_detail_carries_the_contract_get_computes(client, world, tmp_path):
    world.define(
        "auto",
        '[board]\nname = "Auto"\n[[types]]\nid = "work"\nhandler = "card-handler"\n[[types.artifacts]]\nid = "framing"\nlabel = "Cadrage"\n'
        'contract = "Critères d\'acceptation"\n[[states]]\nid = "framing"\n[[states]]\nid = "done"\nend = "success"\n',
    )
    client.post("/cards", json={"title": "T", "board": "auto"})
    assert client.get("/cards/1").json()["contract"] is None
    f = tmp_path / "cadrage.md"
    f.write_text("## Critères d'acceptation\n\n- [C1: test, capture] un\n")
    world.cards.deposit("1", "framing", [f], Caller("director", "x"))
    got = client.get("/cards/1").json()["contract"]
    assert got == world.cards.get("1").contract.model_dump(mode="json")
    assert (got["criteria"], got["promised"]) == (1, 2)


TUNABLE = """
[board]
name = "Missions"
[[types]]
id = "work"
handler = { agents = "lead", tunable = true }
[[types]]
id = "plain"
handler = "lead"
[[states]]
id = "build"
"""


def test_a_card_is_posted_with_a_tuning_the_view_reads_back_and_a_type_that_does_not_offer_it_is_refused(client, world):
    world.define("ms", TUNABLE)
    r = client.post("/cards", json={"title": "Légère", "board": "ms", "tuning": {"model": "sonnet", "effort": "low"}})
    assert r.status_code == 201 and r.json()["tuning"] == {"harness": "", "model": "sonnet", "effort": "low"}
    assert client.get("/cards/1").json()["card"]["tuning"]["model"] == "sonnet"
    refused = client.post("/cards", json={"title": "Non", "board": "ms", "type": "plain", "tuning": {"model": "opus"}})
    assert refused.status_code == 422
    assert client.post("/cards", json={"title": "Fort", "board": "ms", "tuning": {"effort": "enorme"}}).status_code == 422
    assert client.get("/cards", params={"board": "ms"}).json()["total"] == 1
    assert client.get("/cards/1").json()["tuned"]["harness"] == "claude"


def test_the_form_of_a_new_card_reads_the_tuning_it_is_offered_once_and_a_type_that_offers_none_is_refused(client, world):
    world.define("ms", TUNABLE)
    got = client.get("/cards/tuning", params={"board": "ms", "type": "work"}).json()
    assert (got["harness"], got["model_from"], got["effort_from"]) == ("claude", "instance", "harness")
    assert [h["harness"] for h in got["harnesses"]] == ["claude", "vibe"]
    assert client.get("/cards/tuning", params={"board": "ms", "type": "work", "harness": "vibe"}).json()["harness_from"] == "asked"
    assert client.get("/cards/tuning", params={"board": "ms", "type": "plain"}).status_code == 422
    assert client.get("/cards/tuning", params={"board": "absent"}).status_code == 404


def test_the_diff_reads_the_pull_chosen_and_refuses_a_foreign_one_without_asking_github(client, world):
    world.define("auto", AUTO)
    client.post("/cards", json={"title": "T", "board": "auto"})
    urls = [f"https://github.com/acme/produit/pull/{n}" for n in (4, 5)]
    arts = [world.cards.deposit("1", "pr", url=u)[0].id for u in urls]
    for u in urls:
        world.on_pulls[u] = Pull("open", "T", "card-1", "main")
    plain = client.get("/cards/1/diff").json()
    assert [(p["number"], p["read"]) for p in plain["sources"][0]["pulls"]] == [(4, False), (5, True)] and plain["sources"][0][
        "chosen"
    ] is False
    chosen = client.get("/cards/1/diff", params={"pull": arts[0]}).json()
    assert chosen["sources"][0]["chosen"] is True and chosen["sources"][0]["pull"] == 4
    world.pulls_read.clear()
    foreign = client.get("/cards/1/diff", params={"pull": 999})
    assert foreign.status_code == 404 and foreign.json()["code"] == "PULL" and world.pulls_read == []


# Card 442, T1
@pytest.mark.proves("442:C5")
def test_post_cards_arm_with_a_pull_creates_its_card(client, world):
    world.define("p", ISSUES)
    url = "https://github.com/acme/produit/pull/42"
    world.on_pulls[url] = Pull("open", "Reprendre le tableau", "equipe/tableau", "main", body="Le contexte.")
    r = client.post("/cards/arm", json={"board": "p", "pull": "42"})
    assert r.status_code == 201 and (r.json()["title"], r.json()["pull"], r.json()["pull_url"]) == (
        "Reprendre le tableau",
        "acme/produit#42",
        url,
    )
    assert client.post("/cards/arm", json={"board": "p", "pull": "#42"}).status_code == 409  # it has its card


@pytest.mark.proves("442:C5")
def test_post_cards_arm_with_an_issue_and_a_pull_is_refused(client, world):
    world.define("p", ISSUES)
    assert client.post("/cards/arm", json={"board": "p", "issue": 12, "pull": "42"}).status_code == 422


@pytest.mark.proves("442:C8")
def test_a_pull_groups_pull_requests_and_one_by_its_address_are_read_with_their_refusal(client, world):
    world.define("p", ISSUES)
    client.put("/boards/p/groups", json={"id": "remises", "kind": "pulls", "labels": ["remise"]})
    for n, cross in ((7, False), (8, True)):
        url = f"https://github.com/acme/produit/pull/{n}"
        world.on_pulls[url] = Pull("open", f"PR {n}", "equipe/x", "main", n, url, cross=cross)
        world.pull_labels[url] = ("remise",)
    found = client.get("/cards/board/p/pulls", params={"fresh": True}).json()
    assert (found["repository"], found["group"]["kind"], found["last_type"]) == ("acme/produit", "pulls", "")
    assert [(x["ref"], x["refusal"]) for x in found["pulls"]] == [("acme/produit#7", ""), ("acme/produit#8", "FORK")]
    assert "acme/produit" in world.fresh_asked
    one = client.get("/cards/board/p/pull", params={"address": "#8"}).json()
    assert (one["ref"], one["refusal"], one["card"]) == ("acme/produit#8", "FORK", None)
    assert client.get("/cards/board/p/pull", params={"address": "#99"}).status_code == 404
    assert client.get("/cards/board/p/pull", params={"address": "nope"}).status_code == 422
    assert client.get("/cards/board/p/pulls", params={"group": "nope"}).status_code == 422
