"""Une carte orchestrée qui attend le Director (SUP-5, LOCAL-PATCHES.md n° 16) : `CardView.waitingDirector` {since, item, gesture, cta, overdue?},
tiré du même scan que celui du superviseur (guildery.service.supervision : classes awaiting-director et director-overdue), pour que la console
et le superviseur disent toujours la même chose. `overdue` : attendue depuis SUP_WAIT_MIN (30 min) ET le Director présent à la console depuis
la question (runtime/presence.json, événements presence.span) ; un Director absent ne rend jamais une carte en retard. Les instants du journal
sont relatifs au vrai « maintenant » : le scan lit l'horloge."""
import json
from datetime import timedelta

import pytest
from conftest import DAY, HOME, NOW, proposal, stamp

ID = f"{DAY}-w1"
ARCHIVED = f"{DAY}-w2"
JOURNAL = HOME / "memory/log/cards" / f"{ID}.jsonl"
PRESENCE = HOME / "runtime/presence.json"
EVENTS = HOME / f"memory/log/events/{DAY}.jsonl"
QUESTIONS = [{"id": f"f{n}", "text": f"Question {n} ?", "options": [{"id": "a", "label": "Oui"}, {"id": "b", "label": "Non"}],
              "recommendation": {"option": "a", "why": "parce que"}} for n in (1, 2)]


def line(minutes_ago: int, kind: str, sender: str = "orchestrator", **f) -> str:
    return json.dumps({"at": stamp(minutes_ago), "from": sender, "kind": kind, **f}, ensure_ascii=False)


def ask(qid="q2", validate=False, text="Quelle forme pour l'onglet ?"):
    return {"id": qid, "text": text, "options": [{"id": "a", "label": "Onglet"}, {"id": "b", "label": "Page"}],
            "recommendation": {"option": "a", "why": "plus simple"}, "validate": validate}


def write(*lines: str):
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    JOURNAL.write_text("\n".join(lines) + "\n")


def armed_and_go():
    return [line(60, "armed", "engine", mode="orchestrated", idea="Un onglet d'échanges", context=""),
            line(55, "frame", file=f"memory/log/proposals/{ID}.json", title="Onglet Échanges", questions=["f1", "f2"]),
            line(50, "answer", "director", verdict="go")]


def present(start_min: int = 38, last_min: int = 1):
    """Le Director à la console : une plage vivante de `start_min` à `last_min` minutes avant maintenant."""
    PRESENCE.parent.mkdir(parents=True, exist_ok=True)
    PRESENCE.write_text(json.dumps({"span_start": stamp(start_min), "last_active_at": stamp(last_min), "last_seen_at": stamp(last_min),
                                    "route": "board-kind", "device": "127.0.0.1"}))


@pytest.fixture(autouse=True)
def cards():
    proposal(ID, "Carte qui attend", questions=QUESTIONS)
    proposal(ARCHIVED, "Carte archivée")
    events = EVENTS.read_text() if EVENTS.exists() else None
    yield
    for p in (JOURNAL, PRESENCE, HOME / f"memory/log/proposals/{ID}.json", HOME / f"memory/log/proposals/{ARCHIVED}.json"):
        p.unlink(missing_ok=True)
    if events is None:
        EVENTS.unlink(missing_ok=True)
    else:
        EVENTS.write_text(events)


def card(client, task=ID) -> dict:
    return next(c for c in client.get("/api/state").json()["cards"] if c["task"] == task)


def test_an_ask_waiting_40_min_on_a_present_director_is_overdue(client):
    write(*armed_and_go(), line(40, "ask", **ask()))
    calm = card(client)
    present()
    c = card(client)
    w = c["waitingDirector"]
    assert (w["item"], w["since"], w["overdue"]) == ("q2", stamp(40), True)
    assert "overdue" not in calm["waitingDirector"] and calm["rev"] != c["rev"]   # le retard qui bascule relit la carte


def test_an_absent_director_never_makes_a_card_overdue(client):
    write(*armed_and_go(), line(40, "ask", **ask()))
    w = card(client)["waitingDirector"]
    assert (w["item"], w["since"]) == ("q2", stamp(40)) and "overdue" not in w


def test_presence_that_ended_before_the_ask_does_not_count(client):
    write(*armed_and_go(), line(40, "ask", **ask()))
    with EVENTS.open("a") as f:
        f.write(json.dumps({"ts": stamp(41), "kind": "presence.span", "start": stamp(70), "end": stamp(41), "minutes": 29.0, "device": "x"}) + "\n")
    assert "overdue" not in card(client)["waitingDirector"]


def test_a_recent_ask_waits_without_being_overdue_even_with_the_director_present(client):
    write(*armed_and_go(), line(10, "ask", **ask()))
    present(9, 1)
    w = card(client)["waitingDirector"]
    assert w["since"] == stamp(10) and "overdue" not in w


def test_an_answered_ask_and_an_archived_card_wait_for_nothing(client):
    write(*armed_and_go(), line(40, "ask", **ask()), line(5, "answer", "director", question="q2", option="a"))
    present()
    assert "waitingDirector" not in card(client)
    assert "waitingDirector" not in card(client, ARCHIVED)


def test_an_open_question_asks_for_an_answer_with_its_recommendation(client):
    write(*armed_and_go(), line(40, "ask", **ask()))
    w = card(client)["waitingDirector"]
    assert (w["gesture"], w["cta"]) == ("answer", "Quelle forme pour l'onglet ? · recommandé : Onglet")


