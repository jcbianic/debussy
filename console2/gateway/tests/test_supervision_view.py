"""GET /api/supervision (SUP-12) : le panneau Supervision, lu par guildery.service.supervision_board.SupervisionBoard sur l'état factice
semé par supervision_fixture.seed. Des instants seulement, aucun âge (la console le calcule) ; rien n'est écrit."""
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
from conftest import HOME
from supervision_fixture import seed
from test_commands import restore, tree  # noqa: F401

from guildery_gateway import models
from guildery_gateway import supervision as sup

T0 = datetime(2026, 11, 5, 14, 0, tzinfo=timezone.utc)
ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(autouse=True)
def seeded(monkeypatch, restore):   # noqa: F811 (après `restore` : tout ce que la graine ajoute est retiré ensuite)
    monkeypatch.setattr(sup, "_now", lambda: T0)
    monkeypatch.delenv("SUP_WAKE", raising=False)
    logs = {p: p.read_bytes() for p in (HOME / "memory/log/events").glob("*.jsonl")}   # la graine ajoute au journal du jour
    yield seed(HOME, T0)
    for p, data in logs.items():
        p.write_bytes(data)


def test_the_overview_is_served_with_instants_only(client, seeded):
    r = client.get("/api/supervision")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    body = r.json()
    assert body["at"] == "2026-11-05T14:00:00Z" and body["mode"] == "off" and "paused" not in body
    assert body["down"] == ["tm-self-2"]
    assert [(i["id"], i["failures"], i["down"]) for i in body["instances"]] == [("tm-self-1", 0, False), ("tm-self-2", 2, True)]
    s0, s1, s2, _ = seeded["cards"]
    slots = body["instances"][0]["slots"]
    assert [s["card"] for s in slots] == [s0, s1, s2] and slots[0]["outcome"] == "landed" and slots[0]["endedAt"].endswith("Z")
    assert "outcome" not in slots[1]
    assert body["boardMaster"] == {"state": "absent", "failures": 0}
    assert not any(k.lower().endswith(("age", "ages", "agemin")) for k in _keys(body))


def test_reading_writes_nothing(client):
    before = tree()
    assert client.get("/api/supervision").status_code == 200
    assert tree() == before


def test_the_typescript_contract_names_the_model_s_fields():
    """Dérive : chaque type de contract-guildery/supervision.ts a les champs du modèle du même nom."""
    ts = (ROOT / "console2/contract-guildery/supervision.ts").read_text(encoding="utf-8")
    for name in ("SupervisionView", "SupervisionInstanceView", "SupervisionSlotView", "BoardMasterView"):
        block = re.search(rf"export type {name} = \{{(.*?)\n\}};", ts, re.S)
        assert block, name
        assert set(re.findall(r"^\s+(\w+)\??:", block[1], re.M)) == set(getattr(models, name).model_fields), name


def _keys(d):
    if isinstance(d, dict):
        for k, v in d.items():
            yield k
            yield from _keys(v)
    elif isinstance(d, list):
        for v in d:
            yield from _keys(v)
