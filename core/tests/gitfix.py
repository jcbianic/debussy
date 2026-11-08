"""Git fixtures built once, copied per test.

A test that needs a bare origin, a seed clone and a checkout used to `git init`,
clone and commit them again in every setUp: a dozen forks each, dear on a loaded
machine. Here the tree is built once per process (`template`), then each test
gets a copy-on-write copy (`clone_tree`: `cp -cR` on APFS, `cp -R` elsewhere)
with the absolute paths git keeps in its config and worktree files pointed at the copy.

    tpl = gitfix.template("origin+seed", build)   # build(dir) runs once per process
    gitfix.clone_tree(tpl, dst)                   # dst: an existing or new directory

`template(key, build)`: key is any hashable (same key, same tree); build(dir) fills
an empty directory (call git as usual, it runs under the caller's environment).
`clone_tree(tpl, dst)`: tpl may be any git tree, template or not; copies its content INTO dst (created if absent),
then rewrites the template's path to dst in every git `config`, `gitdir` and `.git`
file, so remotes and linked worktrees follow the copy.
"""
import atexit
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# APFS clone (macOS's own cp: a GNU cp earlier in PATH has no -c), reflink, plain copy.
_CP = (["/bin/cp", "-cR"], ["cp", "--reflink=auto", "-R"], ["cp", "-R"])
_pick = [0]
NO_HOOKS = ["-c", "init.templateDir="]   # `git *NO_HOOKS init|clone`: no sample hooks, a tenth of the files to copy
_TPL: dict = {}
_ROOT: list = []


def _root() -> Path:
    if not _ROOT:
        d = Path(tempfile.mkdtemp(prefix="guildery-gitfix-")).resolve()
        atexit.register(shutil.rmtree, d, True)
        _ROOT.append(d)
    return _ROOT[0]


def template(key, build) -> Path:
    if key not in _TPL:
        d = Path(tempfile.mkdtemp(dir=_root())).resolve()
        build(d)
        _TPL[key] = d
    return _TPL[key]


def clone_tree(tpl: Path, dst) -> Path:
    dst = Path(dst)
    dst.mkdir(parents=True, exist_ok=True)
    tpl = Path(tpl)
    src = f"{tpl}/."
    for i, cmd in enumerate(_CP[_pick[0]:], _pick[0]):   # the first that works is kept for the next calls
        if subprocess.run([*cmd, src, str(dst)], capture_output=True).returncode == 0:
            _pick[0] = i
            break
    else:
        raise RuntimeError("gitfix: no cp could copy " + src)
    olds = {str(tpl).encode(), str(tpl.resolve()).encode()}   # as given and as the shell prints it (/var vs /private/var)
    new = str(dst.resolve()).encode()
    for dirpath, _dirs, files in os.walk(dst):
        for f in files:
            if f in ("config", "gitdir", ".git"):
                p = os.path.join(dirpath, f)
                if os.path.islink(p):
                    continue
                data = Path(p).read_bytes()
                if any(o in data for o in olds):
                    for o in sorted(olds, key=len, reverse=True):   # longest first: /private/var/x holds /var/x
                        data = data.replace(o, new)
                    Path(p).write_bytes(data)
    return dst


_GH_SHIM = """#!PYTHON
import json, os, subprocess, sys
O, LOG = "ORIGIN", "GHLOG"
a = sys.argv[1:]
open(LOG, "a").write(" ".join(a) + "\\n")
env = dict(os.environ, GIT_AUTHOR_NAME="gh", GIT_AUTHOR_EMAIL="gh@gh", GIT_COMMITTER_NAME="gh", GIT_COMMITTER_EMAIL="gh@gh")


if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gh-offline")):   # GitHub unreachable
    sys.exit("gh shim: offline")


def git(*x):
    p = subprocess.run(["git", "-C", O, *x], capture_output=True, text=True, env=env)
    if p.returncode:
        sys.exit(p.stderr or 1)
    return p.stdout.strip()


def pr_file(n):
    return os.path.join(O, "gh-pr-" + str(n))


if a[:2] == ["api", "-X"] and a[3].endswith("/pulls"):      # the PR is opened
    f = dict(x.split("=", 1) for x in a[4:] if "=" in x)
    n = len([x for x in os.listdir(O) if x.startswith("gh-pr-")]) + 1
    open(pr_file(n), "w").write(f["head"])
    print(json.dumps({"number": n}))
elif a[:2] == ["pr", "merge"] and os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gh-conflict")):
    sys.exit("gh shim: not mergeable")                      # GitHub refuses the merge
elif a[:2] == ["pr", "merge"]:                              # squash on GitHub: a commit of its own, never the pushed one
    head = open(pr_file(a[2])).read()
    if git("rev-parse", "refs/heads/" + head) != a[a.index("--match-head-commit") + 1]:
        sys.exit("head moved")
    tree = git("merge-tree", "--write-tree", "refs/heads/main", "refs/heads/" + head)
    sha = git("commit-tree", tree, "-p", "refs/heads/main", "-m", git("log", "-1", "--format=%B", "refs/heads/" + head))
    git("update-ref", "refs/heads/main", sha)
    open(pr_file(a[2]) + ".merge", "w").write(sha)
elif a[:2] == ["pr", "view"]:
    print(json.dumps({"mergeCommit": {"oid": open(pr_file(a[2]) + ".merge").read()}}))
elif a[:2] == ["api", "-X"] and a[2] == "DELETE":
    git("update-ref", "-d", "refs/heads/" + a[3].split("/git/refs/heads/", 1)[1])
elif a[:2] == ["api", "-X"] and a[2] == "PATCH":            # the PR is closed
    pass
else:
    sys.exit("gh shim: " + " ".join(a))
"""


def origin(home, tmp) -> Path:
    """A bare repository as `home`'s origin (main pushed) and a `gh` shim to put first on PATH: the returned folder. The shim opens
    a PR, squashes it on origin's main with `merge-tree --write-tree` + `commit-tree`, deletes a branch; a file `gh-offline` (every call fails) or `gh-conflict` (the merge is refused) in the returned folder; each call is a line of
    `tmp/gh.log`."""
    tmp, bare = Path(tmp), Path(tmp) / "origin.git"
    for cmd in ([*NO_HOOKS, "init", "-q", "--bare", "-b", "main", str(bare)], ["-C", str(home), "remote", "add", "origin", str(bare)],
                ["-C", str(home), "push", "-q", "origin", "main"], ["-C", str(home), "fetch", "-q", "origin"]):
        subprocess.run(["git", *cmd], check=True, capture_output=True)
    shim = tmp / "ghbin"
    shim.mkdir()
    (shim / "gh").write_text(_GH_SHIM.replace("PYTHON", sys.executable).replace("ORIGIN", str(bare)).replace("GHLOG", str(tmp / "gh.log")))
    (shim / "gh").chmod(0o755)
    return shim
