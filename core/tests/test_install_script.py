"""install.sh, at the repository's root: it installs the highest published version (or the one asked) as a uv tool, on macOS and Linux
alone. Run with stubs of `uname` and `uv` ahead of the PATH, against a local repository holding tags."""

import os
import shutil
import subprocess
from pathlib import Path

INSTALL = Path(__file__).resolve().parents[2] / "install.sh"


def stubs(tmp_path: Path, system: str = "Darwin") -> Path:
    """A folder of stubs: `uname` says `system`, `uv` writes its arguments to `uv.args` and does nothing else."""
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    for name, body in {"uname": f'echo "{system}"', "uv": f'echo "$@" >> "{tmp_path}/uv.args"'}.items():
        stub = bin_ / name
        stub.write_text(f"#!/bin/sh\n{body}\n")
        stub.chmod(0o755)
    return bin_


def run(tmp_path: Path, bin_: Path, **env: str) -> subprocess.CompletedProcess[str]:
    git = shutil.which("git")
    assert git, "the test needs git"
    path = os.pathsep.join([str(bin_), str(Path(git).parent), "/usr/bin", "/bin"])
    return subprocess.run(
        ["sh", str(INSTALL)], env={"PATH": path, "HOME": str(tmp_path), **env}, capture_output=True, text=True, check=False
    )


def published(tmp_path: Path, *tags: str) -> Path:
    repo = tmp_path / "repo"
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false"]
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "c"], check=True)
    for tag in tags:
        subprocess.run([*git, "tag", tag], check=True)
    return repo


def test_it_installs_the_highest_version_published_compared_as_numbers(tmp_path: Path) -> None:
    repo = published(tmp_path, "v0.0.9", "v0.1.0", "v0.10.0", "v0.2.0", "nightly", "v1.0")
    r = run(tmp_path, stubs(tmp_path), DEBUSSY_REPO=str(repo))
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "uv.args").read_text().split() == ["tool", "install", "--force", f"git+{repo}@v0.10.0#subdirectory=core/cli"]


def test_it_installs_the_version_asked_without_reading_the_repository(tmp_path: Path) -> None:
    r = run(tmp_path, stubs(tmp_path), DEBUSSY_REPO=str(tmp_path / "nowhere"), DEBUSSY_VERSION="v0.0.0")
    assert r.returncode == 0, r.stderr
    assert "@v0.0.0#subdirectory=core/cli" in (tmp_path / "uv.args").read_text()


def test_a_repository_it_cannot_read_says_how_to_reach_it(tmp_path: Path) -> None:
    r = run(tmp_path, stubs(tmp_path), DEBUSSY_REPO=str(tmp_path / "nowhere"))
    assert r.returncode == 1
    assert "gh auth setup-git" in r.stderr
    assert not (tmp_path / "uv.args").exists()


def test_a_system_other_than_macos_or_linux_is_refused(tmp_path: Path) -> None:
    r = run(tmp_path, stubs(tmp_path, system="MINGW64_NT-10.0"), DEBUSSY_VERSION="v0.1.0")
    assert r.returncode == 1
    assert "macOS and Linux" in r.stderr
    assert not (tmp_path / "uv.args").exists()
