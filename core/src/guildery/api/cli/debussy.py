"""bin/debussy: the agents' command line, built with typer (ADR 0011). One `typer.Typer()` per noun, mounted on the root app;
the grammar is `debussy <noun> <verb> [--option value]`, the identifiers are options (`--id`), never positionals.

This module is the root: it creates the app, mounts one module per noun (`_mount`) and runs a call (`main`). The nouns:

  session   (_session_cmd)  Claude Code sessions: tell, show, list, stop (below)
  whoami    (_session_cmd)  the session this process declared (a root-level command)
  mail      (_mail_cmd)     send --to AGENT [--thread T] MESSAGE…      a message in the governor's mailbox, or an agent's in a thread
  switch    (_switch_cmd)   improve-where [--set local|cloud]          where a new improve-* runs
  card      (_card_cmd)     <id> <verb> …        an orchestrated card's journal (`debussy card help`), same words as `bin/guildery card`
  supervise (_supervise_cmd), incidents (_incidents_cmd), postmortems (_postmortems_cmd): same words as `bin/guildery`'s, the
                            grammar being the modules' (`_supervise`, `_incidents`, `_postmortems`)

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
positionals. The acts and the reads are `guildery.service.sessions.Sessions`'s; the modules only parse and print. The exit codes are
SessionError's: 0 done, 1 not found, 2 invalid, 3 refused (the caller waits), 4 busy; typer's usage errors are 2 (`_root.run` maps
them all). The guards are a supervisor's: `session stop`, a `session tell` with START OPTIONS or `--fresh`, `mail send` and `switch
improve-where` are 3 for a tm-*, boardmaster or dispatch-* caller (a plain `tell` is open: Sessions.tell guards the sender).

`main(argv, home=…)` is the entry `bin/lib/pyrun` calls; `sessions`, `ledger`, `journal`, `supervision`, `verbs`, `postmortems` and
`mail` are the services, for a test.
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
    """The mount table: one module per noun, exposing a typer group (`session`, `mail`, `switch`) or, for a noun whose grammar is a
    module's own, a passthrough `command` with its `NOUN` and `HELP` (`card`, `supervise`, `incidents`, `postmortems`)."""
    from . import _card_cmd, _incidents_cmd, _mail_cmd, _postmortems_cmd, _session_cmd, _supervise_cmd, _switch_cmd
    app.add_typer(_session_cmd.session, name="session")
    app.command(name="whoami")(_session_cmd.whoami)
    app.add_typer(_mail_cmd.mail, name="mail")
    app.add_typer(_switch_cmd.switch, name="switch")
    for noun in (_card_cmd, _supervise_cmd, _incidents_cmd, _postmortems_cmd):
        app.command(name=noun.NOUN, help=noun.HELP, context_settings=_root.PASSTHROUGH)(noun.command)


_mount()


def main(argv: Sequence[str], *, home: Path | str, environ: Mapping[str, str] | None = None, out: TextIO | None = None,
         err: TextIO | None = None, sessions=None, ledger=None, ancestors: Callable[[], Iterable[str]] | None = None,
         journal=None, supervision=None, verbs=None, postmortems=None, mail=None) -> int:
    """Run `debussy` on `argv` and return its exit code (the control plane's, see the module doc). The services are a test's."""
    out, err = out or sys.stdout, err or sys.stderr
    argv = list(argv) or ["--help"]   # a bare `debussy` is the help (click's no_args_is_help exits 2)
    services = {k: v for k, v in (("journal", journal), ("supervision", supervision), ("verbs", verbs),
                                  ("postmortems", postmortems), ("mail", mail)) if v is not None}
    obj = Ctx(Path(home), dict(os.environ if environ is None else environ), out, err, sessions, ancestors, ledger, tuple(argv), services)
    return _root.run(app, argv, obj)
