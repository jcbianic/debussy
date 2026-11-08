"""Les gestes du Director sur une carte orchestrée (MAPPING.md § 29) : la réponse à une question ouverte (cadrage ou `card ask` en construction),
le verdict d'une demande de validation, le message libre (`message`), tous écrits dans le journal de la carte ; un message, une réponse ou un lot refusés sur une carte archivée (sans journal)."""
import json

import pytest
from conftest import DAY, HOME, proposal
from test_card_exchanges import ID, ARCHIVED, JOURNAL, QUESTIONS, ask, full, line, write   # noqa: F401 (fixtures)
from test_commands import gw, post, signed_in, tree, wakes, written   # noqa: F401 (fixtures)


@pytest.fixture(autouse=True)
def cards():
    proposal(ID, "Carte orchestrée", questions=QUESTIONS)
    proposal(ARCHIVED, "Carte archivée")
    yield
    for p in (JOURNAL, HOME / f"runtime/cards/{ID}.retry", HOME / "memory/log/cards" / f"{ARCHIVED}.jsonl", HOME / f"memory/log/proposals/{ID}.json", HOME / f"memory/log/proposals/{ARCHIVED}.json"):
        p.unlink(missing_ok=True)


def lines():
    return [json.loads(x) for x in JOURNAL.read_text().splitlines()]


def framed():
    write(line(0, "armed", "engine", mode="orchestrated", idea="Une idée", context=""),
          line(2, "frame", file=f"memory/log/proposals/{ID}.json", title="Cadrage", questions=["f1", "f2"]))


def building_with_ask(validate=False):
    write(line(0, "armed", "engine", mode="orchestrated", idea="Une idée", context=""),
          line(2, "frame", file=f"memory/log/proposals/{ID}.json", title="Cadrage", questions=["f1", "f2"]),
          line(3, "answer", "director", verdict="go"),
          line(4, "ask", **ask("q1", validate)))


def test_the_option_of_a_framing_question_is_a_journal_line(wakes):   # noqa: F811
    framed()
    r = post(gw(), {"kind": "answer", "task": ID, "question": "f1", "optionId": "b"})
    assert r.status_code == 200, r.text
    assert {k: lines()[-1][k] for k in ("kind", "from", "question", "option")} == {"kind": "answer", "from": "director", "question": "f1", "option": "b"}
    assert written() == [] and wakes == [1]


def test_the_option_of_an_ask_during_the_build_is_a_journal_line_at_any_stage(wakes):   # noqa: F811
    building_with_ask()
    r = post(gw(), {"kind": "answer", "task": ID, "question": "q1", "optionId": "b"})
    assert r.status_code == 200, r.text
    assert (lines()[-1]["question"], lines()[-1]["option"]) == ("q1", "b") and written() == [] and wakes == [1]
    again = post(gw(), {"kind": "answer", "task": ID, "question": "q1", "optionId": "a"})
    assert again.status_code == 409 and len(lines()) == 5   # déjà répondue : le journal le dit, rien d'écrit


def test_an_unknown_question_or_option_of_an_orchestrated_card_is_refused_and_writes_nothing(wakes):   # noqa: F811
    building_with_ask()
    n = len(lines())
    assert post(gw(), {"kind": "answer", "task": ID, "question": "q9", "optionId": "a"}).status_code in (400, 409)
    r = post(gw(), {"kind": "answer", "task": ID, "question": "q1", "optionId": "zzz"})
    assert r.status_code == 400 and r.json()["error"]["field"] == "optionId" and len(lines()) == n and wakes == []


def batch(*answers, **extra):
    return {"kind": "answers", "task": ID, "answers": list(answers), **extra}


