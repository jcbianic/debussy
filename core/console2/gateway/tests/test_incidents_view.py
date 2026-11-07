"""GET /api/incidents?days&cause&card&board (SUP-12) : les incidents du journal d'événements, une entrée par épisode, listés (les plus récents
d'abord, 200 au plus) et agrégés comme `bin/guildery incidents --json` sur le même état. De simples entrées : aucun cycle de vie."""
import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
from conftest import HOME
from supervision_fixture import seed
from test_commands import restore, tree  # noqa: F401

from guildery_gateway import incidents as inc
from guildery_gateway import models

T0 = datetime(2026, 11, 5, 14, 0, tzinfo=timezone.utc)
ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[3])


@pytest.fixture(autouse=True)
def seeded(monkeypatch, restore):   # noqa: F811
    monkeypatch.setattr(inc, "_now", lambda: T0)
    logs = {p: p.read_bytes() for p in (HOME / "memory/log/events").glob("*.jsonl")}
    yield seed(HOME, T0)
    for p, data in logs.items():
        p.write_bytes(data)


def test_one_entry_per_episode_newest_first(client, seeded):
    s0, _, _, s3 = seeded["cards"]
    r = client.get("/api/incidents")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    body = r.json()
    assert body["days"] == 7 and body["n"] == 3
    assert [(i["card"], i["cause"]) for i in body["list"]] == [(s3, "blocked"), (s0, "restarts-spent"), (s0, "run-silent")]
    first = body["list"][-1]
    assert first["durationS"] == 3000 and first["outcome"] == "moved" and first["detectedBy"] == "tick" and first["at"].endswith("Z")
    assert first["remedies"] == [{"at": first["at"], "by": "tm-self-1", "act": "stop", "run": "r0"}]
    assert {b["key"]: b["n"] for b in body["byCause"]} == {"blocked": 1, "restarts-spent": 1, "run-silent": 1}


def test_the_filters_narrow_the_list_and_the_aggregate(client, seeded):
    s0, _, _, s3 = seeded["cards"]
    assert client.get("/api/incidents?cause=run-silent").json()["n"] == 1
    body = client.get(f"/api/incidents?card={s0}&days=2").json()
    assert body["n"] == 2 and body["days"] == 2 and {i["card"] for i in body["list"]} == {s0}
    assert client.get("/api/incidents?board=self").json()["n"] == 3
    assert client.get("/api/incidents?board=prod").json()["n"] == 0


def test_an_instance_keeps_the_incidents_of_its_custody_inside_each_slot_s_window(client, seeded):
    s0, _, _, s3 = seeded["cards"]
    body = client.get("/api/incidents?instance=tm-self-1").json()
    assert body["n"] == 2 and [(i["card"], i["cause"]) for i in body["list"]] == [(s0, "restarts-spent"), (s0, "run-silent")]
    assert [(i["card"], i["cause"]) for i in client.get("/api/incidents?instance=tm-self-2").json()["list"]] == [(s3, "blocked")]
    # an episode of s3 that began before tm-self-2 took the card is not its own
    early = {"ts": "2026-11-05T14:45:00+01:00", "kind": "incident.card", "v": 2, "episode": f"{s3}:held:20261105T1320", "board": "self",
             "card": s3, "cause": "held", "step": "building", "since": "2026-11-05T13:20:00+01:00", "until": "2026-11-05T14:45:00+01:00",
             "duration_s": 5100, "detected_by": "tick", "remedies": [], "outcome": "moved"}
    with (HOME / "memory/log/events/2026-11-05.jsonl").open("a") as f:
        f.write(json.dumps(early) + "\n")
    assert client.get("/api/incidents").json()["n"] == 4
    assert client.get("/api/incidents?instance=tm-self-2").json()["n"] == 1
    assert client.get("/api/incidents?instance=tm-self-1&cause=run-silent").json()["n"] == 1


@pytest.mark.parametrize("query,field", [("days=0", "days"), ("instance=tm-self-9", "instance"), ("instance=tm-x", "instance"),
                                         ("instance=boardmaster", "instance"), ("days=91", "days"), ("days=x", "days"), ("cause=nope", "cause"),
                                         ("card=../x", "card"), ("board=Self!", "board")])
def test_a_bad_filter_is_refused_with_its_field(client, query, field):
    r = client.get(f"/api/incidents?{query}")
    assert r.status_code == 400 and r.json()["ok"] is False and r.json()["error"]["field"] == field


def test_the_aggregate_is_the_cli_s_on_the_same_home(client):
    from guildery.api.cli import _incidents as cli
    out = io.StringIO()
    cli.main(["--json", "--days", "7"], out, inc.supervision)
    want = json.loads(out.getvalue())
    body = client.get("/api/incidents?days=7").json()
    assert body["n"] == want["n"]
    for name, mine in (("by_cause", body["byCause"]), ("by_step", body["byStep"])):
        assert {b["key"]: {"n": b["n"], "p50_s": b.get("p50S"), "p90_s": b.get("p90S"), "remedied_pct": b["remediedPct"],
                           "outcomes": b["outcomes"], "top_cards": [[c["card"], c["n"]] for c in b["topCards"]]} for b in mine} == want[name]


def test_reading_writes_nothing(client):
    before = tree()
    assert client.get("/api/incidents").status_code == 200
    assert tree() == before


def test_the_typescript_contract_names_the_model_s_fields():
    ts = (ROOT / "core/console2/contract-guildery/supervision.ts").read_text(encoding="utf-8")
    for name in ("IncidentView", "IncidentRemedyView", "IncidentBucketView", "IncidentCardCountView", "IncidentsView"):
        block = re.search(rf"export type {name} = \{{(.*?)\n\}};", ts, re.S)
        assert block, name
        assert set(re.findall(r"^\s+(\w+)\??:", block[1], re.M)) == set(getattr(models, name).model_fields), name
    causes = re.search(r"INCIDENT_CAUSES = \[(.*?)\] as const", ts, re.S)[1]
    from guildery.domain import incidents as rules
    assert tuple(re.findall(r'"([\w-]+)"', causes)) == rules.CAUSES


def test_the_list_is_capped_the_aggregate_counts_them_all(client, monkeypatch):
    monkeypatch.setattr(inc, "LIST_MAX", 2)
    body = client.get("/api/incidents").json()
    assert (body["n"], len(body["list"]), body["truncated"]) == (3, 2, True)
