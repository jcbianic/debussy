"""The post-mortems' real wiring, writer to wire (SUP-16 × SUP-17): reports written by the real writers (postmortem_sample.py on
guildery.service.postmortems), read through the gateway's own endpoints, and their exact JSON. That JSON is the console's sample
(core/console2/app/utils/postmortems.sample.json), which app/utils/postmortems.test.ts feeds through the tab's parsing and model: a field
renamed on either side breaks one of the two tests. PM_SAMPLE_WRITE=1 writes the sample again instead of comparing it."""
import json
import os
import shutil
import tempfile
from pathlib import Path

import pytest
from conftest import HOME
from postmortem_sample import seed
from test_commands import restore  # noqa: F401

from guildery.service.postmortems import DIR

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[3])
SAMPLE = ROOT / "core/console2/app/utils/postmortems.sample.json"


@pytest.fixture()
def written(restore):   # noqa: F811
    assert not any((HOME / DIR).glob("*")) if (HOME / DIR).exists() else True, "another test left post-mortems behind"
    scratch = Path(tempfile.mkdtemp(prefix="pm-sample-"))
    try:
        ids = seed(scratch)
        (HOME / DIR).mkdir(parents=True, exist_ok=True)
        for f in (scratch / DIR).iterdir():
            shutil.copy(f, HOME / DIR / f.name)
    finally:
        shutil.rmtree(scratch, True)
    yield ids


def captured(client) -> dict:
    get = lambda path: client.get(path)   # noqa: E731
    out = {"list": get("/api/postmortems").json(), "byInstance": get("/api/postmortems?instance=tm-self-4").json(),
           "rollups": get("/api/postmortems?kind=bm").json(), "detail": {}}
    for id in ("tm-self-4", "tm-self-5", "tm-self-9", "bm-1"):
        r = get(f"/api/postmortems/{id}")
        assert r.status_code == 200, id
        out["detail"][id] = r.json()
    missing = get("/api/postmortems/tm-self-1")
    out["notFound"] = {"status": missing.status_code, "body": missing.json()}
    return out


def test_the_real_writers_through_the_endpoints_are_the_console_s_sample(client, written):
    assert written == ["tm-self-4", "tm-self-5", "tm-self-6", "tm-self-7", "tm-self-8", "tm-self-9", "bm-1"]
    got = captured(client)
    if os.environ.get("PM_SAMPLE_WRITE"):
        SAMPLE.write_text(json.dumps(got, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    assert got == json.loads(SAMPLE.read_text(encoding="utf-8"))


def test_the_list_and_the_instance_filter_say_what_the_tab_reads(client, written):
    body = client.get("/api/postmortems").json()
    assert (body["n"], "truncated" in body) == (7, False)
    assert [d["id"] for d in body["list"]] == ["bm-1", "tm-self-9", "tm-self-8", "tm-self-7", "tm-self-6", "tm-self-5", "tm-self-4"]
    tm4 = body["list"][-1]
    assert tm4 == {"id": "tm-self-4", "kind": "tm", "status": "judged", "instance": "tm-self-4", "factsAt": "2026-11-02T17:05:00Z",
                   "judgedAt": "2026-11-02T17:15:00Z", "sealedAt": "2026-11-02T17:15:00Z", "periodFrom": "2026-11-02T08:00:00Z",
                   "periodTo": "2026-11-02T17:00:00Z", "cards": 3, "landed": 2, "episodes": 3, "causes": ["blocked", "run-silent"],
                   "outcomes": ["close", "landed"], "findings": 4, "judged": True}
    assert {d["id"]: d["status"] for d in body["list"]}["tm-self-5"] == "facts-only"
    assert {d["id"]: d["status"] for d in body["list"]}["tm-self-9"] == "facts"
    # the instance filter: its own report and the roll-up that covers it, nothing else
    assert [d["id"] for d in client.get("/api/postmortems?instance=tm-self-4").json()["list"]] == ["bm-1", "tm-self-4"]
    bm = body["list"][0]
    assert (bm["covers"], bm["periodFrom"], bm["periodTo"], "instance" in bm) == (
        ["tm-self-4", "tm-self-5", "tm-self-6", "tm-self-7", "tm-self-8"], "2026-11-02T08:00:00Z", "2026-11-02T21:00:00Z", False)


def test_one_report_is_its_summary_its_document_as_written_and_its_markdown(client, written):
    body = client.get("/api/postmortems/tm-self-4").json()
    assert sorted(body) == ["doc", "md", "summary"]
    assert body["doc"] == json.loads((HOME / DIR / "tm-self-4.json").read_text())
    assert body["doc"]["judgment"]["worked"][0] == {"text": "The nudge moved the silent run on 2026-11-02-pm-a within the hour",
                                                    "evidence": ["f1"]}
    assert body["md"].startswith("# Post-mortem tm-self-4 · 2026-11-02 → 2026-11-02 · judged")
    assert client.get("/api/postmortems/tm-self-5").json()["doc"]["sealed_why"] == "no judgment in time"
    missing = client.get("/api/postmortems/tm-self-1")
    assert (missing.status_code, missing.json()["error"]["code"]) == (404, "not-found")
