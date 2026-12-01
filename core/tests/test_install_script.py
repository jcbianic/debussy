"""install.sh, at the repository's root: it installs the highest published version (or the one asked) as a uv tool, on macOS and Linux
alone, and hands the GitHub CLI's login to git when git cannot read the repository. Run with stubs of `uname`, `uv` and `gh` ahead of
the PATH, against a local repository holding tags."""

import os
import shutil
import subprocess
from pathlib import Path

INSTALL = Path(__file__).resolve().parents[2] / "install.sh"


def stubs(tmp_path: Path, system: str = "Darwin", logged_in: bool = False) -> Path:
    """A folder of stubs: `uname` says `system`; `uv` and `gh` write their arguments to `uv.args` and `gh.args`; `gh auth status`
    succeeds when `logged_in`."""
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    gh = f'echo "$@" >> "{tmp_path}/gh.args"; [ "$2" != status ] || exit {0 if logged_in else 1}'
    for name, body in {"uname": f'echo "{system}"', "uv": f'echo "$@" >> "{tmp_path}/uv.args"', "gh": gh}.items():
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


def test_it_installs_the_version_asked_and_touches_no_login_when_git_reads_the_repository(tmp_path: Path) -> None:
    repo = published(tmp_path, "v0.0.0", "v0.1.0")
    r = run(tmp_path, stubs(tmp_path, logged_in=True), DEBUSSY_REPO=str(repo), DEBUSSY_VERSION="v0.0.0")
    assert r.returncode == 0, r.stderr
    assert "@v0.0.0#subdirectory=core/cli" in (tmp_path / "uv.args").read_text()
    assert not (tmp_path / "gh.args").exists()


def test_a_repository_git_cannot_read_gets_the_github_login_and_is_read_again(tmp_path: Path) -> None:
    r = run(tmp_path, stubs(tmp_path, logged_in=True), DEBUSSY_REPO=str(tmp_path / "nowhere"))
    assert (tmp_path / "gh.args").read_text().splitlines() == ["auth status", "auth setup-git"]
    assert r.returncode == 1 and "even with this GitHub login" in r.stderr  # read again, and still out of reach
    assert not (tmp_path / "uv.args").exists()


def test_without_a_github_login_it_says_to_log_in_and_asks_nothing(tmp_path: Path) -> None:
    r = run(tmp_path, stubs(tmp_path), DEBUSSY_REPO=str(tmp_path / "nowhere"))
    assert r.returncode == 1 and "gh auth login" in r.stderr
    assert (tmp_path / "gh.args").read_text().splitlines() == ["auth status"]
    assert not (tmp_path / "uv.args").exists()


def test_a_system_other_than_macos_or_linux_is_refused(tmp_path: Path) -> None:
    r = run(tmp_path, stubs(tmp_path, system="MINGW64_NT-10.0"), DEBUSSY_VERSION="v0.1.0")
    assert r.returncode == 1
    assert "macOS and Linux" in r.stderr
    assert not (tmp_path / "uv.args").exists()
