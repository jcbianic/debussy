"""`compare`: two windows side by side, a verdict per name by a fixed rule printed in the document."""

import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from debussy import timing

D = datetime.datetime(2026, 11, 24, 10, 0, tzinfo=datetime.UTC)
FIELDS = {
    1: SimpleNamespace(
        envelope={"schema", "rule", "before", "after", "rows"},
        side={"from", "to", "resolution", "versions", "mixed_versions"},
        row={
            "kind", "name", "n_before", "n_after", "mean_ratio", "p95_before_ms", "p95_after_ms",
            "statements_per_call_before", "statements_per_call_after", "verdict",
        },
    )
}  # fmt: skip
BEFORE = (D, D + datetime.timedelta(minutes=10))
AFTER = (D + datetime.timedelta(hours=1), D + datetime.timedelta(hours=1, minutes=10))


class Clock:
    at = D.timestamp()

    def __call__(self) -> float:
        return self.at


def write(
    folder: Path,
    side: tuple[datetime.datetime, datetime.datetime],
    name: str,
    n: int,
    mean: float,
    version: str = "v1",
    statements: int = 0,
) -> None:
    clock = Clock()
    clock.at = side[0].timestamp()
    recorder = timing.wire(folder, version=version, clock=clock)
    for _ in range(n):
        recorder.record("route", name, mean, SimpleNamespace(elapsed=mean, waited=0.0, held=0.0, statements=statements))
    recorder.flush()


def verdict_of(tmp_path: Path, n_before: int, n_after: int, before: float, after: float) -> dict[str, Any]:
    folder = tmp_path / "timings"
    write(folder, BEFORE, "GET /a", n_before, before)
    write(folder, AFTER, "GET /a", n_after, after)
    return next(r for r in timing.compare(folder, before=BEFORE, after=AFTER)["rows"] if r["name"] == "GET /a")


@pytest.mark.parametrize(("after", "expected"), [(0.008, "better"), (0.0081, "same"), (0.0125, "worse"), (0.0124, "same")])
def test_the_verdict_follows_the_rule_at_its_edges(tmp_path, after, expected):
    row = verdict_of(tmp_path, 30, 30, 0.010, after)
    assert row["verdict"] == expected and row["n_before"] == 30 and row["n_after"] == 30


def test_thin_wins_over_the_other_verdicts(tmp_path):
    row = verdict_of(tmp_path, 29, 100, 0.010, 0.001)
    assert row["verdict"] == "thin" and row["mean_ratio"] == pytest.approx(0.1)


def test_a_name_on_one_side_only_is_thin_with_no_ratio(tmp_path):
    folder = tmp_path / "timings"
    write(folder, BEFORE, "GET /gone", 50, 0.01)
    write(folder, AFTER, "GET /new", 50, 0.01)
    rows = {r["name"]: r for r in timing.compare(folder, before=BEFORE, after=AFTER)["rows"]}
    assert rows["GET /gone"]["verdict"] == rows["GET /new"]["verdict"] == "thin"
    assert rows["GET /gone"]["mean_ratio"] is None and rows["GET /gone"]["p95_after_ms"] is None
    assert rows["GET /new"]["n_before"] == 0 and rows["GET /new"]["p95_before_ms"] is None


def test_compare_gives_the_statements_per_call_of_each_side(tmp_path):
    folder = tmp_path / "timings"
    write(folder, BEFORE, "GET /a", 40, 0.01, statements=21)
    write(folder, AFTER, "GET /a", 40, 0.01, statements=3)
    row = timing.compare(folder, before=BEFORE, after=AFTER)["rows"][0]
    assert (row["statements_per_call_before"], row["statements_per_call_after"]) == (21.0, 3.0)


def test_the_document_prints_its_rule_and_its_sides_and_flags_mixed_versions(tmp_path):
    folder = tmp_path / "timings"
    write(folder, BEFORE, "GET /a", 30, 0.01, "v1")
    write(folder, BEFORE, "GET /a", 30, 0.01, "v2")
    write(folder, AFTER, "GET /a", 30, 0.01, "v3")
    doc = timing.compare(folder, before=BEFORE, after=AFTER)
    assert doc["rule"] == "better if mean ratio <= 0.8, worse if >= 1.25, same otherwise; thin if n < 30 on either side"
    assert doc["before"]["mixed_versions"] is True and doc["before"]["versions"] == ["v1", "v2"]
    assert doc["after"]["mixed_versions"] is False and doc["after"]["resolution"] == "minute"
    assert doc["before"]["from"].endswith("Z")


def test_the_schema_of_compare_is_frozen_until_schema_changes(tmp_path):
    folder = tmp_path / "timings"
    write(folder, BEFORE, "GET /a", 30, 0.01)
    write(folder, AFTER, "GET /a", 30, 0.01)
    doc = timing.compare(folder, before=BEFORE, after=AFTER)
    fields = FIELDS[doc["schema"]]
    assert set(doc) == fields.envelope
    assert set(doc["before"]) == set(doc["after"]) == fields.side
    assert all(set(r) == fields.row for r in doc["rows"])