def test_a_batch_of_answers_is_n_journal_lines_and_one_wake(wakes):   # noqa: F811
    framed()
    n = len(lines())
    r = post(gw(), batch({"question": "f1", "optionId": "b"}, {"question": "f2", "text": "plutôt mobile"}))
    assert r.status_code == 200 and r.json()["task"] == ID, r.text
    assert len(lines()) == n + 2
    first, second = lines()[-2:]
    assert {k: first[k] for k in ("kind", "from", "question", "option")} == {"kind": "answer", "from": "director", "question": "f1", "option": "b"}
    assert (second["kind"], second["from"], second["question"], second["text"]) == ("answer", "director", "f2", "plutôt mobile") and "option" not in second
    assert written() == [] and wakes == [1]


def test_a_batch_is_checked_whole_before_any_write(wakes):   # noqa: F811
    framed()
    n = len(lines())
    ok = {"question": "f1", "optionId": "a"}
    for body, status, field in (
        (batch(ok, {"question": "f9", "optionId": "a"}), 409, None),                       # unknown question
        (batch(ok, {"question": "f2", "optionId": "zzz"}), 400, "answers[1].optionId"),    # bad option
        (batch(ok, {"question": "f1", "text": "encore"}), 400, None),                      # same question twice
        (batch(), 400, None),                                                              # empty
        (batch(*[{"question": f"f{i}", "optionId": "a"} for i in range(11)]), 400, None),  # more than MAX_ANSWERS
        (batch(ok, {"question": "f2", "optionId": "a", "extra": 1}), 400, None),           # extra item field
        (batch(ok, extra=1), 400, None),                                                   # extra command field
        ({"kind": "answers", "task": ID}, 400, None),                                      # no list
    ):
        r = post(gw(), body)
        assert r.status_code == status, (body, r.text)
        assert field is None or r.json()["error"]["field"] == field
        assert len(lines()) == n and wakes == [] and written() == []
    assert post(gw(), {"kind": "answer", "task": ID, "question": "f1", "optionId": "a"}).status_code == 200   # f1 now answered
    n = len(lines())
    assert post(gw(), batch(ok, {"question": "f2", "optionId": "a"})).status_code == 409 and len(lines()) == n   # one already answered: whole batch refused


