"""What every `debussy` noun module shares (ADR 0013 D11): the call's context (`Ctx`), the one exit-code mapping (`run`), the
supervisor guard and the passthrough command for a noun whose grammar is a module's own (`card`, `supervise`, …).

A noun module imports from here: `Ctx`, `ctx_of`, `CliError`, `guard`, `PASSTHROUGH`, `words_after`. It never imports `debussy.py`
(the root mounts the nouns, not the other way round).

Exit codes, whoever raises: a `CliError` or a `SessionError` carries its own (1 not found, 2 invalid, 3 refused, 4 busy); a
pydantic ValidationError of a typed request is 2; typer's and click's usage errors are 2.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Iterable, Optional, TextIO

import pydantic
import typer

if TYPE_CHECKING:
    from debussy.service.sessions import Sessions


class CliError(Exception):
    """What stopped a verb: `reason` goes to stderr, `code` is the exit code. The services raise their own (SessionError, MailError…);
    `run` maps them all the same way."""

    def __init__(self, reason: str, code: int = 1):
        super().__init__(reason)
        self.reason, self.code = reason, code


@dataclass
class Ctx:
    """What a command needs, built once per call: the tree, the environment, the streams, and the `Sessions` (made on first use,
    or given by a test)."""
    home: Path
    environ: dict
    out: TextIO
    err: TextIO
    sessions: Optional["Sessions"] = None
    ancestors: Optional[Callable[[], Iterable[str]]] = None   # the caller's ancestor session ids; a test's, else /proc
    argv: tuple = ()   # the words of the call, as given: the guard looks for a help flag in them

    def svc(self) -> "Sessions":
        if self.sessions is None:
            from debussy.service.sessions import Sessions
            self.sessions = Sessions.for_tree(self.home, self.environ, warn=lambda text: print(text, file=self.err))
        return self.sessions


def ctx_of(ctx: typer.Context) -> Ctx:
    return ctx.obj


# ------------------------------------------------------------------ the call

class _streams:
    """Click echoes to `sys.stdout` / `sys.stderr` when it prints help and errors: they are ours while the call runs."""
    def __init__(self, out: TextIO, err: TextIO):
        self.out, self.err = out, err

    def __enter__(self):
        self.saved = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = self.out, self.err

    def __exit__(self, *exc):
        sys.stdout, sys.stderr = self.saved


def _errors() -> tuple:
    from debussy.service.sessions import SessionError
    return (CliError, SessionError)


def run(app: typer.Typer, argv: list[str], obj: Ctx, *, prog_name: str = "debussy") -> int:
    """Run `app` on `argv` with `obj` as the context object and return the exit code."""
    out, err = obj.out, obj.err
    try:
        with _streams(out, err):
            got = app(argv, prog_name=prog_name, standalone_mode=False, obj=obj)
        return got if isinstance(got, int) else 0   # click returns an Exit's code instead of raising it when not standalone
    except _errors() as e:
        err.write(f"{e.reason}\n")
        return e.code
    except pydantic.ValidationError as e:   # a typed operation's rules (service/*_ops.py), one place for every verb
        err.write("".join(f"{'.'.join(map(str, x['loc'])) or 'request'}: {x['msg'].removeprefix('Value error, ')}\n" for x in e.errors()))
        return 2
    except typer.Exit as e:
        return e.exit_code
    except typer.Abort:
        return 1
    except Exception as e:   # a usage error: typer's own or click's (vendored by typer since 0.28), both carry these two
        if hasattr(e, "format_message") and isinstance(getattr(e, "exit_code", None), int):
            err.write(f"{e.format_message()}\n")
            return e.exit_code
        raise
