"""Concordance de pr_stage avec prStage de la v1 : les cas de tests/fixtures/pr_stage_cases.json, figés sur son app.js avant son retrait."""
import json
from pathlib import Path

import pytest

from guildery_gateway.pr_stage import STAGES, pr_stage

CASES = json.loads((next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[3]) / "core/tests/fixtures/pr_stage_cases.json").read_text())


@pytest.mark.parametrize("c", CASES, ids=lambda c: c["name"])
def test_same_stage_as_the_v1(c):
    stage, key, args = pr_stage(c["pr"], c["running"], c["verdicts"], c["demos"])
    assert stage == c["stage"]
    assert key and isinstance(args, dict)


def test_cases_cover_every_stage():
    assert {c["stage"] for c in CASES} == set(STAGES)


def test_verdict_keys_may_be_ints():
    c = next(c for c in CASES if c["name"] == "approved")
    assert pr_stage(c["pr"], [], {9: c["verdicts"]["9"]}, [])[0] == "mergeq"
