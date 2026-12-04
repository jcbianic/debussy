"""AGENTS.md keeps its asks of any contribution that the review alone would not notice going; how the instance that develops
Debussy works (its tests, how it names and stacks branches, its tags) is its own (ADR 0061)."""

from __future__ import annotations

from pathlib import Path

AGENTS_MD = Path(__file__).resolve().parents[2] / "AGENTS.md"


def test_agents_md_says_where_pull_requests_go_that_suites_run_in_ci_and_that_heavy_runs_are_queued() -> None:
    text = AGENTS_MD.read_text(encoding="utf-8")
    assert "**Pull requests target `next`.**" in text and "ADR 0061" in text
    section = text.split("\n## Testing: targeted locally, suites in CI\n", 1)[1].split("\n## ", 1)[0]
    assert "Do not run a whole suite locally" in section and "gh pr checks" in section
    assert "debussy test --fast" in section and "debussy run -- <command>" in section


def test_agents_md_says_a_branch_rebases_on_next_and_is_squash_merged_on_a_green_fast_check() -> None:
    text = AGENTS_MD.read_text(encoding="utf-8")
    section = text.split("\n## From a branch to `next`\n", 1)[1].split("\n## ", 1)[0]
    assert "git rebase origin/next" in section and "never merges it" in section
    assert "Squash-merge" in section and "latest `next`" in section
    assert "`fast` check" in section and "A green `fast` check is all a squash-merge needs" in section
