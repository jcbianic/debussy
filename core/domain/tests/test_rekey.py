"""`ids.SCHEMA_V2` and `schema.REKEYED` give each board and each agent a ledger cites an emitted id, and rewrite the ledger under it (ADR 0076,
H7 and H8): a migration may change the key of a row's owner, never the row's content. The journal is translated in place."""

import sqlite3

import pytest

from debussy import ids
from debussy.ids import is_issued
from debussy.kernel.sqlite import Ledger, _statements
from debussy.schema import MIGRATIONS, REKEYED, open_ledger

BEFORE = MIGRATIONS[: MIGRATIONS.index(ids.SCHEMA_V2)]
AT = "2026-11-01T00:00:00Z"
TEXT_OF_THE_PAST = "built by developer on board alpha"


def old_ledger(path):
    """A ledger as it was before the rekey, with a row in every table that cites a board or an agent, and the journal's lines."""
    led = Ledger(path, BEFORE)
    run = led.db.execute
    run("INSERT INTO ids (id, kind, at) VALUES ('k7m2qx', 'board', ?)", (AT,))  # a board already emitted keeps its id
    for b in ("alpha", "k7m2qx"):
        run(
            "INSERT INTO boards (id, name, definition, created_at, updated_at, requester_kind) VALUES (?, ?, ?, ?, ?, 'director')",
            (b, b.title(), f"# {b}", AT, AT),
        )
        run(f"INSERT INTO board_capacity (board, capacity) VALUES ('{b}', 2)")
        run(f"INSERT INTO board_preset (board, preset) VALUES ('{b}', 'p')")
        run(f"INSERT INTO board_pause (board, since) VALUES ('{b}', '{AT}')")
        run(f"INSERT INTO board_queue_share (board, share) VALUES ('{b}', 1)")
        run(f"INSERT INTO board_clones (board, path) VALUES ('{b}', '/x')")
        run(f"INSERT INTO board_repository_clones (board, repository, path) VALUES ('{b}', 'r', '/x')")
        run(f"INSERT INTO board_state_capacity (board, state, capacity) VALUES ('{b}', 's', 1)")
        run(f"INSERT INTO board_state_pause (board, state, since) VALUES ('{b}', 's', '{AT}')")
        run(f"INSERT INTO board_issue_groups (board, id, label, state) VALUES ('{b}', 'g', 'l', 's')")
        run(f"INSERT INTO card_off (board, what, since) VALUES ('{b}', 'routine:r', '{AT}')")
        run(
            "INSERT INTO cards (title, board, state, created_at, updated_at, requester_kind) VALUES (?, ?, 'new', ?, ?, 'director')",
            (b, b, AT, AT),
        )
    run("INSERT INTO card_watch (card_id, watcher) VALUES (1, 'task-alpha-1')")
    for i, (role, kind, ref, thread) in enumerate(
        [
            ("developer", "board", "alpha", "steward"),
            ("architect", "card", "1", "task:1"),
            ("hr", "agent", "reviewer", "about:developer"),
            ("", "director", "", "talk"),
        ],
        1,
    ):
        run(
            "INSERT INTO assignments (id, name, born_at, role, owner_kind, owner_ref, requester_kind, thread, brief, agent) VALUES (?, ?, ?, ?, ?, ?, 'director', ?, ?, ?)",
            (i, f"name-{role}-alpha", AT, role, kind, ref, thread, TEXT_OF_THE_PAST, f'{{"id": "{role}"}}'),
        )
        run(
            "INSERT INTO sessions (id, name, started_at, owner_kind, owner_ref, requester_kind, status, role) VALUES (?, ?, ?, ?, ?, 'director', 'done', ?)",
            (f"s{i}", f"name-{role}-alpha", AT, "board" if i == 1 else "assignment", "alpha" if i == 1 else str(i), role),
        )
    run(
        "INSERT INTO sessions (id, name, started_at, owner_kind, owner_ref, requester_kind, status, role) VALUES ('s9', 'x', ?, 'assignment', '9', 'director', 'done', 'tester')",
        (AT,),
    )
    run(
        "INSERT INTO jobs (owner, command, cwd, state, requested_at, timeout_s, group_key) VALUES ('s1', 'c', '/', 'queued', ?, 1, 'alpha')",
        (AT,),
    )
    run(
        "INSERT INTO jobs (owner, command, cwd, state, requested_at, timeout_s, group_key) VALUES ('s1', 'c', '/', 'done', ?, 1, 'k7m2qx')",
        (AT,),
    )
    lines = [("board", "alpha"), ("board", "k7m2qx"), ("card", "1"), ("board", "alpha"), ("agent", "developer")]
    for kind, ref in lines:
        run(
            "INSERT INTO journal (owner_kind, owner_ref, at, actor_kind, actor_ref, kind, text, data, state) VALUES (?, ?, ?, 'session', 's1', 'note', ?, '{\"board\": \"alpha\"}', 'new')",
            (kind, ref, AT, TEXT_OF_THE_PAST),
        )
    run(
        "INSERT INTO artifacts (owner_kind, owner_ref, place, at, actor_kind, type, name) VALUES ('board', 'alpha', 1, ?, 'director', 'doc', 'd')",
        (AT,),
    )
    run(
        "INSERT INTO artifacts (owner_kind, owner_ref, place, at, actor_kind, type, name) VALUES ('card', '1', 1, ?, 'director', 'doc', 'd')",
        (AT,),
    )
    led.db.close()
    return path


