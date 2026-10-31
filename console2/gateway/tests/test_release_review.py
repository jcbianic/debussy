"""A2 : `review-answer` sert POST /api/command par l'acte de la v1 (/api/review/answer), sur l'état factice. Écriture identique à la v1 ;
`issue` = `follow-up` ; garde de doublons de 30 s ; un refus n'écrit rien."""
import json
import re

import pytest
from test_commands import JSON, gw, post, restore, signed_in, tree, written  # noqa: F401

from conftest import HOME, put
from guildery_gateway import release_commands as rc
from guildery_gateway import release_review as rr
from guildery_gateway import releases as rel
from guildery_gateway import v1

V = "1.6.0"


@pytest.fixture(autouse=True)
def served(monkeypatch):
    monkeypatch.setattr(rc, "HANDLERS", {"review-answer": rr.handle})
    monkeypatch.setattr(rel, "HANDLERS", rc.HANDLERS)
    rr._recent.clear()
    put(f"bridge/release-reviews/{V}.json", json.dumps({"findings": [
        {"id": "f1", "severity": "blocker", "dimension": "tests", "title": "Un test manque", "detail": "Le cas limite.", "evidence": ["a.py:3"], "proposal": "L'ajouter", "recommendation": "fix"},
        {"id": "f2", "severity": "should", "dimension": "docs", "title": "Doc"}]}))
    rel.forget()
    yield
    rr._recent.clear()
    rel.forget()


def cmd(verdict="fix", finding="f1", note=None, **kw):
    return post(gw(), {"kind": "review-answer", "id": V, "finding": finding, "verdict": verdict, **({"note": note} if note is not None else {})}, **kw)


def inbox_files():
    return written()


def normal(path):
    return re.sub(r"^(message_id|at): .*\n", "", path.read_text(), flags=re.M)


@pytest.mark.parametrize("verdict,answer", [("fix", "fix"), ("accept", "accept"), ("dig", "dig"), ("follow-up", "follow-up"), ("issue", "follow-up")])
def test_each_choice_writes_the_v1_message(verdict, answer):
    r = cmd(verdict, note="une note")
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == f"{V}/f1"
    (f,) = inbox_files()
    text = f.read_text()
    assert f"answer: {answer}\n" in text and f"review: {V}\n" in text and "finding: f1\n" in text and f"thread: review-{V}\n" in text and "via: console" in text
    assert "Note : une note" in text and "Un test manque" in text


def test_the_message_is_identical_to_the_one_the_v1_writes():
    assert cmd("issue", note="n").status_code == 200
    v1.load().act("/api/review/answer", {"version": V, "finding": "f1", "choice": "follow-up", "note": "n"})
    a, b = inbox_files()
    assert normal(a) == normal(b)


def test_the_same_answer_twice_within_30_seconds_is_a_conflict_and_writes_nothing(monkeypatch):
    assert cmd("fix").status_code == 200
    before = tree()
    r = cmd("fix")
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict" and tree() == before
    assert cmd("accept").status_code == 200          # un autre choix du même constat passe (changement d'avis)
    assert cmd("fix", finding="f2").status_code == 200   # un autre constat aussi
    clock = [rr.time.monotonic() + 31]
    monkeypatch.setattr(rr.time, "monotonic", lambda: clock[0])
    assert cmd("fix").status_code == 200              # au-delà de 30 s


def test_the_alias_shares_the_duplicate_guard():
    assert cmd("issue").status_code == 200
    assert cmd("follow-up").status_code == 409


def test_unknown_finding_or_release_is_refused_without_writing():
    before = tree()
    r = cmd("fix", finding="zz")
    assert r.status_code == 409 and "constat introuvable" in r.json()["error"]["message"]
    r = post(gw(), {"kind": "review-answer", "id": "9.9.9", "finding": "f1", "verdict": "fix"})
    assert r.status_code == 409 and tree() == before
    assert cmd("later").status_code == 400 and tree() == before   # verdict inconnu


def test_the_command_is_announced():
    assert rel.listing().dump()["commands"] == ["review-answer"]


def test_the_read_side_renders_follow_up_as_issue_and_keeps_dig():
    assert rel._finding_answer({"answer": "follow-up", "at": "t"}).verdict == "issue"
    assert rel._finding_answer({"answer": "dig", "at": "t"}).verdict == "dig"
    assert rel._finding_answer({"answer": "nope"}) is None
