"""GET /api/supervision (SUP-12) : le panneau Supervision, lu par guildery.service.supervision_board.SupervisionBoard sur l'état factice
semé par supervision_fixture.seed. Des instants seulement, aucun âge (la console le calcule) ; rien n'est écrit."""
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
from conftest import HOME
from supervision_fixture import seed, seed_activity
from test_commands import restore, tree  # noqa: F401

from guildery_gateway import models
from guildery_gateway import supervision as sup

T0 = datetime(2026, 11, 5, 14, 0, tzinfo=timezone.utc)
ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[3])


@pytest.fixture(autouse=True)
def seeded(monkeypatch, restore):   # noqa: F811 (après `restore` : tout ce que la graine ajoute est retiré ensuite)
    monkeypatch.setattr(sup, "_now", lambda: T0)
    monkeypatch.setenv("SUP_WAKE", "off")   # le mode de la graine, quel que soit celui de guildery.conf
    monkeypatch.setenv("SUP_BM", "off")   # idem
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
    assert body["boardMaster"]["state"] == "absent" and body["boardMaster"]["mode"] == "off" and body["boardMaster"]["failures"] == 0
    assert not any(k.lower().endswith(("age", "ages", "agemin")) for k in _keys(body))


def test_costs_wakes_classes_episodes_threads_report_and_asides(client, seeded):
    body = client.get("/api/supervision").json()
    _, s1, _, s3 = seeded["cards"]
    assert body["costs"] == [{"family": "tm-self", "spentUsd": 0.42, "capUsd": 5}, {"family": "boardmaster", "spentUsd": 0, "capUsd": 6}]
    tm1 = body["instances"][0]
    assert tm1["wake"]["run"] == "w-tm1" and tm1["wake"]["status"] == "done" and tm1["wake"]["wakesToday"] == 2
    slot = next(s for s in tm1["slots"] if s["card"] == s1)
    assert slot["cardClass"] == "run-silent" and [e["cause"] for e in slot["episodes"]] == ["run-silent"] and slot["classSince"].endswith("Z")
    assert [(m["from"], m["state"]) for m in tm1["threads"]] == [("director", "read"), ("tm-self-1", "reply"), ("director", "pending")]
    assert "bin/test" in tm1["memo"]["text"]
    bm = body["boardMaster"]
    assert bm["report"]["text"].startswith("Rien d'urgent") and bm["tellDirector"][0]["text"].startswith(s3)
    assert [a["q"] for a in body["asides"]] == ["Et le sous-agent ?", "Que fait bin/test ?"] and body["asides"][0]["costUsd"] == 0.02


@pytest.fixture()
def activity(seeded):
    """seed_activity on top of seed(); every file it appends to is put back as it was (the state is shared by the whole session)."""
    before = {p: p.read_bytes() for p in HOME.rglob("*") if p.is_file()}
    yield seed_activity(HOME, T0)
    for p, data in before.items():
        if p.read_bytes() != data:
            p.write_bytes(data)


def test_a_slot_carries_its_card_s_last_taskmaster_note(client, seeded):
    s0, s1, s2, _ = seeded["cards"]
    assert "lastNote" not in client.get("/api/supervision").json()["instances"][0]["slots"][1]   # seed() alone: no journal


def test_a_slot_s_last_note_is_served(client, seeded, activity):
    s0, s1, s2, _ = seeded["cards"]
    tm1 = next(i for i in client.get("/api/supervision").json()["instances"] if i["id"] == "tm-self-1")
    slots = {s["card"]: s for s in tm1["slots"]}
    assert slots[s0]["lastNote"]["topic"] == "diagnosis" and slots[s0]["lastNote"]["by"] == "tm-self-1"
    assert slots[s1]["lastNote"]["topic"] == "escalated" and slots[s1]["lastNote"]["at"].endswith("Z")
    assert slots[s1]["lastNote"]["text"].startswith("port 8910") and "lastNote" not in slots[s2]


