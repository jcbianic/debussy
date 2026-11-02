"""Sur une carte « À valider » (stage `validate` de la v1), le verdict Valider de la console est la réponse `validate` de la v1, pas un `go` :
un Go ne valide rien, la carte repartait « Go transmis » sans `land.valid` et n'avançait plus (2026-11-02-d1) ; Ajuster est un `refuse`."""
import pytest

from guildery_gateway import commands, v1


class V1:
    def __init__(self, stage):
        self.stage, self.sent = stage, []

    def messages(self): return []
    def sessions(self): return []
    def improvements(self, msgs, sess): return [{"id": "t1", "stage": self.stage, "run": None}]

    def act(self, path, body):
        self.sent.append(body["answer"])
        return {"validated": "improve-t1"} if body["answer"] == "validate" else {"id": "m1"}


def send(monkeypatch, stage, answer):
    m = V1(stage)
    monkeypatch.setattr(v1, "load", lambda: m)
    commands.send_verdict("t1", answer, "une note")
    return m.sent


@pytest.mark.parametrize("answer, sent", [("go", "validate"), ("reframe", "refuse"), ("close", "close")])
def test_a_validate_card_takes_the_validation_answers(monkeypatch, answer, sent):
    assert send(monkeypatch, "validate", answer) == [sent]


@pytest.mark.parametrize("answer", ["go", "reframe"])
def test_a_framed_card_keeps_its_verdicts(monkeypatch, answer):
    assert send(monkeypatch, "framed", answer) == [answer]
