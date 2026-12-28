"""No tracked file holds a conflict marker. A squash committed an unfinished rebase into an ADR (c9ab57983) and every check stayed green:
nothing else reads `docs/` for that."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from conftest import git

ROOT = Path(__file__).resolve().parents[2]
MARKER = r"^(<{7}|\|{7}|={7}|>{7})( |$)"


def markers_in(root: Path) -> list[str]:
    """The conflict markers of the repository at `root`, each by its file and its line, in the files git tracks but the binary ones (`-I`).
    Seven `=` underline a Markdown title too: they count only in a file that holds another marker."""
    grep = subprocess.run(["git", "-C", str(root), "grep", "-nzIE", MARKER], capture_output=True, text=True, check=False)
    assert grep.returncode in (0, 1), grep.stderr  # 1: nothing found
    lines = [line.split("\0") for line in grep.stdout.splitlines()]
    torn = {file for file, _, text in lines if text[0] != "="}
    return [f"{file}:{n}: {text}" for file, n, text in lines if file in torn]


def test_no_tracked_file_holds_a_conflict_marker():
    found = markers_in(ROOT)
    assert not found, "a conflict is left unresolved:\n" + "\n".join(found)


def test_the_conflict_guard_bites(tmp_path):
    ours, parent, middle, theirs = (sign * 7 for sign in "<|=>")  # composed: the guard reads this file too
    torn = f"a\n{ours} HEAD\nb\n{parent} parent of 1f2e3d4\nc\n{middle}\nd\n{theirs} 1f2e3d4 (A: b)\n"
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "torn.md").write_text(torn)
    (tmp_path / "half.py").write_text(f"a\nb\n{theirs} 1f2e3d4\n")
    (tmp_path / "image.png").write_bytes(b"\0\n" + torn.encode())
    (tmp_path / "none.md").write_text(f"A title\n{middle}\n\n    {ours} HEAD\n{ours}< HEAD\n")  # a sample, indented; one sign too many
    with pytest.raises(AssertionError):  # no repository yet: git failing is not "nothing found"
        markers_in(tmp_path)
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", ".")
    (tmp_path / "untracked.md").write_text(torn)
    assert markers_in(tmp_path) == [
        f"docs/torn.md:2: {ours} HEAD",
        f"docs/torn.md:4: {parent} parent of 1f2e3d4",
        f"docs/torn.md:6: {middle}",
        f"docs/torn.md:8: {theirs} 1f2e3d4 (A: b)",
        f"half.py:3: {theirs} 1f2e3d4",
    ]
