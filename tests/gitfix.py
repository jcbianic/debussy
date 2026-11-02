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