def journal_of(db):
    return db.execute("SELECT id, at, actor_kind, actor_ref, kind, text, data, state FROM journal ORDER BY id").fetchall()


def test_every_board_and_agent_the_ledger_cites_gets_an_emitted_id_and_the_ledger_is_rewritten_under_it(tmp_path):
    path = old_ledger(tmp_path / "l.sqlite")
    led = open_ledger(path, migrate=True)
    new = {(r["kind"], r["old"]): r["new"] for r in led.db.execute("SELECT kind, old, new FROM id_rekey")}
    assert set(new) == {
        ("board", "alpha"),
        ("agent", "developer"),
        ("agent", "architect"),
        ("agent", "hr"),
        ("agent", "tester"),
        ("agent", "reviewer"),
    }
    assert all(is_issued(n) for n in new.values()) and len(set(new.values())) == len(new)
    assert {r["id"]: r["kind"] for r in led.db.execute("SELECT id, kind FROM ids")} == {
        "k7m2qx": "board",
        **{n: k for (k, _), n in new.items()},
    }
    one = lambda sql: [r[0] for r in led.db.execute(sql)]  # noqa: E731
    a, dev = new[("board", "alpha")], new[("agent", "developer")]
    assert one("SELECT id FROM boards ORDER BY id") == sorted([a, "k7m2qx"])
    for table in (
        "board_capacity",
        "board_preset",
        "board_pause",
        "board_queue_share",
        "board_clones",
        "board_repository_clones",
        "board_state_capacity",
        "board_state_pause",
        "board_issue_groups",
        "board_routine_off",  # born after the rekey: its rows are those `card_off` kept, rewritten by it
    ):
        assert one(f"SELECT board FROM {table} ORDER BY board") == sorted([a, "k7m2qx"]), table
    assert one("SELECT board FROM cards ORDER BY id") == [a, "k7m2qx"]
    assert one("SELECT group_key FROM jobs ORDER BY id") == [a, "k7m2qx"]
    assert one("SELECT owner_ref FROM assignments WHERE owner_kind = 'board'") == [a]
    assert one("SELECT owner_ref FROM sessions WHERE owner_kind = 'board'") == [a]
    assert one("SELECT owner_ref FROM artifacts WHERE owner_kind = 'board'") == [a]
    assert one("SELECT owner_ref FROM artifacts WHERE owner_kind = 'card'") == ["1"]
    assert one("SELECT role FROM assignments ORDER BY id") == [dev, new[("agent", "architect")], new[("agent", "hr")], ""]
    assert one("SELECT role FROM sessions ORDER BY id") == [
        dev,
        new[("agent", "architect")],
        new[("agent", "hr")],
        "",
        new[("agent", "tester")],
    ]
    assert one("SELECT thread FROM assignments ORDER BY id") == ["steward", "task:1", f"about:{dev}", "talk"]
    assert one("SELECT owner_ref FROM assignments WHERE owner_kind = 'agent'") == [
        new[("agent", "reviewer")]
    ]  # an agent owns what it was asked
    assert led.db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_the_history_is_not_touched(tmp_path):
    path = old_ledger(tmp_path / "l.sqlite")
    led = open_ledger(path, migrate=True)
    assert {r[0] for r in led.db.execute("SELECT brief FROM assignments")} == {TEXT_OF_THE_PAST}
    assert [r[0] for r in led.db.execute("SELECT agent FROM assignments ORDER BY id")] == [
        '{"id": "developer"}',
        '{"id": "architect"}',
        '{"id": "hr"}',
        '{"id": ""}',
    ]
    assert led.db.execute("SELECT name FROM assignments ORDER BY id").fetchone()[0] == "name-developer-alpha"
    assert led.db.execute("SELECT name FROM sessions WHERE id = 's1'").fetchone()[0] == "name-developer-alpha"
    assert led.db.execute("SELECT count(*) FROM board_watch").fetchone()[0] == 0  # the task stewards are born again at the next stop


