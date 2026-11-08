"""debussy_template: the skeleton of an extension. Replace this line with the intent, in one sentence (see ../../README.md).

An extension names the core; the core never names an extension. This one only uses the core's public verbs (`debussy.session`, the
brick's interface), and speaks as the engine's entry named after it, so the ledger shows who asked (the requester `engine:<name>`;
the owner of what it starts is `external` unless it names one). Delete `example` and write the first thing the intent needs; keep
the shape: the package `debussy_<name>`, its tests in `tests/test_<name>.py`."""
from __future__ import annotations

from debussy.kernel.caller import engine
from debussy.kernel.errors import DomainError
from debussy.session import Sessions, Start, Tell, Told

NAME = "template"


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
