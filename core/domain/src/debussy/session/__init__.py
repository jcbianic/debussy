"""session: the Session brick. A session is a Claude Code session Debussy runs for someone: told, run, read, stopped.

Its interface is `Sessions` and the views it takes and returns; that is all a caller outside the brick (the CLI, the gateway, another
brick, an extension) may import, from here:

    from debussy.session import Sessions, Tell, Start
    sessions.tell(Tell(name="demo", text="bonjour", start=Start(cwd=".")), caller)     # started | resumed | queued | held
    sessions.get("demo", steps=5); sessions.list(); sessions.stop("demo", caller, reason="fin"); sessions.sweep()
    sessions.tree("demo")      # the family of a session: its root and every sub-session below, with the messages between them

Behind it, the brick's own files:

    model.py    the words and the pure rules (Run, SessionEntry, Message, Event, rollup, settled)
    gates.py    may it run now? Go | Held | Refused, pure
    tree.py     the family of a session assembled from the ledger's rows (sub-sessions, who said what to whom), pure
    store.py    its tables in Debussy's one ledger (`debussy.schema`), and their SQL
    runner.py   the seam to Claude Code: `AgentRunner` and its adapter `ClaudeLocal`
    fake.py     the other adapter, `FakeAgent`, for tests
    service.py  `Sessions`
    views.py    the requests and the views (pydantic)

Refusals are `kernel.errors.DomainError`s."""

from __future__ import annotations

from importlib import import_module

# Loaded on first use (PEP 562), so a process that needs only one file of the brick (the runner's supervisor, started for every run)
# does not pay for the rest.
_WHERE = {
    "Sessions": "service",
    **dict.fromkeys(
        (
            "STATUSES",
            "Capacity",
            "Detail",
            "Listing",
            "MessageView",
            "RunView",
            "SessionView",
            "Start",
            "StepView",
            "Stop",
            "Stopped",
            "Swept",
            "Tell",
            "Told",
            "Tree",
            "TreeMessage",
            "TreeNode",
            "TreeRun",
        ),
        "views",
    ),
}
__all__ = list(_WHERE)


def __getattr__(name: str):
    if name not in _WHERE:
        raise AttributeError(f"module 'debussy.session' has no attribute {name!r}")
    return getattr(import_module(f"debussy.session.{_WHERE[name]}"), name)
