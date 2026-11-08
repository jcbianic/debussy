"""A0 : l'aiguillage des commandes de release de POST /api/command. Aucune n'est servie : chaque kind répond 501 « unsupported » (jamais le 400
du contrat vendu), rien n'est écrit, et `ReleasesView.commands` n'annonce rien. La lecture des constats rend `follow-up`/`dig` de la v1."""
import re

import pytest
from test_commands import JSON, gw, post, signed_in, tree  # noqa: F401

from flow_helpers import finding_answer
from guildery_gateway import release_commands as rc
from guildery_gateway import releases as rel

SAMPLES = {
    "release-plan-order": {"ids": ["1.7.0"]}, "release-plan-add": {"type": "minor", "title": "t"}, "release-plan-budget": {"id": "1.7.0", "usd": 5},
    "release-direction": {"id": "1.7.0", "text": "t"}, "release-new": {"version": "patch-x1", "text": "t"},
    "grill-answer": {"id": "1.6.0", "question": "q1", "key": "A"}, "grill-visual": {"id": "1.6.0", "question": "q1"},
    "grill-message": {"id": "1.6.0", "text": "bonjour"},
    "ask-answer": {"key": "0123456789", "choice": "A"}, "ask-brief": {"key": "0123456789", "note": "n"}, "mail-send": {"to": "tech", "text": "t"},
    "review-answer": {"id": "1.6.0", "finding": "f1", "verdict": "fix"}, "ship-merge": {"id": "1.6.0", "head": "abc1234"}, "pr-verdict": {"id": "1.6.0", "pr": 12, "verdict": "approve"},
    "switch-set": {"name": "pause", "enabled": False}, "line-set": {"line": "improve", "enabled": False}, "wake": {}, "quota-reread": {}, "gh-refresh": {}, "budget-set": {},
    "pace-set": {"pace": "pause"}, "pool-set": {"improve": 2},
    "services-restart": {"units": ["console2"]},
}


@pytest.fixture(autouse=True)
def clean_handlers(monkeypatch):
    monkeypatch.setattr(rc, "HANDLERS", {})
    rel.forget()
    yield
    rel.forget()


@pytest.mark.parametrize("kind", rc.KINDS)
def test_an_unserved_release_command_is_501_with_a_reason_and_writes_nothing(kind):
    before = tree()
    r = post(gw(), {"kind": kind, **SAMPLES[kind]})
    body = r.json()
    assert r.status_code == 501 and body["ok"] is False and body["error"]["code"] == "unsupported"
    assert kind in body["error"]["message"] and "release" in body["error"]["message"]
    assert tree() == before


def test_the_budget_command_says_why_it_will_not_be_served():
    msg = post(gw(), {"kind": "release-plan-budget", **SAMPLES["release-plan-budget"]}).json()["error"]["message"]
    assert "budget par release" in msg


def test_other_kinds_keep_their_answer_and_release_kinds_are_checked_after_access_and_session(monkeypatch):
    assert post(gw(), {"kind": "quota-refresh"}).status_code == 501    # le message générique d'avant
    assert post(gw(session=False), {"kind": "ship-merge", **SAMPLES["ship-merge"]}).status_code == 401
    assert post(gw("203.0.113.9"), {"kind": "ship-merge", **SAMPLES["ship-merge"]}).status_code == 403


def test_nothing_is_announced_while_nothing_is_served():
    view = rel.listing().dump()
    assert "commands" not in view and "commands" in view["unavailable"]


def test_a_registered_handler_is_served_announced_and_forgets_the_cache():
    calls = []
    rc.HANDLERS["ship-merge"] = lambda raw: calls.append(raw) or {"task": raw["id"]}
    rel.forget()
    r = post(gw(), {"kind": "ship-merge", **SAMPLES["ship-merge"]})
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == "1.6.0" and isinstance(r.json()["rev"], int)
    assert calls == [{"kind": "ship-merge", **SAMPLES["ship-merge"]}]
    view = rel.listing().dump()
    assert view["commands"] == ["ship-merge"] and "commands" not in view["unavailable"]
    assert post(gw(), {"kind": "grill-answer", **SAMPLES["grill-answer"]}).status_code == 501   # les autres restent non servis


def test_a_handler_refusal_passes_through_untouched():
    def refuse(raw):
        raise rc.Refused(409, rc.refusal("conflict", "la branche a bougé"))
    rc.HANDLERS["ship-merge"] = refuse
    r = post(gw(), {"kind": "ship-merge", **SAMPLES["ship-merge"]})
    assert r.status_code == 409 and r.json()["error"]["message"] == "la branche a bougé"


def test_the_python_release_commands_match_the_typescript_contract():
    from pathlib import Path
    ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[3])
    ts = (ROOT / "core/console2/contract-guildery/releases.ts").read_text(encoding="utf-8")
    arr = re.search(r"RELEASE_COMMAND_KINDS: readonly ReleaseCommandKind\[\] = \[(.*?)\];", ts, re.S)[1]
    assert tuple(re.findall(r'"([\w-]+)"', arr)) == rc.KINDS
    union = re.search(r"export type ReleaseCommand =(.*?)\n// ", ts, re.S)[1]
    assert tuple(re.findall(r'kind: "([\w-]+)"', union)) == rc.KINDS
    from guildery_gateway import release_models as m
    assert set(m.ReleaseCommandKind.__args__) == set(rc.KINDS)
    verdicts = re.search(r"FINDING_VERDICTS = \[(.*?)\] as const", ts, re.S)[1]
    assert set(re.findall(r'"([\w-]+)"', verdicts)) == set(m.FindingAnswer.model_fields["verdict"].annotation.__args__)


def test_the_review_reader_keeps_follow_up_and_dig_from_the_v1():
    got = {k: finding_answer({"answer": k, "at": "t", "note": " "}) for k in ("fix", "issue", "follow-up", "accept", "dig", "nope")}
    assert {k: (v.verdict if v else None) for k, v in got.items()} == {"fix": "fix", "issue": "issue", "follow-up": "issue", "accept": "accept", "dig": "dig", "nope": None}
    assert finding_answer(None) is None and finding_answer({"answer": "fix"}).note is None
