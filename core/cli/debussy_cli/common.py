"""common: what every noun of the CLI shares.

Exit codes, from a `DomainError`'s kind, in one place (`EXIT`; the rule is in `kernel/errors.py`): 0 done (a held message too),
1 not found, 2 invalid (a bad or missing option, a rejected request), 3 refused (a hard gate, a right, a conflict with the state).
`--json` prints the view as JSON. The caller is derived, never claimed: inside a session (DEBUSSY_SESSION_ID) it is that session,
else the director."""

from __future__ import annotations

import functools
import os
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import pydantic
import typer
from pydantic import BaseModel

from debussy.kernel.caller import DIRECTOR, Caller, director
from debussy.kernel.errors import DomainError, Kind, invalid, not_found

if TYPE_CHECKING:
    from debussy.build import Debussy

EXIT = {Kind.NOT_FOUND: 1, Kind.INVALID: 2, Kind.REFUSED: 3}

Json = Annotated[bool, typer.Option("--json", help="As JSON.")]


def declared(env: Mapping[str, str] | None = None) -> str:
    """The session this process runs in, as its environment declares it (DEBUSSY_SESSION_ID), or ''."""
    return (os.environ if env is None else env).get("DEBUSSY_SESSION_ID", "")


def caller_of(debussy: Debussy, env: Mapping[str, str] | None = None) -> Caller:
    """The declared session when the ledger knows it (by its uuid), else the Director, signed by the login the credentials hold (the
    anonymous one while there is none). A session declared and unknown is refused (`UNKNOWN_SESSION`), never taken for the Director: what
    it creates would be the Director's, outside its card's tree."""
    if sid := declared(env):
        try:
            return Caller("session", debussy.sessions.get(sid).session.id)
        except DomainError:
            raise not_found("UNKNOWN_SESSION", f"DEBUSSY_SESSION_ID {sid} n'est pas dans le ledger") from None
    login = debussy.settings.director.login()
    return director(login.login) if login and login.login else DIRECTOR


def guarded[**P, R](fn: Callable[P, R]) -> Callable[P, R]:
    """One exit-code mapping for every verb: a DomainError's kind gives it, a rejected request is 2."""

    @functools.wraps(fn)
    def wrapper(*a: P.args, **k: P.kwargs) -> R:
        try:
            return fn(*a, **k)
        except DomainError as e:
            typer.echo(str(e), err=True)
            raise typer.Exit(EXIT[e.kind]) from None
        except pydantic.ValidationError as e:
            typer.echo("".join(f"{'.'.join(map(str, x['loc'])) or 'request'}: {x['msg']}\n" for x in e.errors()), err=True, nl=False)
            raise typer.Exit(2) from None

    return wrapper


def read_text(file: Path) -> str:
    """A text file, read one way for every verb: not there (or unreadable) is not found, not UTF-8 text is invalid (2), with its path."""
    try:
        return file.read_text(encoding="utf-8")
    except OSError as e:
        raise not_found("FILE", f"{file}: {e.strerror}") from None
    except UnicodeDecodeError:
        raise invalid("FILE", f"{file}: not a UTF-8 text file") from None


def output[V: BaseModel](out: V, as_json: bool, text: Callable[[V], str]) -> None:
    typer.echo(out.model_dump_json(indent=2) if as_json else text(out))


def named(id: str, name: str) -> str:
    """An id with its name beside it (`k7m2qx « Atelier »`): the id is what the next command takes, the name what a person reads. A name
    that is the id (or none) says nothing more."""
    return f"{id} « {name} »" if name and name != id else id


def duration(s: int) -> str:
    """Seconds in words: `45s`, `12m`, `1h05`, `2d03h`."""
    if s < 60:
        return f"{s}s"
    m = s // 60
    if m < 60:
        return f"{m}m"
    return f"{m // 60}h{m % 60:02d}" if m < 1440 else f"{m // 1440}d{m % 1440 // 60:02d}h"
