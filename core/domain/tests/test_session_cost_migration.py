"""`session.SCHEMA_V11` rewrites what a ledger kept as each run's cost, the cumulative Claude Code reported, as what each run cost: a
ledger migrated from the version before it, filled the way a real instance's was (26 runs whose cost rises from 0.23 to 4.19)."""

import pytest

from debussy import session
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import FakeAgent, Sessions, SetCeilings

BEFORE = MIGRATIONS[: MIGRATIONS.index(session.SCHEMA_V11)]


def old_ledger(tmp_path):
    return Ledger(tmp_path / "old.sqlite", BEFORE, migrate=True)


def add_session(db, id):
    db.execute(
        "INSERT INTO sessions (id, name, started_at, cost_usd, owner_kind, requester_kind, status) VALUES (?, ?, '2026-11-01T00:00:00Z', 999, 'director', 'director', 'done')",
        (id, id),
    )


def add_run(db, session_id, n, cost, *, status="done", models=()):
    run = f"{session_id}-{n}"
    db.execute(
        "INSERT INTO runs (id, session_id, n, status, started_at, cost_usd, by_kind) VALUES (?, ?, ?, ?, '2026-11-01T00:00:00Z', ?, 'director')",
        (run, session_id, n, status, cost),
    )
    for model, usd, i, o in models:
        db.execute("INSERT INTO run_models VALUES (?, ?, ?, ?, ?)", (run, model, usd, i, o))


def migrated(tmp_path, old):
    old.db.close()
    return open_ledger(tmp_path / "old.sqlite", migrate=True)


def costs(ledger, id):
    return [r[0] for r in ledger.db.execute("SELECT cost_usd FROM runs WHERE session_id=? ORDER BY n", (id,))]


def test_a_session_of_cumulative_runs_is_rewritten_as_what_each_cost(tmp_path):
    old = old_ledger(tmp_path)
    add_session(old.db, "long")
    cumulative = [0.23 + i * (4.19 - 0.23) / 25 for i in range(26)]  # 26 runs, 0.23 to 4.19, the sum they showed being 45.67-ish
    for n, c in enumerate(cumulative, 1):
        add_run(old.db, "long", n, c, models=[("claude-sonnet-5-5", c * 0.9, n * 10, n * 100), ("claude-haiku-5-5", c * 0.1, n, n)])
    assert sum(cumulative) > 45  # what the ledger said it cost
    ledger = migrated(tmp_path, old)
    assert ledger.version == len(MIGRATIONS)
    assert sum(costs(ledger, "long")) == pytest.approx(4.19)
    s = ledger.db.execute("SELECT cost_usd, cost_base_usd FROM sessions WHERE id='long'").fetchone()
    assert (s[0], s[1]) == (pytest.approx(4.19), pytest.approx(4.19))
    by_model = {
        m: (c, i, o)
        for m, c, i, o in ledger.db.execute(
            "SELECT model, SUM(cost_usd), SUM(input_tokens), SUM(output_tokens) FROM run_models GROUP BY model"
        )
    }
    assert by_model["claude-sonnet-5-5"] == (pytest.approx(4.19 * 0.9), 260, 2600)  # the last cumulative of each model, tokens too
    base = {m: (c, i, o) for m, c, i, o in ledger.db.execute("SELECT model, cost_usd, input_tokens, output_tokens FROM session_model_base")}
    assert base["claude-haiku-5-5"] == (pytest.approx(0.419), 26, 26)


def test_a_series_that_goes_down_is_read_as_a_new_cumulative(tmp_path):
    old = old_ledger(tmp_path)
    add_session(old.db, "s")
    for n, c in enumerate([0.5, 1.0, 0.2, 0.7], 1):  # the third run read another account's total
        add_run(old.db, "s", n, c)
    ledger = migrated(tmp_path, old)
    assert costs(ledger, "s") == pytest.approx([0.5, 0.5, 0.2, 0.5])
    assert ledger.db.execute("SELECT cost_base_usd FROM sessions WHERE id='s'").fetchone()[0] == pytest.approx(0.7)


