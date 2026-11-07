"""gitfix_b — git fixtures built once per test class, copied per test.

A test that needs a repository (an origin, a clone, a few commits) builds it
in setUpClass with `Template(build)`: `build(root)` creates the files and
repositories under `root` (the template's own throwaway folder) and returns
whatever the tests must know of what it made (commit ids, ...). Each test then
gets `tpl.copy(dest)`: a copy of the template under `dest` (a copy-on-write
clone where the filesystem has one, `cp -cR` on APFS, `cp -a --reflink=auto` on
Linux), the template's own path rewritten in the files git keeps absolute paths
in (config, worktree pointers), so the copy never points back at the template.
Nothing here reads the live repository.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

GIT_ENV = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t",
           "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
           # No background maintenance: a commit's detached `gc --auto` / `maintenance run --auto` writes
           # gc.pid / objects/maintenance.lock under .git while a copy of the folder reads it.
           "GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "gc.auto", "GIT_CONFIG_VALUE_0": "0",
           "GIT_CONFIG_KEY_1": "maintenance.auto", "GIT_CONFIG_VALUE_1": "false"}
# The files git writes absolute paths in (a repository's config, a worktree's `.git` file and gitdir).
_PATHY = ("config", ".git", "gitdir")


def git(cwd, *args, env=None) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True,
                          env={**os.environ, **GIT_ENV, **(env or {})}).stdout.strip()


def _clone_tree(src: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    flags = ["-cR"] if sys.platform == "darwin" else ["-a", "--reflink=auto"]
    if subprocess.run(["cp", *flags, f"{src}/.", str(dest)], capture_output=True).returncode != 0:
        shutil.copytree(src, dest, symlinks=True, dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.lock", "gc.pid"))


def _rewrite(root: Path, old: str, new: str) -> None:
    for dirpath, _, filenames in os.walk(root):
        for name in filenames:
            p = Path(dirpath) / name
            if name in _PATHY and not p.is_symlink() and p.stat().st_size < 65536:
                text = p.read_text()
                if old in text:
                    p.write_text(text.replace(old, new))


class Template:
    """Built once (`build(root)` -> meta), removed with the class (call `cleanup`, e.g. addClassCleanup)."""

    def __init__(self, build):
        # Real path: a copy's rewritten paths must match what a shell or git prints.
        self.root = Path(tempfile.mkdtemp(prefix="guildery-gitfix-")).resolve()
        self.meta = build(self.root)

    def cleanup(self) -> None:
        shutil.rmtree(self.root, True)

    def copy(self, dest: Path, sub: str = "") -> Path:
        """The template, or its folder `sub`, under `dest` (made if missing, merged if not), its paths rewritten
        (`root/sub` becomes `dest`); the caller removes `dest`."""
        dest, src = Path(dest), self.root / sub
        _clone_tree(src, dest)
        _rewrite(dest, str(src), str(dest.resolve()))
        return dest
