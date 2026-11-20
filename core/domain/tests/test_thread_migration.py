"""`agent.SCHEMA_V9` gives each assignment of a ledger from before it the thread its name said (ADR 0073, H6): the last reading of the
names, frozen in a migration. One case per category."""

from debussy import agent, ids
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger


def before_the_rekey(path):
    """The ledger as the migration under test leaves it: opened to the entry before the rekey, which rewrites the keys of what it cites."""
    return Ledger(path, MIGRATIONS[: MIGRATIONS.index(ids.SCHEMA_V2)], migrate=True)


BEFORE = MIGRATIONS[: MIGRATIONS.index(agent.SCHEMA_V9)]

CASES = [
    ("master-livraison", "board", "livraison", "master"),
    ("master-livraison.3", "board", "livraison", "master"),
    ("stage-livraison-staging", "board", "livraison", "stage:staging"),
    ("stage-a-b-c-prod", "board", "a-b-c", "stage:prod"),
    ("task-livraison-2", "board", "livraison", "task:2"),
    ("talk-lead", "director", "", "talk"),
    ("talk-lead.2", "director", "", "talk"),
    ("agent-lead", "assignment", "1", "about:lead"),
    ("agent-lead.2", "assignment", "1", "about:lead"),
    ("keeper-1", "ticket", "7", ""),
    ("orchestrator-9", "card", "9", ""),
    ("talk-lead.x", "director", "", ""),
]


def test_a_ledger_from_before_gets_each_assignment_the_thread_its_name_said(tmp_path):
    old = Ledger(tmp_path / "old.sqlite", BEFORE)
    for i, (name, kind, ref, _) in enumerate(CASES, 1):
        old.db.execute(
            "INSERT INTO assignments (id, name, born_at, role, owner_kind, owner_ref, requester_kind) VALUES (?, ?, '2026-11-01T00:00:00Z', 'lead', ?, ?, 'director')",
            (i, name, kind, ref),
        )
    old.db.close()
    new = before_the_rekey(tmp_path / "old.sqlite")
    got = [r[0] for r in new.db.execute("SELECT thread FROM assignments ORDER BY id")]
    assert got == [thread for *_, thread in CASES]


def test_an_assignment_born_after_has_the_thread_it_was_born_with(tmp_path):
    ledger = open_ledger(tmp_path / "new.sqlite")
    cols = {r[1]: r[4] for r in ledger.db.execute("PRAGMA table_info(assignments)")}
    assert cols["thread"] == "''"
