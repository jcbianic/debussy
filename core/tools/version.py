"""version: the version of Debussy's packages, read from the tag of the commit they are built from, the one source (ADR 0015, C2, C3).

The four `pyproject.toml` of `core/` declare their version dynamic and point Hatchling here (`[tool.hatch.version] source = "code"`):
the version is never written in a file, so a tag can never say one thing and the packages another. It is a step of the repository, not
the core: it runs at build time, may run git, and imports nothing of Debussy.

    v0.2.0              -> 0.2.0                  a published version
    v0.2.0-nightly.8    -> 0.2.0.dev8             a nightly: the tag says `nightly`, the package PEP 440's `dev` (C2)
    3 commits above it  -> 0.2.0.dev8+3.g0fed43a  what no tag names says where it stands (a checkout, a branch)
    no tag reachable    -> 0.0.0+untagged         no git, or a clone without its tags

`python tools/version.py` prints it."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

DESCRIBED = re.compile(r"v(\d+\.\d+\.\d+)(?:-nightly\.(\d+))?-(\d+)-g([0-9a-f]+)")
UNTAGGED = "0.0.0+untagged"


def from_described(described: str) -> str:
    """The version `git describe --long` says (`v0.2.0-nightly.8-3-g0fed43a`), in PEP 440; UNTAGGED when it names no version."""
    m = DESCRIBED.fullmatch(described.strip())
    if m is None:
        return UNTAGGED
    base, nightly, distance, commit = m.groups()
    v = base + (f".dev{nightly}" if nightly is not None else "")
    return v if distance == "0" else f"{v}+{distance}.g{commit}"


def described(folder: Path) -> str:
    """What git says of the commit `folder` is at: its nearest version tag, how far above it, its commit; empty when git cannot say."""
    try:
        done = subprocess.run(
            ["git", "describe", "--tags", "--long", "--abbrev=7", "--match", "v[0-9]*"],
            cwd=folder,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except OSError, subprocess.TimeoutExpired:
        return ""
    return done.stdout if done.returncode == 0 else ""


__version__ = from_described(described(Path(__file__).resolve().parent))

if __name__ == "__main__":
    print(__version__)