def test_a_frame_waiting_40_min_asks_for_the_go(client):
    write(line(45, "armed", "engine", mode="orchestrated", idea="Un onglet d'échanges", context=""),
          line(40, "frame", file=f"memory/log/proposals/{ID}.json", title="Onglet Échanges", questions=["f1", "f2"]))
    present()
    c = card(client)
    w = c["waitingDirector"]
    assert (w["item"], w["gesture"], w["cta"], w["overdue"]) == ("verdict", "go", "Le cadrage attend ton Go : Onglet Échanges", True)
    assert c["step"] == "awaiting-verdict"


def test_an_open_validation_asks_to_validate(client):
    write(*armed_and_go(), line(20, "ask", **ask("v1", True, "Les preuves sont déposées : valides-tu ?")))
    c = card(client)
    w = c["waitingDirector"]
    assert (w["item"], w["gesture"], w["cta"]) == ("v1", "validate", "Les preuves sont déposées : valides-tu ?")
    assert c["step"] == "validation"


def test_a_supervisors_flag_note_after_the_ask_is_the_call_to_action(client):
    write(*armed_and_go(),
          line(45, "note", "taskmaster", text="Une note d'avant la question.", topic="flag", by="tm-self-1"),
          line(40, "ask", **ask()),
          line(9, "note", "taskmaster", text="Choisis entre A (onglet) et B (page) ; l'orchestrateur recommande A.", topic="flag", by="tm-self-1",
               episode=f"{ID}:director-overdue:q2"),
          line(8, "note", "taskmaster", text="Diagnostic : rien ne bouge.", topic="diagnosis", by="tm-self-1"))
    w = card(client)["waitingDirector"]
    assert (w["gesture"], w["cta"]) == ("answer", "Choisis entre A (onglet) et B (page) ; l'orchestrateur recommande A.")


def test_a_flag_note_whose_episode_key_carries_the_wait_stamp_still_names_its_item(client):
    """Les classes d'attente du Director ont la clé `<item>@<instant d'ouverture>` (review 1, X2) : l'`episode` que `supervise note` enregistre
    est `<carte>:<classe>:<item>@<instant>`, et c'est bien l'item `q2` qu'il nomme."""
    write(*armed_and_go(),
          line(40, "ask", **ask()),
          line(9, "note", "taskmaster", text="Choisis A : l'orchestrateur le recommande.", topic="flag", by="tm-self-1",
               episode=f"{ID}:director-overdue:q2@20261105T140000"))
    w = card(client)["waitingDirector"]
    assert (w["item"], w["cta"]) == ("q2", "Choisis A : l'orchestrateur le recommande.")


def test_a_flag_note_about_another_item_never_speaks_for_the_current_one(client):
    write(*armed_and_go(),
          line(40, "ask", **ask("qa", text="Onglet ou page ?")),
          line(30, "ask", **ask("qb", text="Quel libellé ?")),
          line(20, "note", "taskmaster", text="Réponds à qa : l'orchestrateur recommande l'onglet.", topic="flag", by="tm-self-1",
               episode=f"{ID}:director-overdue:qa"),
          line(10, "answer", "director", question="qa", option="a"))
    w = card(client)["waitingDirector"]
    assert (w["item"], w["cta"]) == ("qb", "Quel libellé ? · recommandé : Onglet")


def test_a_flag_note_naming_no_item_falls_back_to_the_item_s_text(client):
    write(*armed_and_go(), line(40, "ask", **ask()),
          line(9, "note", "taskmaster", text="Une note sans épisode.", topic="flag", by="tm-self-1"))
    assert card(client)["waitingDirector"]["cta"] == "Quelle forme pour l'onglet ? · recommandé : Onglet"


def test_only_the_cards_awaiting_the_director_are_scanned(client, monkeypatch):
    from guildery.service.supervision import Supervision
    asked = []
    real = Supervision.scan

    def scan(self, cards=None):
        asked.append(None if cards is None else sorted(cards))
        return real(self, cards) if cards is not None else real(self)
    monkeypatch.setattr(Supervision, "scan", scan)
    write(*armed_and_go(), line(40, "ask", **ask()))
    moving = HOME / "memory/log/cards" / f"{ARCHIVED}.jsonl"        # une seconde carte orchestrée, qui n'attend rien
    moving.write_text(line(60, "armed", "engine", mode="orchestrated", idea="x", context="") + "\n"
                      + line(55, "answer", "director", verdict="go") + "\n")
    try:
        assert card(client)["waitingDirector"]["item"] == "q2"
        assert "waitingDirector" not in card(client, ARCHIVED)
        assert asked and all(a == [ID] for a in asked), asked     # jamais le scan entier
    finally:
        moving.unlink()


def test_an_unreadable_scan_drops_the_chips_and_says_why_once_per_error(monkeypatch, capsys):
    """review 3 S1.5 : `waits()` rend {} sur une erreur (le board reste lisible) mais le dit au journal, une fois par erreur distincte."""
    from guildery_gateway import supervision as sup
    monkeypatch.setattr(sup, "_said", set(), raising=False)
    errors = iter([OSError("disque"), OSError("disque"), ValueError("ligne")])

    def boom(cards=None):
        raise next(errors)
    monkeypatch.setattr(sup, "scan", boom)
    assert [sup.waits({ID}) for _ in range(3)] == [{}, {}, {}]
    said = [l for l in capsys.readouterr().err.splitlines() if "waits" in l]
    assert len(said) == 2, said
    assert "OSError: disque" in said[0] and "ValueError: ligne" in said[1]
