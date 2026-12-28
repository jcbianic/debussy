"""app: the root of the `debussy` command. It mounts a noun per brick and holds the verbs that belong to no brick.

    debussy start …       everything, until Ctrl-C or `debussy stop` (start.py)
    debussy stop          the running `debussy start`, from another terminal (start.py)
    debussy init          a new instance: short for `debussy instance init` (instance.py)
    debussy update …      check: the newer versions published; apply: the checkout brought up to date (checkout.py)
    debussy test          every check to pass before pushing (checkout.py)
    debussy session …     the Session brick (session.py)
    debussy assignment …  the Agent brick: an agent given to an owner, played by sessions (agent.py)
    debussy agent …       the agents the instance declares, one file each in its `agents/` (agent.py)
    debussy instance …    the instance Debussy runs for: its definition and the versions (instance.py, ADR 0015)
    debussy board …       the Board brick (board.py)
    debussy card …        the Card brick (card.py)
    debussy plan …        the Plan brick: ideas taken in, sorted, dropped, merged (plan.py)
    debussy host …        the Host brick: the machine now, and its history (host.py)
    debussy journal …     the module Journal: the lines at a scope, a card's, a board's, the instance's (journal.py, ADR 0070)
    debussy run …         the Queue brick: the line of long commands (run.py)
    debussy account …     the Claude Code account the sessions run under: show, login, logout (account.py)
    debussy runner …      a Director's machine as a runner: join a Hub, serve its orders, list the runners (runner.py, ADR 0106)
    debussy director …    the Director's login, which the console's door asks: password (director.py, ADR 0027)
    debussy help …        what to run, by intent: an index, then a topic (help.py)
    debussy whoami        the declared session (DEBUSSY_SESSION_ID); 2 when none is declared

The root is lazy (LazyGroup): TABLE names each command, its module and its short help, in the order `debussy -h` lists them, and a
command's module is imported only when it is asked for. Importing this module loads no noun and no brick (test_cli_root.py); a new command is a line of TABLE.

Exit codes (common.py): 0 done (a held message too), 1 not found, 2 invalid, 3 refused (a hard barrier, a right, a conflict with the state).
For an instance, the command first goes to the Debussy it runs on this machine: a dev instance's checkout, or the version it pins (relay.py)."""

from __future__ import annotations

import atexit
import copy
import functools
import gc
import importlib
import sys
from typing import Any, NamedTuple

import typer
from typer import _click
from typer.core import TyperCommand, TyperGroup

from debussy.kernel.errors import DomainError, invalid, not_found
from debussy_cli import relay, wiring
from debussy_cli.common import declared, guarded


class Entry(NamedTuple):
    """One command of the root: where to import it from, its short help, and whether it is a noun (a Typer) or a verb (a function)."""

    module: str
    attr: str
    help: str
    noun: bool


def _verb(module: str, attr: str, help: str) -> Entry:
    return Entry(module, attr, help, False)


def _noun(module: str, attr: str, help: str) -> Entry:
    return Entry(module, attr, help, True)


