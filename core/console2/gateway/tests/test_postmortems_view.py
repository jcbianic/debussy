"""GET /api/postmortems?kind&instance&cause&since et GET /api/postmortems/{id} (SUP-17) : les post-mortems des task-masters et les
rapports du Board Master, listés (les faits les plus récents d'abord) ou un seul (son JSON et son markdown). Lecture seule."""
import json
import re
from pathlib import Path

import pytest
from conftest import HOME
from test_commands import restore, tree  # noqa: F401

from guildery_gateway import postmortems as pm

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[3])
DIR = HOME / "memory/log/supervision/postmortems"


def report(id: str, day: int, causes=(), outcomes=("landed",), kind="tm", covers=(), status="facts-only", judgment=None) -> dict:
    at = f"2026-11-{day:02d}T10:00:00+01:00"
    return {"v": 1, "kind": kind, "id": id, **({"instance": id} if kind == "tm" else {"covers": list(covers)}), "status": status,
            "facts_at": at, "judged_at": at if judgment else None, "sealed_at": at, "metrics": {"cards": 5, "landed": 4, "episodes": 2},
            "findings": [{"id": "f1", "kind": "worked_less", "rule": "wake-failed", "text": "1 of 2 wakes failed", "evidence": ["R1"]}],
            "judgment": judgment, "index": {"causes": list(causes), "outcomes": list(outcomes), "period": [at, at]}}


@pytest.fixture(autouse=True)
def seeded(restore):   # noqa: F811
    DIR.mkdir(parents=True, exist_ok=True)
    for doc in (report("tm-self-1", 3, ["run-silent"]),
                report("tm-self-2", 4, ["blocked"], ["landed", "close"], status="judged",
                       judgment={"by": "tm-self-2", "run": "R9", "worked": [{"text": "ok", "evidence": ["f1"]}], "worked_less": [],
                                 "lessons": [], "suggestions": []}),
                report("bm-1", 6, ["run-silent"], kind="bm", covers=["tm-self-1", "tm-self-2"])):
        (DIR / f"{doc['id']}.json").write_text(json.dumps(doc))
    (DIR / "tm-self-1.md").write_text("# Post-mortem tm-self-1\n")
    yield


def test_the_list_newest_first_with_the_status_badge(client):
    r = client.get("/api/postmortems")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    body = r.json()
    assert body["n"] == 3 and [d["id"] for d in body["list"]] == ["bm-1", "tm-self-2", "tm-self-1"]
    tm1 = body["list"][2]
    assert tm1 == {"id": "tm-self-1", "kind": "tm", "status": "facts-only", "instance": "tm-self-1", "factsAt": "2026-11-03T09:00:00Z",
                   "sealedAt": "2026-11-03T09:00:00Z", "periodFrom": "2026-11-03T09:00:00Z", "periodTo": "2026-11-03T09:00:00Z",
                   "cards": 5, "landed": 4, "episodes": 2, "causes": ["run-silent"], "outcomes": ["landed"], "findings": 1, "judged": False}
    assert (body["list"][1]["judged"], body["list"][0]["covers"]) == (True, ["tm-self-1", "tm-self-2"])


def test_the_filters(client):
    ids = lambda q: [d["id"] for d in client.get(f"/api/postmortems?{q}").json()["list"]]   # noqa: E731
    assert ids("kind=tm&cause=run-silent") == ["tm-self-1"]
    assert ids("instance=tm-self-2") == ["bm-1", "tm-self-2"]
    assert ids("since=2026-11-04") == ["bm-1", "tm-self-2"]


@pytest.mark.parametrize("query,field", [("kind=x", "kind"), ("instance=boardmaster", "instance"), ("cause=nope", "cause"),
                                         ("since=hier", "since")])
def test_a_bad_filter_is_refused_with_its_field(client, query, field):
    r = client.get(f"/api/postmortems?{query}")
    assert r.status_code == 400 and r.json()["error"]["field"] == field


def test_one_report_its_json_and_markdown_and_an_unknown_one_is_404(client):
    body = client.get("/api/postmortems/tm-self-1").json()
    assert body["summary"]["id"] == "tm-self-1" and body["md"] == "# Post-mortem tm-self-1\n"
    assert body["doc"] == json.loads((DIR / "tm-self-1.json").read_text())
    assert client.get("/api/postmortems/bm-1").json()["md"].startswith("# Post-mortem bm-1 · 2026-11-06 → 2026-11-06 · facts-only")
    for bad in ("tm-self-9", "nope"):
        assert client.get(f"/api/postmortems/{bad}").status_code == 404


def test_reading_writes_nothing(client):
    before = tree()
    assert client.get("/api/postmortems").status_code == 200
    assert client.get("/api/postmortems/bm-1").status_code == 200
    assert tree() == before


def test_the_typescript_contract_names_the_model_s_fields():
    ts = (ROOT / "core/console2/contract-guildery/postmortems.ts").read_text(encoding="utf-8")
    for name in ("PostmortemSummaryView", "PostmortemsView", "PostmortemDetailView"):
        block = re.search(rf"export type {name} = \{{(.*?)\n\}};", ts, re.S)
        assert block, name
        assert set(re.findall(r"^\s+(\w+)\??:", block[1], re.M)) == set(getattr(pm, name).model_fields), name
