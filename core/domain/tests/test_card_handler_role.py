"""The migration that gives a card's orchestrator its new word (ADR 0073): the role the core gave it, `card-orchestrator`, becomes
`card-handler` in the assignments and the sessions, and nothing else of the ledger moves."""

from debussy import card as card_brick
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS


def test_the_migration_gives_the_card_orchestrator_role_its_new_word_and_changes_nothing_else(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V20)], migrate=True)
    old.db.execute(
        "INSERT INTO assignments (name, born_at, role, owner_kind, owner_ref, requester_kind, threshold, agent)"
        " VALUES ('card-7', 't', 'card-orchestrator', 'card', '7', 'engine', 80, '{}'),"
        " ('board-b', 't', 'architect', 'board', 'b', 'engine', 0, '')"
    )
    for sid, name, role, cost in (
        ("s1", "card-7", "card-orchestrator", 1.5),
        ("s2", "card-7.2", "card-orchestrator", 0.25),
        ("s3", "b", "architect", 3),
    ):
        old.db.execute(
            "INSERT INTO sessions (id, name, started_at, owner_kind, owner_ref, requester_kind, status, role, model, cost_usd)"
            f" VALUES ('{sid}', '{name}', 't', 'assignment', '1', 'director', 'done', '{role}', 'opus', {cost})"
        )
    old.db.execute("INSERT INTO agent_proposals (agent, assignment, proposed_at, file, why) VALUES ('card-orchestrator', 1, 't', 'f', 'w')")
    del old
    ledger = Ledger(
        path, MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V20) + 1], migrate=True
    )  # up to this one: the ids' rekey, after it, changes the roles
    assert [
        tuple(r) for r in ledger.db.execute("SELECT id, name, role, owner_kind, owner_ref, threshold FROM assignments ORDER BY id")
    ] == [
        (1, "card-7", "card-handler", "card", "7", 80),
        (2, "board-b", "architect", "board", "b", 0),
    ]
    assert [tuple(r) for r in ledger.db.execute("SELECT id, name, role, cost_usd FROM sessions ORDER BY id")] == [
        ("s1", "card-7", "card-handler", 1.5),
        ("s2", "card-7.2", "card-handler", 0.25),
        ("s3", "b", "architect", 3),
    ]
    assert ledger.db.execute("SELECT agent, assignment FROM agent_proposals").fetchone()[:] == (
        "card-orchestrator",
        1,
    )  # a proposal keeps its file
