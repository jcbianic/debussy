"""The module Journal (ADR 0062): the ordered, append-only journal of whatever holds one, which it knows only as an opaque owner
(`<kind>:<ref>`). A module of the domain, not a brick: it has no command, no route and no screen of its own; an owner writes its lines
and reads them back through it, and keeps what they mean (their kinds, their data) to itself. Every journal shares one sequence of
places, the order its readers judge on.

    journal = Journal(ledger)                   # its table, `journal` (SCHEMA_V1): a line per row, its place its number
    with ledger.lock, ledger.transaction():     # in the owner's transaction, with what it decides on:
        journal.write(Entry("ticket:12", at, actor, "opened", "…", state="new"))   # placed: the entry with its place (`id`)
    journal.of("ticket:12"); journal.of_each(["ticket:12", "ticket:13"], kinds=("opened",))   # each owner's lines, in order
    journal.last(["ticket:12", …], ("progress",))   # each owner's last line of these kinds
    journal.lines(owners=[…], owner_kinds=[…], kinds=[…], state=, actor=, before=, after=, since=, until=, limit=)   # a window of the lines at a scope, and more?
    journal = Journal(ledger, readers=(tickets.reader(), shelves.reader()))   # each reader: its `kind`, the `owners(scope)` a scope reaches
                                                # (`ALL`, or a list), the `read(entries)` of their lines as `Line`s
    journal.page("shelf:a", actor=, state=, kinds=, day= | before= | after=)   # `Page`: a UTC day of the lines at a scope, merged in the order of
                                                # their places, at most 500; `more`, are there older ones (newer, for `after`)

No line is rewritten, and none removed while its owner stays: the ledger refuses it (two triggers of its table). `purge` removes the
journal of an owner that is itself deleted, in its transaction (SCHEMA_V2).

Behind it: model.py (`Entry`, the owner's form, pure), views.py (`Line`, `Page`, pure), store.py (its table), service.py (`Journal`).

`digest.py`: what a scope did over some UTC days, counted, pure.
"""

from debussy.journal.model import Entry
from debussy.journal.service import ALL, Every, Journal, Reader
from debussy.journal.store import SCHEMA_V1, SCHEMA_V2, SCHEMA_V3
from debussy.journal.views import Digest, End, FileRef, Line, Page, Role, Tone, Wait, Weight

__all__ = [
    "ALL",
    "SCHEMA_V1",
    "SCHEMA_V2",
    "SCHEMA_V3",
    "Digest",
    "End",
    "Entry",
    "Every",
    "FileRef",
    "Journal",
    "Line",
    "Page",
    "Reader",
    "Role",
    "Tone",
    "Wait",
    "Weight",
]