def test_the_journal_has_the_same_lines_and_only_its_owners_change(tmp_path):
    path = old_ledger(tmp_path / "l.sqlite")
    before = sqlite3.connect(path)
    lines_before = journal_of(before)
    before.close()
    led = open_ledger(path, migrate=True)
    new = {r["old"]: r["new"] for r in led.db.execute("SELECT old, new FROM id_rekey")}
    assert [tuple(r) for r in journal_of(led.db)] == [tuple(r) for r in lines_before]
    assert [tuple(r) for r in led.db.execute("SELECT owner_kind, owner_ref FROM journal ORDER BY id")] == [
        ("board", new["alpha"]),
        ("board", "k7m2qx"),
        ("card", "1"),
        ("board", new["alpha"]),
        ("agent", new["developer"]),
    ]


def test_the_journal_goes_on_where_it_stopped_and_its_triggers_still_refuse(tmp_path):
    led = open_ledger(old_ledger(tmp_path / "l.sqlite"), migrate=True)
    last = led.db.execute("SELECT max(id) FROM journal").fetchone()[0]
    led.db.execute("INSERT INTO journal (owner_kind, owner_ref, at, actor_kind, kind) VALUES ('card', '1', ?, 'director', 'note')", (AT,))
    assert led.db.execute("SELECT max(id) FROM journal").fetchone()[0] == last + 1
    with pytest.raises(sqlite3.IntegrityError, match="never rewritten"):
        led.db.execute("UPDATE journal SET text = 'x'")
    with pytest.raises(sqlite3.IntegrityError, match="never removed"):
        led.db.execute("DELETE FROM journal")


def test_the_rekey_is_idempotent_on_what_is_already_emitted(tmp_path):
    led = open_ledger(old_ledger(tmp_path / "l.sqlite"), migrate=True)
    assert led.db.execute("SELECT count(*) FROM id_rekey WHERE new = 'k7m2qx' OR old = 'k7m2qx'").fetchone()[0] == 0


def test_a_ledger_that_cites_nothing_draws_nothing(tmp_path):
    led = open_ledger(tmp_path / "empty.sqlite")
    assert led.db.execute("SELECT count(*) FROM id_rekey").fetchone()[0] == 0


def _raw_before(path):
    db = sqlite3.connect(path, isolation_level=None)
    for sql in BEFORE:
        for statement in _statements(sql):
            db.execute(statement)
    return db


def _apply(db, sql):
    for statement in _statements(sql):
        db.execute(statement)


def test_a_draw_that_meets_an_existing_id_fails_the_migration(tmp_path):
    db = _raw_before(tmp_path / "c.sqlite")
    db.create_function("random", 0, lambda: 0)  # every draw is the same id: 'a' then five '0'
    db.execute(
        "INSERT INTO boards (id, name, definition, created_at, updated_at, requester_kind) VALUES ('alpha', 'A', '', ?, ?, 'director')",
        (AT, AT),
    )
    _apply(db, ids.SCHEMA_V2)  # one draw alone is fine: it is inscribed
    (drawn,) = db.execute("SELECT new FROM id_rekey").fetchone()
    assert db.execute("SELECT kind FROM ids WHERE id = ?", (drawn,)).fetchone()[0] == "board"
    db.execute("DROP TABLE id_rekey")
    db.execute(
        "INSERT INTO boards (id, name, definition, created_at, updated_at, requester_kind) VALUES ('beta', 'B', '', ?, ?, 'director')",
        (AT, AT),
    )
    with pytest.raises(sqlite3.IntegrityError):  # two draws that meet, or one that meets the registry
        _apply(db, ids.SCHEMA_V2)


