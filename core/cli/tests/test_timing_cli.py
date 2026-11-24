"""`debussy timing top`: the relevé of the gateway, as the JSON of schema 1 or as a table."""

import datetime
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from debussy import timing
from debussy.kernel.settings import Settings
from debussy_cli import wiring
from debussy_cli.timing import tree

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


def test_compare_json_sets_two_windows_side_by_side(cli, recorded):
    r = cli(
        "timing",
        "compare",
        "--json",
        "--before",
        "2020-01-01T00:00:00Z..2020-01-02T00:00:00Z",
        "--after",
        "2020-01-03T00:00:00Z..2030-01-01T00:00:00Z",
    )
    assert r.exit_code == 0
    doc = json.loads(r.output)
    assert doc["schema"] == 1 and doc["before"]["resolution"] == "minute"
    assert [(x["name"], x["n_before"], x["n_after"], x["verdict"]) for x in doc["rows"] if x["kind"] == "route"] == [
        ("GET /cards/{card_id}", 0, 1, "thin")
    ]


def test_compare_prints_a_table_with_the_rule_without_json(cli, recorded):
    r = cli(
        "timing",
        "compare",
        "--before",
        "2020-01-01T00:00:00Z..2020-01-02T00:00:00Z",
        "--after",
        "2020-01-03T00:00:00Z..2030-01-01T00:00:00Z",
    )
    assert r.exit_code == 0
    assert "thin if n < 30" in r.output and "VERDICT" in r.output and "GET /cards/{card_id}" in r.output


def test_a_window_that_is_not_two_times_is_invalid(cli, recorded):
    assert (
        cli("timing", "compare", "--before", "2020-01-01T00:00:00Z", "--after", "2020-01-03T00:00:00Z..2030-01-01T00:00:00Z").exit_code == 2
    )
    assert cli("timing", "compare", "--before", "x..y", "--after", "2020-01-03T00:00:00Z..2030-01-01T00:00:00Z").exit_code == 2


def test_compare_describes_every_json_field_and_the_rule_in_its_help(cli):
    help_ = " ".join(cli("timing", "compare", "-h").output.split())
    fields = ["schema", "rule", "before", "after", "from", "to", "resolution", "versions", "mixed_versions", "n_before", "n_after",
              "mean_ratio", "p95_before_ms", "p95_after_ms", "statements_per_call_before", "statements_per_call_after", "verdict",
              "better", "worse", "same", "thin", "30", "0.8", "1.25", "hour"]  # fmt: skip
    assert [f for f in fields if f not in help_] == []


# --- the commands themselves, timed by `main()` (card 162, T3) ---


