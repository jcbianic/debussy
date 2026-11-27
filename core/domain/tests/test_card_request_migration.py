"""`card.SCHEMA_V23` adds `cards.asked_from` and fills it for the cards that make an agent learn, which were requests from that agent
(ADR 0101): a ledger migrated from the version before it, with a learning card, a plain one and a card already asked from nowhere."""

from debussy import card
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger

BEFORE = MIGRATIONS[: MIGRATIONS.index(card.SCHEMA_V23)]


def add_card(db, title, learns=""):
    db.execute(
        "INSERT INTO cards (title, created_at, updated_at, requester_kind, requester_ref, learns)"
        " VALUES (?, '2026-11-01T00:00:00Z', '2026-11-01T00:00:00Z', 'director', '', ?)",
        (title, learns),
    )


def test_a_learning_card_already_there_is_asked_from_its_agent(tmp_path):
    old = Ledger(tmp_path / "old.sqlite", BEFORE, migrate=True)
    add_card(old.db, "Apprendre : Ravel", learns="lead")
    add_card(old.db, "À la main")
    old.db.commit()
    old.db.close()
    migrated = open_ledger(tmp_path / "old.sqlite", migrate=True)
    found = {r["title"]: r["asked_from"] for r in migrated.db.execute("SELECT title, asked_from FROM cards")}
    assert found == {"Apprendre : Ravel": "agent:lead", "À la main": ""}
