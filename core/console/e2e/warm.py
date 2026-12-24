"""The `debussy` command and the domain's Python, kept warm for an e2e (warm.mjs): imported once, then each line of its input, `{argv, code}`,
is run in a fork of this process, which starts, writes and ends as a process of its own: `debussy <argv>`, or `code` as `python -c` would. It
answers `{status, stdout, stderr}`, a line each, and ends with its input."""

import gc
import json
import multiprocessing
import os
import sys
import tempfile
from typing import IO

import typer.main

from debussy_cli import app

debussy = typer.main.get_command(app.app)
for noun in debussy.list_commands(None):  # the root is lazy: a noun is imported, and its commands built, when it is asked for
    debussy.get_command(None, noun)
gc.freeze()  # the forks share what is imported: a collection would write on each of its pages


def run(argv: list[str], code: str | None, out: int, err: int) -> None:
    for mine, its in enumerate((os.open(os.devnull, os.O_RDONLY), out, err)):  # what it launches reads none of these lines
        os.dup2(its, mine)
    sys.argv = ["-c" if code else "debussy", *argv]
    if code:
        exec(code, {"__name__": "__main__"})
    else:
        app.main()


def said(file: IO[bytes]) -> str:
    file.seek(0)
    return file.read().decode(errors="replace")


for line in sys.stdin:
    asked = json.loads(line)
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        child = multiprocessing.get_context("fork").Process(target=run, args=(asked["argv"], asked.get("code"), out.fileno(), err.fileno()))
        child.start()
        child.join()
        print(json.dumps({"status": child.exitcode, "stdout": said(out), "stderr": said(err)}), flush=True)