@pytest.fixture
def served(world, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """`run(*argv)` is `main()` as the shell calls it, on the world's bricks and a runtime of its own: its exit code, its output and its error."""
    import sys

    from debussy_cli import app as debussy_app
    from debussy_cli import relay

    runtime = tmp_path / "runtime"
    monkeypatch.setattr(wiring, "settings", lambda: Settings(home=None, runtime=runtime))
    monkeypatch.setattr(wiring, "debussy", lambda s=None: world.debussy)
    monkeypatch.setattr(relay, "handover", lambda argv: None)
    monkeypatch.delenv("DEBUSSY_SESSION_ID", raising=False)

    def run(*argv: str) -> tuple[int, str, str]:
        monkeypatch.setattr(sys, "argv", ["debussy", *argv])
        code = 0
        try:
            debussy_app.main()
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
        return code, "", ""

    run.runtime = runtime  # type: ignore[attr-defined]
    return run


def commands(runtime: Path) -> dict[str, dict[str, Any]]:
    now = datetime.datetime.now(datetime.UTC)
    start, end = now - datetime.timedelta(minutes=5), now + datetime.timedelta(minutes=1)
    rows = timing.top(runtime / "timings", start=start, end=end, by="command", commands=tree())["rows"]
    return {r["name"]: r for r in rows}


def test_a_command_is_recorded_under_its_resolved_name_with_where_its_code_is_and_never_its_arguments(served, world, capfd):
    world.add_board("self", "draft")
    served("card", "create", "--title", "Secret title", "--board", "self", "--state", "draft")
    capfd.readouterr()
    served("card", "show", "--id", "1", "--json")
    out = capfd.readouterr()
    found = commands(served.runtime)
    assert found["card show"]["calls"] == 1 and found["card show"]["where"].startswith("debussy_cli/card.py::")
    assert found["card show"]["wait_share"] is None and found["card show"]["statements_per_call"] is None
    files = "".join(p.read_text() for p in (served.runtime / "timings").glob("*.jsonl"))
    assert "Secret" not in files and '"1"' not in files and "--id" not in files
    assert "Secret title" in out.out and out.err == ""  # the command's own output is untouched


def test_a_command_that_exits_with_3_counts_an_error(served, world):
    assert served("card", "state", "--id", "99", "--to", "draft")[0] == 1  # not found
    world.add_board("self", "draft", "on-hold")
    served("card", "create", "--title", "X", "--board", "self", "--state", "draft")
    served("card", "archive", "--id", "1")
    assert served("card", "state", "--id", "1", "--to", "draft")[0] == 3
    assert commands(served.runtime)["card state"]["errors"] == 2
    assert commands(served.runtime)["card state"]["calls"] == 2


def test_a_mistyped_verb_is_recorded_under_its_noun_alone(served):
    assert served("card", "shwo", "--id", "1")[0] != 0
    assert "card" in commands(served.runtime) and "card shwo" not in commands(served.runtime)


def test_a_root_verb_and_a_command_that_resolves_to_nothing(served):
    served("whoami")
    served("--no-such-option")
    found = commands(served.runtime)
    assert found["whoami"]["where"] == "debussy_cli/app.py::whoami" and "(none)" in found


def test_start_is_never_recorded(served, monkeypatch):
    from debussy_cli import start as start_module

    monkeypatch.setattr(start_module, "start", lambda *a, **k: None, raising=False)
    served("start", "--help")
    assert "start" not in commands(served.runtime)


def test_without_an_instance_nothing_is_written_and_the_output_is_as_it_was(served, world, monkeypatch, tmp_path, capfd):
    from debussy.kernel.errors import invalid

    def nowhere() -> Settings:
        raise invalid("NO_INSTANCE", "no instance here")

    world.add_board("self", "draft")
    served("card", "create", "--title", "X", "--board", "self", "--state", "draft")
    capfd.readouterr()
    served("card", "show", "--id", "1")
    expected = capfd.readouterr()
    shutil.rmtree(served.runtime, ignore_errors=True)
    monkeypatch.setattr(wiring, "settings", nowhere)
    served("card", "show", "--id", "1")
    got = capfd.readouterr()
    assert (got.out, got.err) == (expected.out, expected.err) and not served.runtime.exists()


def test_by_keeps_one_kind_with_the_same_schema_in_top_and_compare(cli, tmp_path, monkeypatch):
    runtime = tmp_path / "runtime"
    monkeypatch.setattr(wiring, "settings", lambda: Settings(home=None, runtime=runtime))
    recorder = timing.wire(runtime / "timings", version="0.1.0@abc")
    recorder.record("route", "GET /cards/{card_id}", 0.02)
    recorder.record("step", "sessions", 0.03)
    recorder.record("command", "card show", 0.04)
    recorder.flush()
    docs = {kind: json.loads(cli("timing", "top", "--json", "--by", kind).output) for kind in ("route", "step", "command")}
    assert {k: {r["kind"] for r in d["rows"]} for k, d in docs.items()} == {k: {k} for k in docs}
    assert len({tuple(d) for d in docs.values()}) == 1
    assert docs["command"]["rows"][0]["wait_share"] is None and docs["command"]["rows"][0]["where"] == "debussy_cli/card.py::show"
    assert docs["step"]["rows"][0]["where"] == "debussy/build.py::Debussy.sweep"
    window = ("--before", "2020-01-01T00:00:00Z..2020-01-02T00:00:00Z", "--after", "2020-01-03T00:00:00Z..2030-01-01T00:00:00Z")
    both = json.loads(cli("timing", "compare", "--json", "--by", "step", *window).output)
    assert {r["kind"] for r in both["rows"]} == {"step"}
    assert cli("timing", "top", "--by", "nonsense").exit_code == 2
    assert cli("timing", "compare", "--by", "nonsense", *window).exit_code == 2
