"""L'aiguillage des commandes de l'extension Guildery de POST /api/command (interrupteurs, machine) : un kind non servi répond 501 « unsupported »
(jamais le 400 du contrat vendu), rien n'est écrit ; un refus du handler passe tel quel ; les kinds de Python sont ceux du contrat TypeScript."""
import re

import pytest
from test_commands import JSON, gw, post, signed_in, tree  # noqa: F401

from guildery_gateway import extension_commands as rc

SAMPLES = {
    "switch-set": {"name": "pause", "enabled": False}, "line-set": {"line": "improve", "enabled": False}, "wake": {}, "quota-reread": {}, "budget-set": {},
    "pace-set": {"pace": "pause"}, "pool-set": {"improve": 2}, "services-restart": {"units": ["console2"]},
}


@pytest.fixture(autouse=True)
def clean_handlers(monkeypatch):
    monkeypatch.setattr(rc, "HANDLERS", {})


@pytest.mark.parametrize("kind", rc.KINDS)
def test_an_unserved_extension_command_is_501_with_a_reason_and_writes_nothing(kind):
    before = tree()
    r = post(gw(), {"kind": kind, **SAMPLES[kind]})
    body = r.json()
    assert r.status_code == 501 and body["ok"] is False and body["error"]["code"] == "unsupported"
    assert kind in body["error"]["message"]
    assert tree() == before


def test_the_scrapped_release_kinds_fall_back_to_the_generic_answer():
    for kind in ("ship-merge", "grill-answer", "release-new", "gh-refresh", "mail-send"):
        assert post(gw(), {"kind": kind}).status_code in (400, 501)


def test_extension_kinds_are_checked_after_access_and_session():
    assert post(gw(session=False), {"kind": "wake"}).status_code == 401
    assert post(gw("203.0.113.9"), {"kind": "wake"}).status_code == 403


def test_a_registered_handler_is_served():
    calls = []
    rc.HANDLERS["wake"] = lambda raw: calls.append(raw) or {"task": "wake"}
    r = post(gw(), {"kind": "wake"})
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == "wake" and isinstance(r.json()["rev"], int)
    assert calls == [{"kind": "wake"}]
    assert post(gw(), {"kind": "pace-set", **SAMPLES["pace-set"]}).status_code == 501   # les autres restent non servis


def test_a_handler_refusal_passes_through_untouched():
    def refuse(raw):
        raise rc.Refused(409, rc.refusal("conflict", "déjà fait"))
    rc.HANDLERS["wake"] = refuse
    r = post(gw(), {"kind": "wake"})
    assert r.status_code == 409 and r.json()["error"]["message"] == "déjà fait"


def test_the_python_extension_commands_match_the_typescript_contract():
    from pathlib import Path
    ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[3])
    ts = (ROOT / "core/console2/contract-guildery/switches.ts").read_text(encoding="utf-8")
    arr = re.search(r"EXTENSION_COMMAND_KINDS: readonly ExtensionCommandKind\[\] = \[(.*?)\];", ts, re.S)[1]
    assert tuple(re.findall(r'"([\w-]+)"', arr)) == rc.KINDS
    union = re.search(r"export type ExtensionCommand =(.*?)\n// ", ts, re.S)[1]
    assert tuple(re.findall(r'kind: "([\w-]+)"', union)) == rc.KINDS
