"""The migration that gives the stewards their new word (ADR 0074): the roles of the four posts and the names the core composed for the
conversations of a board's steward and for the instance's, in the assignments and the sessions; and nothing else of the ledger moves."""

from debussy import board as board_brick
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS

ASSIGNMENTS = (  # id, name, role, owner_kind, owner_ref
    (1, "master-b", "board-master", "board", "b"),
    (2, "master-b.2", "board-master", "board", "b"),
    (3, "instance-master", "instance-master", "instance", "i"),
    (4, "instance-master.2", "instance-master", "instance", "i"),
    (5, "stage-b-review", "stage-master", "board", "b"),
    (6, "task-b-1", "task-master", "board", "b"),
    (7, "card-7", "card-handler", "card", "7"),
    (8, "master-x", "developer", "card", "7"),  # not a conversation of a steward: owned by a card
    (9, "agent-hr", "instance", "assignment", "3"),
)


def seeded(path):
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(board_brick.SCHEMA_V15)], migrate=True)
    for id, name, role, kind, ref in ASSIGNMENTS:
        old.db.execute(
            "INSERT INTO assignments (id, name, born_at, role, owner_kind, owner_ref, requester_kind, threshold, agent)"
            f" VALUES ({id}, '{name}', 't', '{role}', '{kind}', '{ref}', 'engine', 80, '{{}}')"
        )
        old.db.execute(
            "INSERT INTO sessions (id, name, started_at, owner_kind, owner_ref, requester_kind, status, role, model, cost_usd, title)"
            f" VALUES ('s{id}', '{name}', 't', 'assignment', '{id}', 'director', 'done', '{role}', 'opus', {id}.5, 'Master du board b')"
        )
    old.db.execute("INSERT INTO agent_proposals (agent, assignment, proposed_at, file, why) VALUES ('board-master', 1, 't', 'f', 'w')")


def test_the_migration_gives_the_four_roles_and_the_composed_names_their_new_word_and_changes_nothing_else(tmp_path):
    path = tmp_path / "l.sqlite"
    seeded(path)
    ledger = Ledger(
        path, MIGRATIONS[: MIGRATIONS.index(board_brick.SCHEMA_V15) + 1], migrate=True
    )  # up to this one: the ids' rekey, after it, changes the roles
    assert [
        tuple(r) for r in ledger.db.execute("SELECT id, name, role, owner_kind, owner_ref, threshold FROM assignments ORDER BY id")
    ] == [
        (1, "steward-b", "board-steward", "board", "b", 80),
        (2, "steward-b.2", "board-steward", "board", "b", 80),
        (3, "instance-steward", "instance-steward", "instance", "i", 80),
        (4, "instance-steward.2", "instance-steward", "instance", "i", 80),
        (5, "stage-b-review", "stage-steward", "board", "b", 80),
        (6, "task-b-1", "task-steward", "board", "b", 80),
        (7, "card-7", "card-handler", "card", "7", 80),
        (8, "master-x", "developer", "card", "7", 80),
        (9, "agent-hr", "instance", "assignment", "3", 80),
    ]
    assert [tuple(r) for r in ledger.db.execute("SELECT id, name, role, owner_ref, cost_usd, title FROM sessions ORDER BY owner_ref")] == [
        ("s1", "steward-b", "board-steward", "1", 1.5, "Master du board b"),  # a title is history
        ("s2", "steward-b.2", "board-steward", "2", 2.5, "Master du board b"),
        ("s3", "instance-steward", "instance-steward", "3", 3.5, "Master du board b"),
        ("s4", "instance-steward.2", "instance-steward", "4", 4.5, "Master du board b"),
        ("s5", "stage-b-review", "stage-steward", "5", 5.5, "Master du board b"),
        ("s6", "task-b-1", "task-steward", "6", 6.5, "Master du board b"),
        ("s7", "card-7", "card-handler", "7", 7.5, "Master du board b"),
        ("s8", "master-x", "developer", "8", 8.5, "Master du board b"),
        ("s9", "agent-hr", "instance", "9", 9.5, "Master du board b"),
    ]
    assert ledger.db.execute("SELECT agent, assignment FROM agent_proposals").fetchone()[:] == (
        "board-master",
        1,
    )  # a proposal keeps its file
