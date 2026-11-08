"""bin/debussy: the agents' command line, built with typer (ADR 0011). One `typer.Typer()` per noun, mounted on the root app;
the grammar is `debussy <noun> <verb> [--option value]`, the identifiers are options (`--id`), never positionals.

This module is the root: it creates the app, mounts one module per noun (`_mount`) and runs a call (`main`). This PR mounts the
session group and the root-level `whoami` only; the other nouns of `bin/guildery` are not part of it.

A **session** is a Claude Code session; a **run** is one execution of it (ADR 0012, 0013). `debussy session …`:

  tell --name NAME [--fresh] [--no-await] [START OPTIONS] (--prompt-file F | TEXT…)
        say TEXT to a session: it starts, resumes, is queued behind a running run, or is held by a soft gate; prints
        `<outcome> <session> <run>` (outcome started|resumed|queued|held; run is empty when held, which is exit 0).
        START OPTIONS create the session when NAME does not exist (exit 2 if it exists, unless --fresh, which opens a new
        Claude session under the name): --role R --cwd D --model M --effort E --budget USD --alert-usd USD --tools L --thread T
        --item I… --release R --dept D --context C --board B --cloud --force --force-unknown
  show [--name NAME] [--steps N] [--wait S] [--runs] [--json]    a session, its latest run, its messages waiting, its result;
        without --name the declared session (like whoami); --wait S first waits for the run to end, --steps N adds the transcript
  list [-a] [--status S] [--role R] [--kind K] [--requester ID] [--context C] [--cwd D] [--limit N] [--json]
        the active sessions (all with -a), newest first; the capacity (workers/cap, waiting, saturation) on the last line
  stop --name NAME [--reason R] [--drain]                        prints `stopped <session> <run>`
  whoami                                                         (root-level) the declared session; 3 when none

`--name` also answers to `--id`; it takes a name, a uuid, a unique prefix of 4+ characters or a run id. The ids are options, never
positionals. The acts and the reads are `debussy.service.sessions.Sessions`'s; the modules only parse and print. The exit codes are
SessionError's: 0 done, 1 not found, 2 invalid, 3 refused (the caller waits), 4 busy; typer's usage errors are 2 (`_root.run` maps
them all). The guards are a supervisor's: `session stop` and a `session tell` with START OPTIONS or `--fresh` are 3 for a tm-*, boardmaster or dispatch-* caller (a plain `tell` is open: Sessions.tell guards the sender).

`main(argv, home=…)` is the entry `bin/debussy` calls; `sessions` is the service, for a test.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence, TextIO

import typer

from . import _root
from ._root import Ctx

app = typer.Typer(name="debussy", help="The Guildery's agents' command line.", no_args_is_help=True, add_completion=False,
                  context_settings={"help_option_names": ["-h", "--help"]})


def _mount() -> None:
    """The mount table: one module per noun."""
    from . import _session_cmd
    app.add_typer(_session_cmd.session, name="session")
    app.command(name="whoami")(_session_cmd.whoami)


_mount()


def main(argv: Sequence[str], *, home: Path | str, environ: Mapping[str, str] | None = None, out: TextIO | None = None,
         err: TextIO | None = None, sessions=None, ancestors: Callable[[], Iterable[str]] | None = None) -> int:
    """Run `debussy` on `argv` and return its exit code (the control plane's, see the module doc). The services are a test's."""
    out, err = out or sys.stdout, err or sys.stderr
    argv = list(argv) or ["--help"]   # a bare `debussy` is the help (click's no_args_is_help exits 2)
    obj = Ctx(Path(home), dict(os.environ if environ is None else environ), out, err, sessions, ancestors, tuple(argv))
    return _root.run(app, argv, obj)
