"""The extensions folder holds the intents and one template; the template must be copyable: renamed as its README says, its tests pass."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

EXTENSIONS = Path(__file__).resolve().parents[2] / "extensions"
DOMAIN = Path(__file__).resolve().parents[1] / "domain"


SECTIONS = ("Intent", "What it spares", "What it asks of the core", "What it must never do", "Off and removed", "Not yet decided")


def test_the_folder_holds_the_readme_the_template_and_extensions_with_their_intent():
    folders = sorted(p for p in EXTENSIONS.iterdir() if p.is_dir() and p.name not in {"template", "__pycache__"})
    assert sorted(p.name for p in EXTENSIONS.iterdir() if p.name != "__pycache__" and not p.name.startswith(".")) == sorted(
        ["README.md", "template", *(f.name for f in folders)]
    )
    for folder in folders:
        text = (folder / "README.md").read_text()
        for section in SECTIONS:
            assert re.search(rf"^## {section}", text, re.M), f"{folder.name}: {section}"


def test_the_readme_gives_the_intent_of_the_two_extensions():
    text = (EXTENSIONS / "README.md").read_text()
    for name in ("VPN", "Schedule"):
        assert f"**{name}.**" in text


def test_the_intent_sheet_has_every_section():
    text = (EXTENSIONS / "template" / "README.md").read_text()
    for section in (
        "Intent",
        "What it spares",
        "What it asks of the core",
        "What it must never do",
        "Off and removed",
        "Not yet decided",
        "The code skeleton",
    ):
        assert re.search(rf"^## {section}", text, re.M), section


def test_the_template_has_no_extension_code_beyond_its_placeholder():
    files = sorted(
        str(p.relative_to(EXTENSIONS / "template"))
        for p in (EXTENSIONS / "template").rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    )
    assert files == ["README.md", "debussy_template/__init__.py", "tests/test_template.py"]


@pytest.mark.slow
def test_a_copy_renamed_as_the_readme_says_passes_its_own_tests(tmp_path):
    name = "demo"
    dest = tmp_path / "extensions" / name
    shutil.copytree(EXTENSIONS / "template", dest, ignore=shutil.ignore_patterns("__pycache__"))
    (dest / "debussy_template").rename(dest / f"debussy_{name}")
    (dest / "tests" / "test_template.py").rename(dest / "tests" / f"test_{name}.py")
    for f in (dest / f"debussy_{name}" / "__init__.py", dest / "tests" / f"test_{name}.py"):
        f.write_text(f.read_text().replace("template", name))
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(DOMAIN), str(dest)])}
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(dest / "tests")],
        env=env,
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "3 passed" in r.stdout