# name -> entry, in the order `debussy -h` lists them, except `whoami`, listed after the verbs and before the nouns
# an entry's help is its command's first paragraph, line breaks kept (rich draws them); test_every_entry_of_the_table_loads_under_its_name keeps it equal to the root's
TABLE: dict[str, Entry] = {
    "start": _verb(
        "start",
        "start",
        "Start everything: the ledger and its migrations, then the gateway and the console, until Ctrl-C or `debussy stop`.",
    ),
    "stop": _verb(
        "start",
        "stop",
        "Stop the `debussy start` that is up, as Ctrl-C would: the gateway and the console with it. Nothing up is not an error.",
    ),
    "init": _verb(
        "instance",
        "init",
        "Create an instance: its debussy.toml, a pyproject.toml that pins this Debussy, and the default library with its steward.",
    ),
    "help": _verb(
        "help",
        "help_command",
        "What to run, by intent: the index, a topic's page (`debussy help card`: each gesture in a sentence and a command to copy, on the card and the board of your session), a word of the glossary as written with what it is not to be confused with, or a command's page as `-h` gives it. Exit 2 when the words are none of these, with the closest; 1 when the glossary is missing.",
    ),
    "test": _verb(
        "checkout",
        "run_tests",
        "Run the steps to pass before pushing, in this repository's tree: the board's (`[\\[test]]`), else Debussy's own. A light step runs\nhere, a heavy one goes through the queue (from a checkout, for no instance, all run here, several at once); the first failure stops the rest (exit 1). `--list` says what would run. `--fast`, Debussy's\nfast track: the checks under 3 minutes on the CI, in two lanes, the full suite left for later; it measures, without coverage. `--lane python|console|pages|sessions`: one lane of the track (the CI's), nothing measured. For a long suite (a tool call has a time\nlimit) `--detach`, then `debussy run wait --id N`. Any other heavy command: `debussy run -- <command>`.",
    ),
    "update": _noun(
        "checkout",
        "update_app",
        "Debussy's updates: check (the versions published above the running one), notes (what they ask of the instance), apply (this checkout brought up to date).",
    ),
    "session": _noun("session", "app", "Sessions: tell one (it starts, resumes or queues as needed), read, list, stop, archive."),
    "assignment": _noun("agent", "app", "Assignments: a role held for an owner, played by sessions. List them, read one."),
    "agent": _noun("agent", "agents", "Agents: who the instance declares, one file each in its `agents/`. List them, read one."),
    "skills": _noun("skill", "skills", "The instance's skills: pulled from its libraries, or its own in skills/."),
    "library": _noun("library", "app", "What the instance pulls from repositories: its sources."),
    "board": _noun(
        "board",
        "app",
        "Boards: ask for one, check a definition, read, list, edit, set its look, tell its steward, note its journal, its clone, its issue groups, its capacity, its routines.",
    ),
    "card": _noun(
        "card",
        "app",
        "Cards: create one or arm one from an issue, read, list, change its state, archive, unarchive, deposit an artifact (a file or a link), take a decision, answer a question, write to its journal, tell or relaunch its handler, say where it is.",
    ),
    "plan": _noun(
        "plan", "app", "The plan: take an idea in before any card, sort it (ready, unclear), drop it with a reason, merge it into another."
    ),
    "host": _noun("host", "app", "The machine Debussy runs on: its measures now, and their history."),
    "journal": _noun("journal", "app", "The lines at a scope: a card's, a board's, the instance's."),
    "run": _noun(
        "run",
        "app",
        "The line of long commands: queue one with `debussy run -- <command>`, see what waits and what ran. Heavy commands (the full suite, e2e, builds) go through the line, not bare; past two minutes of a tool call, `--detach`, then `debussy run wait --id N` and `debussy run output --id N`. A guard against forgetting, not a boundary: nothing stops a command from running outside it.",
    ),
    "instance": _noun("instance", "app", "The instance Debussy runs for: its definition (debussy.toml) and the versions."),
    "account": _noun("account", "app", "The Claude Code account the sessions run under: see it, log in, log out, expect one."),
    "runner": _noun("runner", "app", "This machine as a runner of a Hub: join it, serve its orders; on the Hub, list the runners."),
    "director": _noun("director", "app", "The Directors' logins: who enters the console, and under which name."),
    "timing": _noun("timing", "app", "Where the time of the instance goes: the gateway's routes, read by the agent that optimises."),
}


def load(name: str) -> _click.Command:
    """The real command of a table entry, built once a process whoever asks: the root's group, then the relevé naming the command run
    (`timing.resolve`)."""
    entry = TABLE[name]
    return _built(name, entry.noun, getattr(importlib.import_module(f"debussy_cli.{entry.module}"), entry.attr))