def test_a_failing_rekey_leaves_the_file_at_its_version_and_replays(tmp_path):
    path = tmp_path / "l.sqlite"
    old_ledger(path)
    rekey = MIGRATIONS.index(REKEYED)  # the rekey is not the last migration: those a later card adds come after it
    with pytest.raises(sqlite3.OperationalError):
        Ledger(path, (*MIGRATIONS[:rekey], "UPDATE nowhere SET x = 1;", *MIGRATIONS[rekey + 1 :]), migrate=True)
    db = sqlite3.connect(path)
    assert db.execute("PRAGMA user_version").fetchone()[0] == rekey
    assert db.execute("SELECT count(*) FROM id_rekey").fetchone()[0] == 6
    db.close()
    led = open_ledger(path, migrate=True)
    assert led.version == len(MIGRATIONS) and MIGRATIONS[rekey] == REKEYED


# What each TEXT column of the migrated schema is to the rekey: translated, history (a fact of the past, kept word for word) or
# without an id. A column that arrives and is none of these fails the guard: name it here, and translate it in `REKEYED` if it cites one.
TRANSLATED = {
    "artifacts": "owner_ref",
    "assignments": "role owner_ref thread",
    "board_capacity": "board",
    "board_clones": "board",
    "board_issue_groups": "board",
    "board_pause": "board",
    "board_preset": "board",
    "board_queue_share": "board",
    "board_repository_clones": "board",
    "board_state_capacity": "board",
    "board_state_pause": "board",
    "boards": "id",
    "cards": "board",
    "jobs": "group_key",
    "journal": "owner_ref",
    "sessions": "role owner_ref",
}
HISTORY = {
    "artifacts": "actor_ref name file url token content",
    "assignments": "name requester_ref title brief args kit agent cwd",
    "boards": "name definition requester_ref",
    "cards": "title brief requester_ref issue",
    "events": "actor_ref session_id run_id detail",
    "jobs": "owner command cwd env owner_name owner_where",  # owner_where: keys and names copied at the deposit, a column born after the rekey (see the test)
    "journal": "actor_ref text data",
    "messages": "session_id body run_id sender_ref files",
    "run_models": "run_id",
    "run_servers": "run_id",
    "run_skills": "run_id",
    "run_tools": "run_id",
    "runs": "id session_id result transcript by_ref",
    "session_model_base": "session_id",
    "sessions": "id name requester_ref cwd archived_reason title args kit",
}
WITHOUT_ID = {
    "account": "expected seen seen_at",
    "artifacts": "owner_kind at actor_kind type commit_sha commit_at",
    "assignments": "born_at owner_kind requester_kind model effort outcome runner",  # runner: the uuid a runner is given (ADR 0106)
    "board_issue_groups": "id label state assignee milestone status repository kind labels",  # kind, labels: born after the rekey (card 442): what a group reads and the labels a pull group reads by, citing no board nor agent
    "board_lots": "board folded name goal state",  # born after the rekey (card 568): its board is written under the id the rekey drew, citing no agent
    "board_repository_clones": "repository path",
    "board_clones": "path",
    "board_state_capacity": "state",
    "board_state_pause": "state since",
    "board_hidden": "board director since",  # born after the rekey (card 287): no row existed then, none to translate
    "board_pause": "since",
    "board_preset": "preset",
    "board_post_off": "board post since",  # born after the rekey (card 410): the rows `card_off` kept for the stewards, rewritten by it
    "board_told": "board kind key",  # born after the rekey (card 410): what Board told its stewards, taken from `card_told` rows that hold a state and its stamp, never an old board or agent id; the board is an id already emitted
    "board_routine_off": "board routine since",  # born after the rekey, of the rows of `card_off` it rewrote: none is left to translate
    "boards": "created_at updated_at requester_kind",
    "card_pause": "since reason held",
    "card_follow": "told",  # born after the rekey (card 531): a position of the followed card (its state, its stamps), never a board or an agent id
    "card_told": "kind key",
    "board_watch": "board watcher",  # born after the rekey (card 410): it took over `card_watch`, which the rekey emptied; the board is an id already emitted
    "cards": "state created_at updated_at requester_kind archived_at type state_at routine brief_files learns asked_from director theme tuning pull lot",  # pull: a pull request's reference `owner/name#42`, born after the rekey, citing no board nor agent (card 442); theme: a short name of the product, born after the rekey and citing no board nor agent; lot: the name of a lot of its board, born after the rekey and citing no board nor agent (card 568); # learns, asked_from: emitted ids, born after the rekey: none was ever old; director: a login, no id
    "debussy_engine": "root version commit_id at",  # the Debussy that serves the ledger: a path, a version, a commit (card 77)
    "events": "at actor_kind verb outcome",
    "host_samples": "at",
    "ids": "id kind at",
    "jobs": "state requested_at started_at ended_at stopped_by told_at label",  # stopped_by: "" or "memory"; label: a few words that say what the job is for (#844)
    "journal": "owner_kind at actor_kind kind state",
    "journal_purged": "owner_kind owner_ref",  # empty outside a purge
    "messages": "at state delivered_at sender_kind",
    "queue_ceilings": "hold_at paused_at",
    "quota_pace": "mode kind set_at",
    "account_providers": "harness added_at",  # card 463: a harness's word (claude, vibe) and a stamp: no board, no agent
    "quota_probe": "harness reading probed_at problem",
    "quota_samples": "harness at kind resets_at",
    "instructions": "digest persona text",  # the text a run was given, kept as it was: a record with no id, never rewritten
    "runners": "id director name joined_at seen_at retired_at ready token_hash",  # the register of the places where runs happen: a Director's login, a machine's name and uuid, no board nor agent (ADR 0106)
    "orders": "runner kind body ref at taken_at secret_hash cancelled_at ended_at report",  # what a runner is told to do: a runner's uuid and opaque words, no board nor agent (ADR 0106, card 300)
    "run_models": "model",
    "run_servers": "server status",  # an MCP server's key and what `init` said of it: no id
    "run_tools": "server tool",  # an MCP server's key and the name of one of its tools: no id
    "run_skills": "skills",  # skill names and their calls: no id
    "runs": "status started_at ended_at stop_reason by_kind rate_limits rate_limits_at expects missing debussy servers instructions token_hash",  # token_hash: the SHA-256 of the run's token, which cites nothing; expects, missing: tool names; debussy: version@commit; servers: the MCP servers a Kit gave, names
    "session_ceilings": "runner budget_period recomputed_at set_by set_at",
    "session_model_base": "model",
    "sessions": "started_at owner_kind requester_kind status model effort thread ended_at archived_at context_model harness native hold_code hold_why hold_at runner",  # hold_*: the gate that holds it, its words and its stamp: no id; runner: the uuid a runner is given (ADR 0106)
    "plan_intakes": "source board grp type title brief triage reason horizon created_at created_by addressee",  # born after the rekey: its board is an id already emitted, never an old one (ADR 0110); addressee: a Director's login, no id (card 424)
    "plan_features": "title destination horizon",  # born after the rekey: a feature cites no board and no agent (ADR 0110)
    "plan_releases": "name date horizon delivered_at delivered_by",  # born after the rekey: a release cites no board and no agent (ADR 0110)
    "plan_definition": "text read_at problem",  # the horizons' file as it was read, and when
    "id_rekey": "kind old new",  # the correspondence itself, kept for the files' step
}


