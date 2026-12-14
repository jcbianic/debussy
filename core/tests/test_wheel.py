"""What a nightly installs is the wheel Hatch builds, not the checkout: a module the root `.gitignore` swallows (`runtime/`, a host's
state) was missing from the wheel of the nightly 0.2.0-nightly.3, and `debussy` failed to import (ADR 0064)."""

from __future__ import annotations

import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

DOMAIN = Path(__file__).resolve().parents[1] / "domain"
CLI = Path(__file__).resolve().parents[1] / "cli"
GLOSSARY = Path(__file__).resolve().parents[2] / "docs" / "GLOSSARY.md"


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv builds the wheel")
def test_the_domain_wheel_carries_every_module_of_the_package(tmp_path: Path) -> None:
    subprocess.run(["uv", "build", "--wheel", "--out-dir", str(tmp_path), str(DOMAIN)], check=True, capture_output=True)
    (wheel,) = tmp_path.glob("debussy-*.whl")
    carried = set(zipfile.ZipFile(wheel).namelist())
    modules = {p.relative_to(DOMAIN).as_posix() for p in (DOMAIN / "debussy").rglob("*.py")}
    assert modules - carried == set()


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv builds the wheel")
@pytest.mark.proves("541:T0")
def test_the_cli_wheel_carries_the_glossary(tmp_path: Path) -> None:
    """`debussy help <word>` reads the glossary an installed Debussy has no checkout for: the wheel carries it, byte for byte."""
    subprocess.run(["uv", "build", "--wheel", "--out-dir", str(tmp_path), str(CLI)], check=True, capture_output=True)
    (wheel,) = tmp_path.glob("debussy_cli-*.whl")
    carried = zipfile.ZipFile(wheel).read("debussy_cli/GLOSSARY.md")
    assert carried == GLOSSARY.read_bytes()