@functools.cache
def _built(name: str, noun: bool, thing: Any) -> _click.Command:
    """The command of a Typer or a function, kept by it (one that replaces it has its own), as `add_typer` builds it: a child of a throwaway
    root with no completion (`get_command` of a module's Typer alone would add `--install-completion`, and would reduce a Typer holding one
    command to that command)."""
    root = typer.Typer(add_completion=False)
    root.callback()(lambda: None)  # a root with a callback stays a group, whatever it holds
    if noun:
        root.add_typer(thing, name=name)
    else:
        root.command(name)(thing)
    group = typer.main.get_command(root)
    assert isinstance(group, TyperGroup)
    return group.commands[name]


class LazyGroup(TyperGroup):
    """The root group: it lists the table's commands and imports one only when it is asked for, so that `import debussy_cli.app` loads no
    noun. `get_command` gives the real command (`load`); the commands registered here (`whoami`) are served as any group's."""

    def list_commands(self, ctx: _click.Context) -> list[str]:
        own = super().list_commands(ctx)
        verbs = [n for n, e in TABLE.items() if not e.noun]
        nouns = [n for n, e in TABLE.items() if e.noun]
        return [*verbs, *own, *nouns]

    def get_command(self, ctx: _click.Context, cmd_name: str) -> _click.Command | None:
        if cmd_name not in TABLE:
            return super().get_command(ctx, cmd_name)
        return load(cmd_name)

    def format_help(self, ctx: _click.Context, formatter: _click.HelpFormatter) -> None:
        """The root's help is drawn from the table, which holds each command's name and short help: no module is imported for it
        (`-h`, and `no_args_is_help`, which comes here too). The group drawn is a copy of this one whose commands are stubs."""
        shown = copy.copy(self)
        shown.__class__ = TyperGroup  # type: ignore[assignment]
        shown.commands = {n: TyperCommand(n, help=TABLE[n].help) if n in TABLE else self.commands[n] for n in self.list_commands(ctx)}
        TyperGroup.format_help(shown, ctx, formatter)


app = typer.Typer(
    name="debussy",
    cls=LazyGroup,
    help="debussy: start, stop, update, test; a noun per brick (session, board, card, host, run); the instance; the account; the Director.",
    no_args_is_help=True,
    add_completion=False,
    context_settings={"help_option_names": ["-h", "--help"]},
)


@app.callback()
def root() -> None:
    """No behaviour of its own: a callback keeps the root a group, since `whoami` is the one command registered here and Typer would
    reduce a Typer holding one command to that command."""


@app.command()
@guarded
def whoami() -> None:
    """The session this process declared (DEBUSSY_SESSION_ID), as the ledger holds it. 2 when none is declared, 1 when unknown."""
    sid = declared()
    if not sid:
        raise invalid("NO_SESSION", "no declared session (DEBUSSY_SESSION_ID is not set)")
    try:
        d = wiring.debussy().sessions.get(sid)
    except DomainError:
        raise not_found("NO_SESSION", f"{sid}: not in the ledger") from None
    s = d.session
    typer.echo(f"session {s.id}\nname {s.name}\nstatus {s.status}\nowner {s.owner_name}\nrole {s.role or '-'}\nthread {s.thread or '-'}")


def main() -> None:
    """The `debussy` executable. At its exit the heap is frozen rather than collected: the interpreter's finalization would otherwise run
    full collections over every object the imports built (the domain's classes, their validators, the click trees), a fifth of a short
    command's time, for memory the process gives back to the system anyway. The atexit handlers still run and the ledger's connections are
    closed by their finalizers; only an object leaked in a cycle loses its `__del__`. Registered once however often a process calls main()."""
    atexit.unregister(gc.freeze)
    atexit.register(gc.freeze)
    relay.handover(sys.argv[1:])
    from debussy_cli import timing  # local: the root stays lazy

    with timing.command(sys.argv[1:]):
        app()


if __name__ == "__main__":
    main()