def test_the_rekey_names_every_column_that_cites_a_board_or_an_agent():
    led = open_ledger(":memory:")
    db = led.db
    declared = {(t, c) for d in (TRANSLATED, HISTORY, WITHOUT_ID) for t, cols in d.items() for c in cols.split()}
    found = set()
    for (table,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall():
        for col in db.execute(f"PRAGMA table_info({table})"):
            if col["type"] == "TEXT":
                found.add((table, col["name"]))
    assert not found - declared, f"a TEXT column the rekey does not name: {sorted(found - declared)}"
    assert not declared - found, f"a column named that is not in the schema: {sorted(declared - found)}"


def test_no_translated_column_cites_an_old_id_after_the_rekey(tmp_path):
    led = open_ledger(old_ledger(tmp_path / "l.sqlite"), migrate=True)
    olds = {r[0] for r in led.db.execute("SELECT old FROM id_rekey")}
    for table, cols in TRANSLATED.items():
        for col in cols.split():
            if (table, col) == ("assignments", "thread"):
                continue
            kinds = {"owner_ref": "owner_kind IN ('board', 'agent')"}.get(col)
            for (value,) in led.db.execute(f"SELECT {col} FROM {table}" + (f" WHERE {kinds}" if kinds else "")):
                assert value not in olds, (table, col, value)


def test_a_job_s_owner_where_is_born_after_the_rekey_so_the_rekey_has_nothing_to_rewrite_in_it(tmp_path):
    assert MIGRATIONS.index(REKEYED) < min(i for i, m in enumerate(MIGRATIONS) if "owner_where" in m)
    led = open_ledger(old_ledger(tmp_path / "l.sqlite"), migrate=True)
    assert [r[0] for r in led.db.execute("SELECT owner_where FROM jobs")] == ["[]", "[]"]
