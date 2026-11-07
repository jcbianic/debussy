"""testrun: which test commands are heavy, i.e. take the shared test Postgres lock (and a large Node heap).

Pure rule, no I/O: a command in, a yes or no out. A targeted run that is heavy waits for the verification queue's lock; a
light one (a lint, a single vitest file) runs at once.

Public interface: heavy.
"""
from __future__ import annotations

import os
import re
import shlex

_SHELL_OPS = {"&&", "||", ";", "|", "&"}
_VITEST_SCRIPTS = {"test", "test:coverage"}   # product frontend/package.json: `vitest run …`
_PACKAGE_RUNNERS = {"yarn", "npm", "pnpm", "run"}
# An argument that picks test files: a path, or a file name (`Foo.spec.ts`, `bar.test.js`, `x.vue`).
_FILE_ARG = re.compile(r"/|\.(spec|test)\.|\.(m?[jt]sx?|vue)$")


def _words(argv: list[str]) -> list[str]:
    """The command's words; an argument holding a shell script (`bash -c '…'`) is split too."""
    out: list[str] = []
    for a in argv:
        if any(c.isspace() for c in a):
            try:
                out += shlex.split(a)
            except ValueError:
                out += a.split()
        else:
            out.append(a)
    return out


def _full_vitest(ws: list[str]) -> bool:
    """vitest (or the frontend's `test` script) with no argument naming test files."""
    for i, w in enumerate(ws):
        if not (os.path.basename(w) == "vitest" or (w in _VITEST_SCRIPTS and i and ws[i - 1] in _PACKAGE_RUNNERS)):
            continue
        args = []
        for a in ws[i + 1:]:
            if a in _SHELL_OPS:
                break
            args.append(a)
        if not any(not a.startswith("-") and _FILE_ARG.search(a) for a in args):
            return True
    return False


def heavy(argv: list[str]) -> bool:
    """Needs the Postgres lock and the large Node heap: any pytest, the whole vitest suite."""
    ws = _words(argv)
    return any(re.search(r"\bpytest\b", w) for w in ws) or _full_vitest(ws)
