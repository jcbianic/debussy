"""`debussy timing top`: the relevé of the gateway, as the JSON of schema 1 or as a table."""

import json
from pathlib import Path

import pytest

from debussy import timing
from debussy.kernel.settings import Settings
from debussy_cli import wiring

HEADER = ["KIND", "NAME", "CALLS", "TOTAL_S", "MEAN_MS", "P95_MS", "ERR", "WAIT", "HELD", "OUT", "WHERE"]


@pytest.fixture
def recorded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    runtime = tmp_path / "runtime"
    monkeypatch.setattr(wiring, "settings", lambda: Settings(home=None, runtime=runtime))
    recorder = timing.wire(runtime / "timings", version="0.1.0@abc")
    recorder.record("route", "GET /cards/{card_id}", 0.02)
    recorder.flush()
    return runtime


def test_top_json_is_a_document_of_schema_1_with_a_row_per_name(cli, recorded):
    r = cli("timing", "top", "--json")
    assert r.exit_code == 0
    doc = json.loads(r.output)
    assert doc["schema"] == 1 and [x["name"] for x in doc["rows"] if x["kind"] == "route"] == ["GET /cards/{card_id}"]


def test_top_prints_a_table_with_its_header_without_json(cli, recorded):
    r = cli("timing", "top")
    assert r.exit_code == 0
    assert r.output.splitlines()[1].split() == HEADER
    assert "GET /cards/{card_id}" in r.output


def test_a_window_is_from_to_or_since_and_a_bad_one_is_invalid(cli, recorded):
    assert json.loads(cli("timing", "top", "--json", "--since", "2d").output)["rows"]
    assert json.loads(cli("timing", "top", "--json", "--from", "2020-01-01T00:00:00Z", "--to", "2020-01-02T00:00:00Z").output)["rows"] == []
    assert cli("timing", "top", "--since", "soon").exit_code == 2
    assert cli("timing", "top", "--from", "yesterday").exit_code == 2
    assert cli("timing", "top", "--since", "1h", "--from", "2020-01-01T00:00:00Z").exit_code == 2


def test_top_describes_every_json_field_in_its_help(cli):
    help_ = cli("timing", "top", "-h").output
    fields = ["schema", "resolution", "mixed_versions", "truncated", "total_s", "mean_ms", "p50_ms", "p95_ms", "max_ms", "errors",
              "wait_share", "held_share", "outside_share", "statements_per_call", "where", "versions", "slowest", "null"]  # fmt: skip
    assert [f for f in fields if f not in " ".join(help_.split())] == []
