"""debussy_template: the skeleton of an extension. Replace this line with the intent, in one sentence (see ../../README.md).

An extension names the core; the core never names an extension. This one only uses the core's public verbs (`debussy.session`, the
brick's interface), and speaks as the engine's entry named after it, so the ledger shows who asked (the requester `engine:<name>`;
the owner of what it starts is `external` unless it names one). Delete `example` and write the first thing the intent needs; keep
the shape: the package `debussy_<name>`, its tests in `tests/test_<name>.py`. What it takes of the core is the part listed in
`core/domain/debussy/interface.json`: a name outside it fails `test_an_extension_takes_of_the_core_only_its_part`."""

from __future__ import annotations

from typing import TYPE_CHECKING

from debussy.kernel.caller import engine
from debussy.kernel.errors import DomainError
from debussy.kernel.extension import config
from debussy.session import Sessions, Start, Tell, Told

if TYPE_CHECKING:
    from debussy.build import Debussy

NAME = "template"
OPTIONS: set[str] = set()  # the keys its table `[extensions.<name>]` may hold


def wire(debussy: Debussy) -> None:
    """What Debussy calls once at start, when the instance declares the extension (the entry point of its package designates it). It
    reads its configuration, `[extensions.<name>]`, and refuses what it does not know by raising: Debussy then starts without it and
    `debussy instance show` says why."""
    if unknown := sorted(set(config(debussy.settings.instance, NAME)) - OPTIONS):
        raise ValueError(f"clé inconnue {unknown[0]!r}")


def example(sessions: Sessions, text: str) -> Told:
    """A placeholder: say `text` to the session `<name>-example`, starting it only if it is new (start options are for a new name).
    The requester and the sender are the extension, `engine:<name>`."""
    name = f"{NAME}-example"
    try:
        sessions.get(name)
        start = None
    except DomainError:
        start = Start()
    return sessions.tell(Tell(name=name, text=text, start=start), engine(NAME))
