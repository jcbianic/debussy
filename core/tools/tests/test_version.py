"""`tools/version.py`: the version of Debussy's packages, read from the tag of the commit they are built from (ADR 0015, C2, C3). The
script is a step of the repository, not a package: it is loaded from its file."""

import importlib.util
import subprocess
import sys
from pathlib import Path

CORE = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("debussy_version_tool", CORE / "tools" / "version.py")
assert spec and spec.loader
vt = importlib.util.module_from_spec(spec)
sys.modules["debussy_version_tool"] = vt
spec.loader.exec_module(vt)


def test_a_tag_is_the_version_a_nightly_in_pep_440():
    assert vt.from_described("v0.2.0-0-g0fed43a\n") == "0.2.0"
    assert vt.from_described("v0.2.0-nightly.8-0-g0fed43a") == "0.2.0.dev8"


def test_a_commit_above_its_tag_says_how_far_and_which():
    assert vt.from_described("v0.2.0-nightly.8-3-g0fed43a") == "0.2.0.dev8+3.g0fed43a"
    assert vt.from_described("v0.2.0-1-gabcdef0") == "0.2.0+1.gabcdef0"


def test_what_names_no_version_is_untagged():
    assert [vt.from_described(d) for d in ("", "v1.2-0-gabc", "release-1-0-gabc", "v0.2.0-rc.1-0-gabc")] == [vt.UNTAGGED] * 4


def test_git_describes_the_tag_of_the_commit_and_says_nothing_without_one(tmp_path):
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    assert vt.described(tmp_path) == ""  # no repository
    git("init", "-q")
    git("-c", "user.name=x", "-c", "user.email=x@x", "commit", "-q", "--allow-empty", "-m", "one")
    assert vt.described(tmp_path) == ""  # no tag
    git("tag", "v0.2.0-nightly.8")
    assert vt.from_described(vt.described(tmp_path)) == "0.2.0.dev8"
    git("-c", "user.name=x", "-c", "user.email=x@x", "commit", "-q", "--allow-empty", "-m", "two")
    assert vt.from_described(vt.described(tmp_path)).startswith("0.2.0.dev8+1.g")


def test_without_git_nothing_is_described(tmp_path, monkeypatch):
    def missing(*args: object, **kwargs: object) -> None:
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", missing)
    assert vt.described(tmp_path) == ""


def test_the_packages_built_from_this_tree_carry_its_version():
    from importlib.metadata import version

    assert version("debussy") == vt.__version__