def test_a_supervisor_s_detail_is_served_in_camel_case_with_z_instants(client, activity):
    # the values are the service's (tests/guildery/test_supervision_board.py, on a home of its own); here, their wire form
    svc = sup.board().instance("tm-self-1")
    r = client.get("/api/supervision/instances/tm-self-1")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    d = r.json()
    assert d["id"] == "tm-self-1" and d["at"] == "2026-11-05T14:00:00Z"
    assert d["spentToday"] == {"wakesUsd": svc["spent_today"]["wakes_usd"], "asidesUsd": svc["spent_today"]["asides_usd"]}
    assert [a["verb"] for a in d["actions"]] == [a["verb"] for a in svc["actions"]] and d["actions"][0]["at"].endswith("Z")
    nudge = next(a for a in d["actions"] if a["verb"] == "nudge")
    assert nudge["result"].startswith("refused: ") and "costUsd" not in nudge
    wakes = {w["run"]: w for w in d["wakes"]}
    assert wakes["w-tm1"]["reason"].startswith("changed:") and wakes["w-tm1"]["startedAt"].endswith("Z") and wakes["w-tm1a"]["costUsd"] == 0.15
    assert [n["topic"] for n in d["notes"]] == ["escalated", "diagnosis"] and [a["costUsd"] for a in d["asides"]][-2:] == [0.02, 0.03]
    assert "postmortem" not in d


@pytest.mark.parametrize("iid,status", [("tm-self-9", 404), ("tm-x", 400), ("tm-self-1.json", 400), ("TM-SELF-1", 400)])
def test_a_bad_supervisor_id_is_400_an_unknown_one_404(client, iid, status):
    r = client.get(f"/api/supervision/instances/{iid}")
    assert r.status_code == status and r.json()["ok"] is False
    if status == 400:
        assert r.json()["error"]["field"] == "id"


def test_reading_a_detail_writes_nothing(client, activity):
    before = tree()
    assert client.get("/api/supervision/instances/tm-self-1").status_code == 200
    assert tree() == before


def test_the_board_master_is_off_under_the_default_sup_bm_and_says_its_mode(client, monkeypatch):
    """Revue 3, S2.3 : son prompt est livré ; sous SUP_BM=off (le défaut) personne ne le réveille, la console ne le dit pas « au repos »."""
    (HOME / "core/prompts").mkdir(parents=True, exist_ok=True)
    (HOME / "core/prompts/boardmaster.md").write_text("Tu es le Board Master.\n")
    bm = client.get("/api/supervision").json()["boardMaster"]
    assert (bm["state"], bm["mode"]) == ("off", "off")
    monkeypatch.setenv("SUP_BM", "dry")
    bm = client.get("/api/supervision").json()["boardMaster"]
    assert (bm["state"], bm["mode"]) == ("idle", "dry")


def test_an_unreadable_registry_file_is_served_in_custody_faults(client):
    # revue 3 S3.2 : le fichier que la garde met de côté est dit à la console
    assert client.get("/api/supervision").json()["custodyFaults"] == []
    (HOME / "runtime/supervision/tm/tm-self-3.json").write_text("{garbage")
    body = client.get("/api/supervision").json()
    assert body["custodyFaults"] == ["tm-self-3.json"] and [i["id"] for i in body["instances"]] == ["tm-self-1", "tm-self-2"]


def test_reading_writes_nothing(client):
    before = tree()
    assert client.get("/api/supervision").status_code == 200
    assert tree() == before


def test_the_typescript_contract_names_the_model_s_fields():
    """Dérive : chaque type de contract-guildery/supervision.ts a les champs du modèle du même nom."""
    ts = (ROOT / "core/console2/contract-guildery/supervision.ts").read_text(encoding="utf-8")
    for name in ("SupervisionView", "SupervisionInstanceView", "SupervisionSlotView", "SupervisionEpisodeView", "SupervisionWakeView",
                 "SupervisionMemoView", "SupervisionMessageView", "SupervisionCostView", "BoardMasterView", "BoardMasterReportView",
                 "SupervisionToldView", "SupervisionAsideView", "SupervisionNoteView", "SupervisorDetailView", "SupervisorActionView",
                 "SupervisorWakeRecordView", "SupervisorNoteLineView", "SupervisorAsideLineView", "SupervisorSpendView"):
        block = re.search(rf"export type {name} = \{{(.*?)\n\}};", ts, re.S)
        assert block, name
        fields = {f.alias or n for n, f in getattr(models, name).model_fields.items()}
        assert set(re.findall(r"^\s+(\w+)\??:", block[1], re.M)) == fields, name


def _keys(d):
    if isinstance(d, dict):
        for k, v in d.items():
            yield k
            yield from _keys(v)
    elif isinstance(d, list):
        for v in d:
            yield from _keys(v)
