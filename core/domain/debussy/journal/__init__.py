"""The module Journal (ADR 0062): the ordered, append-only journal of whatever holds one, which it knows only as an opaque owner
(`<kind>:<ref>`). A module of the domain, not a brick: it has no command, no route and no screen of its own; an owner writes its lines
and reads them back through it, and keeps what they mean (their kinds, their data) to itself. Every journal shares one sequence of
places, the order its readers judge on.

    journal = Journal(ledger)                   # its table, `journal` (SCHEMA_V1): a line per row, its place its number
    with ledger.lock, ledger.transaction():     # in the owner's transaction, with what it decides on:
        journal.write(Entry("ticket:12", at, actor, "opened", "…", state="new"))   # placed: the entry with its place (`id`)
    journal.of("ticket:12"); journal.of_each(["ticket:12", "ticket:13"], kinds=("opened",))   # each owner's lines, in order
    journal.last(["ticket:12", …], ("progress",))   # each owner's last line of these kinds
    journal.lines(owners=[…] | of_kind="ticket", state=, actor=, before=, limit=)   # a page of the last lines at a scope, and more?

No line is rewritten, and none removed while its owner stays: the ledger refuses it (two triggers of its table). `purge` removes the
journal of an owner that is itself deleted, in its transaction (SCHEMA_V2).

Behind it: model.py (`Entry`, the owner's form, pure), store.py (its table), service.py (`Journal`)."""

from debussy.journal.model import Entry
from debussy.journal.service import Journal
from debussy.journal.store import SCHEMA_V1, SCHEMA_V2

__all__ = ["SCHEMA_V1", "SCHEMA_V2", "Entry", "Journal"]
