"""Les échanges d'une carte orchestrée (card-exchanges, LOCAL-PATCHES.md n° 9) : son journal memory/log/cards/<id>.jsonl, lu par CardJournal
(jamais écrit ici), devient `CardDetailView.exchanges`, dans l'ordre du fichier ; absent pour une carte classique ou sans journal."""
import json

import pytest
from conftest import DAY, HOME, proposal, put
from test_commands import JSON, gw, meta, post, restore, signed_in, tree, wakes, written   # noqa: F401 (fixtures)

ID = f"{DAY}-x1"
CLASSIC = f"{DAY}-x2"
JOURNAL = HOME / "memory/log/cards" / f"{ID}.jsonl"
REVIEW = HOME / "bridge/review"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def line(n: int, kind: str, sender: str = "orchestrator", **f) -> str:
    return json.dumps({"at": f"2026-11-04T10:{n:02d}:00+01:00", "from": sender, "kind": kind, **f}, ensure_ascii=False)


def ask(qid="q1", validate=False):
    return {"id": qid, "text": "Quelle forme ?", "options": [{"id": "a", "label": "Onglet"}, {"id": "b", "label": "Page"}],
            "recommendation": {"option": "a", "why": "plus simple"}, "validate": validate}


QUESTIONS = [{"id": f"f{n}", "text": f"Question {n} ?", "options": [{"id": "a", "label": "Oui"}, {"id": "b", "label": "Non"}],
              "recommendation": {"option": "a", "why": "parce que"}} for n in (1, 2)]


def write(*lines: str):
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    JOURNAL.write_text("\n".join(lines) + "\n")


@pytest.fixture(autouse=True)
def cards():
    proposal(ID, "Carte orchestrée", questions=QUESTIONS)
    proposal(CLASSIC, "Carte classique")
    REVIEW.mkdir(parents=True, exist_ok=True)
    (REVIEW / f"improve-{ID}-ecran.png").write_bytes(PNG)
    (REVIEW / f"improve-{ID}.md").write_text("# note\n")
    yield
    for p in (JOURNAL, HOME / "memory/log/cards" / f"{CLASSIC}.jsonl", REVIEW / f"improve-{ID}-ecran.png", REVIEW / f"improve-{ID}.md",
              HOME / f"memory/log/proposals/{ID}.json", HOME / f"memory/log/proposals/{CLASSIC}.json"):
        p.unlink(missing_ok=True)


def full():
    write(line(0, "armed", "engine", mode="orchestrated", idea="Un onglet d'échanges", context=""),
          line(1, "say", type="update", text="Je lis le code."),
          line(2, "frame", file=f"memory/log/proposals/{ID}.json", title="Cadrage déposé", questions=["f1", "f2"]),
          line(3, "answer", "director", question="f1", option="b"),
          line(4, "ask", **ask()),
          line(5, "answer", "director", verdict="go"),
          line(6, "proof", file=f"bridge/review/improve-{ID}-ecran.png", note=False, caption="L'onglet"),
          line(7, "proof", file=f"bridge/review/improve-{ID}.md", note=True),
          line(8, "phase", label="Preuves"))


def test_the_journal_becomes_the_exchanges_in_file_order(client):
    full()
    x = client.get(f"/api/card/{ID}").json()["exchanges"]
    assert [e["kind"] for e in x["entries"]] == ["armed", "say", "frame", "answer", "ask", "answer", "proof", "proof", "phase"]
    assert [e["from"] for e in x["entries"]][:2] == ["engine", "orchestrator"]
    e = x["entries"]
    assert e[0]["text"] == "Un onglet d'échanges" and e[1]["say"] == "update" and e[8]["label"] == "Preuves"
    assert e[2]["title"] == "Cadrage déposé" and [(a["id"], a["status"]) for a in e[2]["asks"]] == [("f1", "answered"), ("f2", "open")]
    assert e[2]["asks"][0]["answer"]["optionId"] == "b"
    assert e[4]["ask"]["status"] == "open" and e[4]["ask"]["recommendation"] == {"optionId": "a", "why": "plus simple"}
    assert e[5]["answer"]["verdict"] == "go"
    assert e[6]["proof"] == {"name": f"improve-{ID}-ecran.png", "url": f"/api/card/{ID}/artifact/improve-{ID}-ecran.png", "kind": "image", "note": False, "caption": "L'onglet"}
    assert e[7]["proof"]["url"] == f"/api/card/{ID}/artifact/note" and e[7]["proof"]["kind"] == "text"
    assert x["awaiting"] is True and x["phase"] == "Preuves" and x["openQuestions"] == ["q1"]   # le Go a clos les questions du cadrage and x["ready"] is False
    assert client.get(x["entries"][6]["proof"]["url"]).content == PNG