def test_a_run_with_no_cost_stays_so_and_a_zero_is_skipped_by_the_series(tmp_path):
    old = old_ledger(tmp_path)
    add_session(old.db, "s")
    for n, c in enumerate([0.4, None, 0.0, 0.9], 1):
        add_run(old.db, "s", n, c)
    ledger = migrated(tmp_path, old)
    assert costs(ledger, "s") == [pytest.approx(0.4), None, 0.0, pytest.approx(0.5)]


def test_a_run_going_does_not_move_the_base(tmp_path):
    old = old_ledger(tmp_path)
    add_session(old.db, "s")
    add_run(old.db, "s", 1, 0.4)
    add_run(old.db, "s", 2, 0.6, status="running")  # read so far: its cost is the delta, the base waits for its end
    ledger = migrated(tmp_path, old)
    assert costs(ledger, "s") == pytest.approx([0.4, 0.2])
    assert ledger.db.execute("SELECT cost_base_usd FROM sessions WHERE id='s'").fetchone()[0] == pytest.approx(0.4)


def test_the_first_models_of_a_session_whose_earlier_runs_have_none_are_scaled_to_the_run(tmp_path):
    old = old_ledger(tmp_path)
    add_session(old.db, "s")
    add_run(old.db, "s", 1, 0.4)  # before the models were kept
    add_run(old.db, "s", 2, 0.6, models=[("claude-opus-5-5", 0.45, 9, 90), ("claude-haiku-5-5", 0.15, 3, 30)])
    ledger = migrated(tmp_path, old)
    rows = dict(ledger.db.execute("SELECT model, cost_usd FROM run_models"))
    assert rows == pytest.approx({"claude-opus-5-5": 0.15, "claude-haiku-5-5": 0.05})
    assert ledger.db.execute("SELECT cost_usd FROM session_model_base WHERE model='claude-opus-5-5'").fetchone()[0] == pytest.approx(0.45)


def test_a_ledger_with_costs_says_they_were_recomputed_and_a_new_one_does_not(tmp_path):
    old = old_ledger(tmp_path)
    add_session(old.db, "s")
    add_run(old.db, "s", 1, 0.4)
    ledger = migrated(tmp_path, old)
    assert ledger.db.execute("SELECT recomputed, recomputed_at FROM session_ceilings WHERE runner=''").fetchone()[:] == (1, None)
    fresh = open_ledger(tmp_path / "fresh.sqlite", migrate=True)
    assert fresh.db.execute("SELECT COUNT(*) FROM session_ceilings").fetchone()[0] == 0  # nothing to recompute: nothing to say


def test_the_cap_a_ledger_had_stays_when_the_costs_are_recomputed(tmp_path):
    old = old_ledger(tmp_path)
    old.db.execute("INSERT INTO session_ceilings (id, cap) VALUES (1, 3)")
    add_session(old.db, "s")
    add_run(old.db, "s", 1, 0.4)
    ledger = migrated(tmp_path, old)
    assert Sessions(ledger, FakeAgent(), media=tmp_path).ceilings().cap == 3


def test_the_marker_is_stamped_by_the_first_read(tmp_path):
    old = old_ledger(tmp_path)
    add_session(old.db, "s")
    add_run(old.db, "s", 1, 0.4)
    ledger = migrated(tmp_path, old)
    s = Sessions(ledger, FakeAgent(), media=tmp_path, clock=lambda: "2026-11-10T09:00:00Z")
    s.set_ceilings(SetCeilings(budget_usd=5.0), DIRECTOR)
    assert s.capacity().budget_recomputed is True
    row = ledger.db.execute("SELECT recomputed_at FROM session_ceilings WHERE runner=''").fetchone()
    assert row[0] == "2026-11-10T09:00:00Z"
    later = Sessions(ledger, FakeAgent(), media=tmp_path, clock=lambda: "2026-11-11T09:01:00Z")  # a day and a minute after: a day's budget
    assert later.capacity().budget_recomputed is False
