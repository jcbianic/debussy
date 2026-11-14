"""AGENTS.md keeps its asks of any contribution that the review alone would not notice going; how the instance that develops
Debussy works (its tests, branches and tags) is its own (ADR 0061)."""

from __future__ import annotations

from pathlib import Path

AGENTS_MD = Path(__file__).resolve().parents[2] / "AGENTS.md"


def test_agents_md_says_where_pull_requests_go_and_that_heavy_runs_are_queued() -> None:
    text = AGENTS_MD.read_text(encoding="utf-8")
    assert "**Pull requests target `next`.**" in text and "ADR 0061" in text
    section = text.split("\n## Check before you push\n", 1)[1].split("\n## ", 1)[0]
    assert "debussy test" in section and "debussy run -- <command>" in section and "latest `next`" in section