def test_the_design_phase_is_marked_topic_conception_on_a_question_and_on_a_prototype_screen(client):
    (REVIEW / f"improve-{ID}-proto-a.png").write_bytes(PNG)
    try:
        write(line(0, "armed", "engine", mode="orchestrated", idea="Un onglet", context=""),
              line(1, "ask", **ask("c1"), topic="conception"),
              line(2, "answer", "director", question="c1", text="B + icônes de A"),
              line(3, "ask", **ask("q2")),
              line(4, "proof", file=f"bridge/review/improve-{ID}-proto-a.png", note=False),
              line(5, "proof", file=f"bridge/review/improve-{ID}.md", note=True))
        e = client.get(f"/api/card/{ID}").json()["exchanges"]["entries"]
    finally:
        (REVIEW / f"improve-{ID}-proto-a.png").unlink(missing_ok=True)
    assert e[1]["ask"]["topic"] == "conception" and e[1]["ask"]["status"] == "answered" and e[1]["ask"]["answer"]["text"] == "B + icônes de A"
    assert "topic" not in e[3]["ask"]
    assert e[4]["proof"]["topic"] == "conception" and e[4]["proof"]["name"] == f"improve-{ID}-proto-a.png"
    assert "topic" not in e[5]["proof"]


def test_a_supervisor_note_is_its_own_row_and_moves_nothing_of_the_cards_state(client):
    full()
    before = client.get(f"/api/card/{ID}").json()["exchanges"]
    with JOURNAL.open("a") as f:
        f.write(line(9, "note", "taskmaster", text="Le run tourne en rond depuis 20 min.", topic="flag", by="boardmaster") + "\n")
    x = client.get(f"/api/card/{ID}").json()["exchanges"]
    assert {k: x["entries"][-1][k] for k in ("from", "kind", "text", "topic", "by")} == {
        "from": "taskmaster", "kind": "note", "text": "Le run tourne en rond depuis 20 min.", "topic": "flag", "by": "boardmaster"}
    assert {k: x[k] for k in ("awaiting", "openQuestions", "ready", "validating", "phase")} == {
        k: before[k] for k in ("awaiting", "openQuestions", "ready", "validating", "phase")}
    assert all("topic" not in e and "by" not in e for e in x["entries"][:-1])


def test_a_validation_request_is_answered_by_validate_or_refuse(client):
    full()
    with JOURNAL.open("a") as f:
        f.write(line(9, "ask", **ask("q2", True)) + "\n")
    x = client.get(f"/api/card/{ID}").json()["exchanges"]
    assert x["validating"] is True and x["entries"][-1]["ask"]["validate"] is True and x["entries"][-1]["ask"]["status"] == "open"
    with JOURNAL.open("a") as f:
        f.write(line(10, "answer", "director", verdict="validate") + "\n")
    x = client.get(f"/api/card/{ID}").json()["exchanges"]
    assert x["validating"] is False and [e["ask"]["status"] for e in x["entries"] if e["kind"] == "ask" and e["ask"]["validate"]] == ["answered"]


def test_a_line_cut_short_is_skipped(client):
    full()
    with JOURNAL.open("a") as f:
        f.write('{"at": "2026-11-04T10:09:00+01:00", "from": "orches')
    x = client.get(f"/api/card/{ID}").json()["exchanges"]
    assert len(x["entries"]) == 9


def test_a_child_line_of_a_split_mother_does_not_break_the_card_and_is_not_shown(client):
    write(line(0, "armed", "engine", mode="orchestrated", idea="Une mère", context=""),
          line(1, "child", "engine", id=f"{DAY}-x3"),
          line(2, "say", type="update", text="Découpée."))
    r = client.get(f"/api/card/{ID}")
    assert r.status_code == 200
    assert [e["kind"] for e in r.json()["exchanges"]["entries"]] == ["armed", "say"]
    assert client.get(f"/api/card/{ID}/dag").status_code == 200   # le DAG de la mère ne casse pas non plus sur la ligne `child`


def test_no_exchanges_for_a_classic_card_or_without_a_journal(client):
    assert "exchanges" not in client.get(f"/api/card/{ID}").json()
    put(f"memory/log/cards/{CLASSIC}.jsonl", line(0, "armed", "engine", mode="classic", idea="x", context="") + "\n")
    assert "exchanges" not in client.get(f"/api/card/{CLASSIC}").json()


def test_the_feature_is_served(client):
    assert "card-exchanges" not in client.get("/api/state").json()["unavailable"]


def test_a_new_line_changes_the_token_and_the_rev(client):
    from guildery_gateway.state import SOURCE
    full()
    rev = lambda: next(c["rev"] for c in client.get("/api/state").json()["cards"] if c["task"] == ID)
    before, tok = rev(), SOURCE.token()
    with JOURNAL.open("a") as f:
        f.write(line(9, "say", type="plan", text="Le plan.") + "\n")
    assert SOURCE.token() != tok and rev() != before


def test_the_questions_of_the_card_read_the_journal_answers(client):
    full()
    qs = {q["id"]: q for q in client.get(f"/api/card/{ID}").json()["questions"]}
    assert qs["f1"]["status"] == "answered" and qs["f1"]["answer"]["optionId"] == "b" and qs["f2"]["status"] == "open"


def test_a_framing_answer_on_an_orchestrated_card_past_its_framing_is_refused_and_writes_nothing(wakes):   # noqa: F811
    full()   # its stage is validation: the framing no longer waits for an answer
    inbox = HOME / "bridge/inbox"
    before = sorted(p.name for p in inbox.rglob("*") if p.is_file())
    r = post(gw(), {"kind": "answer", "task": ID, "question": "f2", "optionId": "a"})
    assert r.status_code == 409, r.text
    assert sorted(p.name for p in inbox.rglob("*") if p.is_file()) == before
