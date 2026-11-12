"""AGENTS.md keeps its asks of a build session that the review alone would not notice going."""

from __future__ import annotations

from pathlib import Path

AGENTS_MD = Path(__file__).resolve().parents[2] / "AGENTS.md"


def test_agents_md_asks_for_frugal_tests() -> None:
    text = AGENTS_MD.read_text(encoding="utf-8")
    assert "\n## Test frugally\n" in text
    section = text.split("\n## Test frugally\n", 1)[1].split("\n## ", 1)[0]
    assert "debussy host show" in section
    assert "debussy test" in section and "debussy run -- <command>" in section and "--detach" in section and "not a boundary" in section
    assert len(section.split("\n- ")) - 1 == 8
