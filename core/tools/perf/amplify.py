"""amplify: multiplies a COPY of a ledger by K (cards, assignments, sessions, runs, journal, artifacts, messages, events), deterministic.

    python amplify.py <copy.sqlite> <K>

Copies k=1..K-1: cards and assignments +k*100000, sessions and runs suffixed `~k`; whatever was alive is stopped (nothing runs).
It writes in place: give it a copy, never the live ledger (see README.md). Card 146's bench tool, run by hand, outside CI."""

from __future__ import annotations

import sqlite3
import sys
from typing import Any

TABLES = ("cards", "assignments", "sessions", "runs", "journal", "artifacts", "messages", "events")
ORIGINAL = "id NOT LIKE '%~%'"


def suffixed(col: str) -> str:
    """A session or run id, copied: suffixed `~k`, an empty one left empty."""
    return f"CASE WHEN {col} = '' THEN '' ELSE {col} || '~' || :k END"


def shifted(col: str) -> str:
    """A card or assignment number kept as text in an owner or requester ref, moved by the copy's offset."""
    return f"CAST(CAST({col} AS INTEGER) + :o AS TEXT)"


def amplify(db: sqlite3.Connection, copies: int) -> None:
    """Add `copies - 1` copies of what the ledger holds."""
    db.execute("PRAGMA foreign_keys=OFF")
    with db:
        for k in range(1, copies):
            p: dict[str, Any] = {"k": str(k), "o": k * 100000}

            def copy(table: str, where: str, *, p: dict[str, Any] = p, **sub: str) -> None:
                cols = [r[1] for r in db.execute(f"PRAGMA table_info({table})")]
                sel = ", ".join(sub.get(c, c) for c in cols)
                db.execute(f"INSERT INTO {table} ({', '.join(cols)}) SELECT {sel} FROM {table} WHERE {where}", p)

            def by_session(kind: str, ref: str) -> str:
                return f"CASE WHEN {kind} = 'session' THEN {suffixed(ref)} ELSE {ref} END"

            copy(
                "cards",
                "id < 100000",
                id="id + :o",
                parent="CASE WHEN parent = 0 THEN 0 ELSE parent + :o END",
                issue="''",
            )
            copy(
                "assignments",
                "id < 100000",
                id="id + :o",
                name="name || '~' || :k",
                owner_ref=f"CASE WHEN owner_kind IN ('card','assignment') THEN {shifted('owner_ref')} ELSE owner_ref END",
                requester_ref=by_session("requester_kind", "requester_ref"),
            )
            copy(
                "sessions",
                ORIGINAL,
                id=suffixed("id"),
                name="name || '~' || :k",
                status="CASE WHEN status IN ('held','starting','running') THEN 'stopped' ELSE status END",
                owner_ref=(
                    f"CASE WHEN owner_kind = 'assignment' THEN {shifted('owner_ref')} "
                    f"WHEN owner_kind = 'session' THEN {suffixed('owner_ref')} ELSE owner_ref END"
                ),
                requester_ref=by_session("requester_kind", "requester_ref"),
            )
            copy(
                "runs",
                ORIGINAL,
                id=suffixed("id"),
                session_id=suffixed("session_id"),
                pid="NULL",
                status="CASE WHEN status IN ('starting','running') THEN 'stopped' ELSE status END",
                by_ref=by_session("by_kind", "by_ref"),
            )
            copy("run_models", "run_id NOT LIKE '%~%'", run_id=suffixed("run_id"))
            copy("run_skills", "run_id NOT LIKE '%~%'", run_id=suffixed("run_id"))
            copy("session_model_base", "session_id NOT LIKE '%~%'", session_id=suffixed("session_id"))
            copy(
                "messages",
                "session_id NOT LIKE '%~%'",
                id="NULL",
                session_id=suffixed("session_id"),
                run_id=suffixed("run_id"),
                sender_ref=by_session("sender_kind", "sender_ref"),
            )
            copy(
                "events",
                "session_id NOT LIKE '%~%'",
                id="NULL",
                session_id=suffixed("session_id"),
                run_id=suffixed("run_id"),
                actor_ref=by_session("actor_kind", "actor_ref"),
            )
            original_card = "(owner_kind <> 'card' OR CAST(owner_ref AS INTEGER) < 100000)"
            copy(
                "journal",
                f"id <= (SELECT max(id) FROM journal WHERE owner_ref NOT LIKE '%~%' AND {original_card}) "
                f"AND {original_card} AND actor_ref NOT LIKE '%~%'",
                id="NULL",
                owner_ref=f"CASE WHEN owner_kind = 'card' THEN {shifted('owner_ref')} ELSE owner_ref END",
                actor_ref=by_session("actor_kind", "actor_ref"),
            )
            copy(
                "artifacts",
                original_card,
                owner_ref=f"CASE WHEN owner_kind = 'card' THEN {shifted('owner_ref')} ELSE owner_ref || '~' || :k END",
                actor_ref=by_session("actor_kind", "actor_ref"),
            )


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    db = sqlite3.connect(argv[1])
    amplify(db, int(argv[2]))
    print("fk violations:", len(db.execute("PRAGMA foreign_key_check").fetchall()))
    for t in TABLES:
        print(t, db.execute(f"SELECT count(*) FROM {t}").fetchone()[0])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
