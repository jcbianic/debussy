"""Les verdicts de la console vont au ProposalFlow tels que la v1 les nomme (validate -> go, adjust -> reframe, reject et close -> close, later -> later) ;
sur une carte « À valider » (stage `validate`), le Valider est une validation et l'Ajuster un refus, pas un `go` ni un `reframe` : un Go ne valide rien,
la carte repartait « Go transmis » sans `land.valid` et n'avançait plus (2026-11-02-d1). Cette règle est celle du service (tests/guildery/test_proposal_flow.py,
la classe Ux, et le domaine stage) : ici, ce que la passerelle lui passe et ce qu'elle rend d'un refus."""
import pytest

from guildery.service.proposal_flow import FlowRefused
from guildery_gateway import commands, flow


class Flow:
    def __init__(self, refuse: FlowRefused | None = None):
        self.refuse, self.sent, self.ideas = refuse, [], []

    def decide(self, card_id, verdict, note="", where=None):
        if self.refuse:
            raise self.refuse
        self.sent.append((card_id, verdict, note))
        return "improve-t1" if verdict == "validate" else "m1"

    def idea(self, text, context="", mode=None, screen=""):
        if self.refuse:
            raise self.refuse
        self.ideas.append((text, context, mode, screen))
        return "d1"


@pytest.mark.parametrize("verdict, sent", [("validate", "go"), ("adjust", "reframe"), ("reject", "close"), ("later", "later")])
def test_the_contract_verdicts_are_sent_as_the_v1_answers(monkeypatch, verdict, sent):
    f = Flow()
    monkeypatch.setattr(flow, "get", lambda: f)
    task, answer, note = commands.parse_verdict({"kind": "verdict", "task": "t1", "verdict": verdict, "note": "une note"})
    assert commands.send_verdict(task, answer, note) == "m1"
    assert f.sent == [("t1", sent, "une note")]


@pytest.mark.parametrize("kind, status, code, field", [("invalid", 400, "invalid", "note"), ("conflict", 409, "conflict", None), ("unavailable", 503, "unavailable", None)])
def test_a_refusal_of_the_service_is_a_receipt_with_its_kind(monkeypatch, kind, status, code, field):
    monkeypatch.setattr(flow, "get", lambda: Flow(FlowRefused(kind, "pourquoi", field)))
    with pytest.raises(commands.Refused) as e:
        commands.send_verdict("t1", "go", "")
    assert e.value.status == status and e.value.receipt == commands.refusal(code, "pourquoi", field)
    with pytest.raises(commands.Refused) as e:
        commands.send_idea("x")
    assert e.value.status == status


def test_the_page_of_an_idea_is_passed_on_to_the_service(monkeypatch):
    f = Flow()
    monkeypatch.setattr(flow, "get", lambda: f)
    assert commands.send_idea("x", "", None, "/board/self") == "d1"
    assert commands.send_idea("y") == "d1"
    assert f.ideas == [("x", "", None, "/board/self"), ("y", "", None, "")]
