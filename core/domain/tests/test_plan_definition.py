"""The plan's horizons: read from `plans/plan.toml` by `sync`, the three defaults without it, the last valid definition kept when the
file is wrong, and an horizon the file no longer declares leaving its intakes in the column of what has none."""

from debussy.kernel.caller import DIRECTOR
from debussy.plan import Cut, NewIdea, PlanChange, wire
from debussy.schema import open_ledger

CUT = Cut(columns="horizon", rows="none", scope="all")


def plan_on(tmp_path, text=None):
    file = tmp_path / "plans" / "plan.toml"
    if text is not None:
        file.parent.mkdir()
        file.write_text(text)
    return wire(open_ledger(":memory:"), file=file), file


def keys(plan):
    return [c.key for c in plan.read(CUT).columns if not c.live]


def test_without_a_file_the_horizons_are_the_three_defaults(tmp_path):
    plan, _ = plan_on(tmp_path)
    plan.sync()
    assert keys(plan) == ["now", "next", "later", ""]
    assert plan.read(CUT).problem == ""


def test_the_file_declares_the_horizons_in_order(tmp_path):
    plan, _ = plan_on(tmp_path, 'horizons = ["q1", "q2"]\n')
    plan.sync()
    assert keys(plan) == ["q1", "q2", ""]


def test_a_file_that_is_wrong_leaves_the_last_valid_definition_and_says_why(tmp_path):
    plan, file = plan_on(tmp_path, 'horizons = ["q1", "q2"]\n')
    plan.sync()
    for bad in ('horizons = ["q1", "q1"]', "horizons = [", "horizons = []", "horizons = [1]"):
        file.write_text(bad)
        plan.sync()
        assert keys(plan) == ["q1", "q2", ""]
        assert plan.read(CUT).problem != "", bad
    file.write_text('horizons = ["q3"]')
    plan.sync()
    assert (keys(plan), plan.read(CUT).problem) == (["q3", ""], "")


def test_an_horizon_the_file_no_longer_declares_drops_its_intakes_in_none_without_rewriting_them(tmp_path):
    plan, file = plan_on(tmp_path, 'horizons = ["q1", "q2"]\n')
    plan.sync()
    a = plan.create(NewIdea(title="A"), DIRECTOR).key
    plan.set(a, PlanChange.placed("q2"), DIRECTOR)
    file.write_text('horizons = ["q1"]')
    plan.sync()
    cols = {c.key: [t.intake.key for t in c.tiles] for c in plan.read(CUT).columns if not c.live}
    assert cols == {"q1": [], "": [a]}
    assert plan.read(CUT).triage[0].horizon == "q2"
    file.write_text('horizons = ["q1", "q2"]')
    plan.sync()
    assert {c.key: len(c.tiles) for c in plan.read(CUT).columns if not c.live} == {"q1": 0, "q2": 1, "": 0}


def test_a_sync_that_finds_nothing_new_writes_nothing(tmp_path):
    ledger = open_ledger(":memory:")
    file = tmp_path / "plan.toml"
    file.write_text('horizons = ["q1"]\n')
    plan = wire(ledger, file=file)
    plan.sync()
    written = ledger.db.total_changes
    plan.sync()
    assert ledger.db.total_changes == written
    file.write_text("horizons = [")
    plan.sync()
    assert ledger.db.total_changes > written  # the problem is kept beside the definition
    written = ledger.db.total_changes
    plan.sync()
    assert ledger.db.total_changes == written


def test_live_is_not_an_horizon_the_file_may_declare(tmp_path):
    plan, _ = plan_on(tmp_path, 'horizons = ["q1", "live"]\n')
    plan.sync()
    assert keys(plan) == ["now", "next", "later", ""] and "live" in plan.read(CUT).problem


def teams(plan):
    return [r.agent for r in plan.recruits()]


def test_346_c1_the_file_declares_the_team_in_order_and_without_the_key_the_team_is_empty(tmp_path):
    plan, file = plan_on(tmp_path, 'horizons = ["q1"]\nrecruits = ["satie", "ravel"]\n')
    plan.sync()
    assert teams(plan) == ["satie", "ravel"]
    file.write_text('horizons = ["q1"]\n')
    plan.sync()
    assert teams(plan) == []
    file.write_text("recruits = []\n")
    plan.sync()
    assert teams(plan) == []


def test_346_c1_a_team_that_is_wrong_leaves_the_last_valid_definition_and_says_why(tmp_path):
    plan, file = plan_on(tmp_path, 'recruits = ["satie"]\n')
    plan.sync()
    for bad in ('recruits = "satie"', 'recruits = ["satie", "satie"]', "recruits = [1]", 'recruits = [""]'):
        file.write_text(bad)
        plan.sync()
        assert teams(plan) == ["satie"], bad
        assert plan.read(CUT).problem != "", bad
    file.write_text('recruits = ["ravel"]')
    plan.sync()
    assert (teams(plan), plan.read(CUT).problem) == (["ravel"], "")