def test_a_batch_on_an_archived_card_is_a_conflict(wakes):   # noqa: F811
    r = post(gw(), {"kind": "answers", "task": ARCHIVED, "answers": [{"question": "f1", "optionId": "a"}]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict" and "carte archivée" in r.json()["error"]["message"]
    assert written() == [] and not (HOME / "memory/log/cards" / f"{ARCHIVED}.jsonl").exists() and wakes == []


def test_a_batch_stopped_by_an_io_error_still_wakes_and_says_how_many_lines_landed(wakes, monkeypatch):   # noqa: F811
    from guildery.service.card_journal import CardJournal, CardRefused
    framed()
    n, real = len(lines()), CardJournal.record
    calls = []

    def flaky(self, *a, **k):
        calls.append(1)
        if len(calls) == 2:
            raise CardRefused(4, "unavailable: disque plein")
        return real(self, *a, **k)

    monkeypatch.setattr(CardJournal, "record", flaky)
    r = post(gw(), batch({"question": "f1", "optionId": "a"}, {"question": "f2", "optionId": "a"}))
    assert r.status_code == 503 and "1 réponses enregistrées sur 2" in r.json()["error"]["message"]
    assert len(lines()) == n + 1 and wakes == [1]


def test_a_validation_request_is_answered_by_the_verdict_gesture(wakes):   # noqa: F811
    building_with_ask(validate=True)
    r = post(gw(), {"kind": "verdict", "task": ID, "verdict": "validate"})
    assert r.status_code == 200, r.text
    assert lines()[-1]["verdict"] == "validate" and lines()[-1]["from"] == "director" and written() == []


def test_a_validation_refused_needs_its_note(wakes):   # noqa: F811
    building_with_ask(validate=True)
    assert post(gw(), {"kind": "verdict", "task": ID, "verdict": "adjust"}).status_code == 400
    r = post(gw(), {"kind": "verdict", "task": ID, "verdict": "adjust", "note": "le texte déborde"})
    assert r.status_code == 200, r.text
    assert (lines()[-1]["verdict"], lines()[-1]["text"]) == ("refuse", "le texte déborde")


def test_a_free_message_is_a_text_only_answer_line(wakes):   # noqa: F811
    full()
    r = post(gw(), {"kind": "message", "task": ID, "text": "  Regarde aussi le mobile.  "})
    assert r.status_code == 200 and r.json()["task"] == ID, r.text
    last = lines()[-1]
    assert (last["kind"], last["from"], last["text"]) == ("answer", "director", "Regarde aussi le mobile.")
    assert not {"verdict", "question", "option"} & set(last) and written() == [] and wakes == [1]


def test_a_message_on_an_archived_card_is_a_conflict_and_writes_nothing(wakes):   # noqa: F811
    r = post(gw(), {"kind": "message", "task": ARCHIVED, "text": "bonjour"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict" and "carte archivée" in r.json()["error"]["message"]
    assert written() == [] and not (HOME / "memory/log/cards" / f"{ARCHIVED}.jsonl").exists() and wakes == []


def test_an_answer_on_an_archived_card_is_a_conflict_and_writes_no_inbox_file(wakes):   # noqa: F811
    r = post(gw(), {"kind": "answer", "task": ARCHIVED, "question": "f1", "optionId": "a"})
    assert r.status_code == 409 and "carte archivée" in r.json()["error"]["message"]
    assert written() == [] and not (HOME / "memory/log/cards" / f"{ARCHIVED}.jsonl").exists() and wakes == []
    assert post(gw(), {"kind": "answer", "task": "inconnue-1", "question": "f1", "optionId": "a"}).status_code == 400


def test_a_message_is_checked_before_any_write(wakes):   # noqa: F811
    full()
    n = len(lines())
    assert post(gw(), {"kind": "message", "task": ID, "text": "  "}).status_code == 400
    assert post(gw(), {"kind": "message", "task": ID, "text": "x" * 3001}).status_code == 400
    assert post(gw(), {"kind": "message", "task": ID, "text": "ok", "extra": 1}).status_code == 400
    assert post(gw(), {"kind": "message", "task": "inconnue-1", "text": "ok"}).status_code == 400
    assert len(lines()) == n and wakes == []


def test_a_message_on_a_closed_card_is_a_conflict(wakes):   # noqa: F811
    full()
    with JOURNAL.open("a") as f:
        f.write(line(20, "answer", "director", verdict="close") + "\n")
    n = len(lines())
    assert post(gw(), {"kind": "message", "task": ID, "text": "trop tard"}).status_code == 409 and len(lines()) == n


def test_the_message_capability_is_served(client):
    assert "message" in client.get("/api/state").json()["capabilities"]


def test_the_answers_capability_is_served(client):
    assert "answers" in client.get("/api/state").json()["capabilities"]


def view(task):
    return next(c for c in gw().get("/api/state").json()["cards"] if c["task"] == task)


def test_an_orchestrated_card_says_its_mode_phase_and_reason_and_an_archived_one_does_not(wakes):   # noqa: F811
    full()
    v = view(ID)
    assert v["orchestrated"]["phase"] == "Preuves" and v["orchestrated"]["why"] and v["orchestrated"]["who"]
    assert "validating" not in v["orchestrated"]
    assert "orchestrated" not in view(ARCHIVED)


def test_a_validation_request_marks_the_card_validating(wakes):   # noqa: F811
    building_with_ask(validate=True)
    v = view(ID)
    assert v["orchestrated"]["validating"] is True and v["step"] == "validation"


def test_the_step_of_an_orchestrated_card_is_the_engines_and_ready_means_delivering(wakes):   # noqa: F811
    building_with_ask()
    assert view(ID)["step"] in ("building", "go-sent")
    write(line(0, "armed", "engine", mode="orchestrated", idea="Une idée", context=""),
          line(3, "answer", "director", verdict="go"),
          line(4, "build", worktree=".worktrees/improve-x", branch="improve-x"),
          line(5, "ready"))
    assert view(ID)["step"] == "delivering"


def test_a_stalled_orchestrated_card_is_blocked_so_that_relancer_shows_and_it_asks_the_tick(wakes):   # noqa: F811
    building_with_ask()
    write(line(0, "armed", "engine", mode="orchestrated", idea="Une idée", context=""),
          line(3, "answer", "director", verdict="go"))   # a Go and no session of card-<id>: stalled
    v = view(ID)
    assert v["blocked"]["reason"].startswith("calée") and v["blocked"]["kind"] == "delivery"
    r = post(gw(), {"kind": "retry", "task": ID})
    assert r.status_code == 200, r.text
    assert (HOME / f"runtime/cards/{ID}.retry").is_file() and written() == [] and wakes == [1]


def go_without_session():
    write(line(0, "armed", "engine", mode="orchestrated", idea="Une idée", context=""),
          line(3, "answer", "director", verdict="go"))


def test_a_go_held_by_the_focus_mode_is_waiting_on_purpose_not_stalled(wakes):   # noqa: F811
    go_without_session()
    try:
        assert post(gw(), {"kind": "board-focus", "context": "self", "focus": True}).status_code == 200
        v = view(ID)
        assert v["orchestrated"]["held"] is True and v["orchestrated"]["why"] == "Go en réserve : Mode présence"
        assert "blocked" not in v   # ni « arrêtée », ni « calée », ni « Relancer »
    finally:
        (HOME / "operating/workers.json").unlink(missing_ok=True)


def test_without_the_focus_mode_the_same_go_stays_stalled(wakes):   # noqa: F811
    go_without_session()
    v = view(ID)
    assert "held" not in v["orchestrated"] and v["blocked"]["reason"].startswith("calée")


def test_the_focus_mode_holds_only_a_go_nothing_follows(wakes):   # noqa: F811
    write(line(0, "armed", "engine", mode="orchestrated", idea="Une idée", context=""),
          line(3, "answer", "director", verdict="go"),
          line(4, "build", worktree=".worktrees/improve-x", branch="improve-x"))   # la session a repris : le Go n'est plus en réserve
    try:
        post(gw(), {"kind": "board-focus", "context": "self", "focus": True})
        assert "held" not in view(ID)["orchestrated"]
    finally:
        (HOME / "operating/workers.json").unlink(missing_ok=True)


def test_an_answer_to_a_frame_question_or_an_adjust_is_framing_until_the_new_frame(wakes):   # noqa: F811
    armed = line(0, "armed", "engine", mode="orchestrated", idea="Une idée", context="")
    frame = line(2, "frame", file=f"memory/log/proposals/{ID}.json", title="Cadrage", questions=["q1"])
    write(armed, line(1, "ask", **ask("q1")), frame, line(3, "answer", "director", question="q1", option="a"))
    v = view(ID)
    assert v["step"] == "framing" and v["framing"]["status"] == "adjusting"
    assert "awaiting" not in v["orchestrated"] and "blocked" not in v
    assert v["since"].startswith("2026-11-04T09:03:00")   # the answer's instant (10:03 +01:00)
    write(armed, line(1, "ask", **ask("q1")), frame, line(3, "answer", "director", question="q1", option="a"),
          line(4, "frame", file=f"memory/log/proposals/{ID}.json", title="Cadrage 2", questions=["q1"]))
    v = view(ID)
    assert v["step"] == "awaiting-verdict" and v["orchestrated"]["awaiting"] is True
    write(armed, frame, line(3, "answer", "director", verdict="reframe"))
    assert view(ID)["step"] == "framing"
    write(armed, frame, line(3, "answer", "director", verdict="go"), line(4, "ask", **ask("q2")), line(5, "answer", "director", question="q2", option="a"))
    assert view(ID)["step"] != "framing"
    write(armed, frame, line(3, "ask", **ask("q3"), topic="conception"), line(4, "answer", "director", question="q3", option="a"))   # a conception ask answered stays a verdict wait
    assert view(ID)["step"] == "awaiting-verdict"
