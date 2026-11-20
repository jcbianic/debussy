"""How many runs it takes an agent to solve a task, through `Assignments.costs`: the runs of a whole assignment, from its first message
to its end, over the assignments that ended; the work under way is counted, never measured."""

from debussy.agent import AgentCosts, Assignments, AssignmentTell, Birth, OwnerWork, PostWork
from debussy.agent import model as d
from debussy.kernel.caller import DIRECTOR


def test_assignments_of_1_1_2_and_5_runs_have_a_mean_of_2_25_a_median_of_1_5_and_a_bar_per_number_of_runs():
    x = d.runs_to_solve([("success", 1), ("success", 1), ("success", 2), ("success", 5)])
    assert (x.resolved, x.mean, x.median) == (4, 2.25, 1.5)
    assert [(b.runs, b.count) for b in x.histogram] == [(1, 2), (2, 1), (3, 0), (4, 0), (5, 1)]


def test_the_unresolved_and_the_work_under_way_are_counted_apart_and_never_averaged():
    x = d.runs_to_solve([("success", 2), ("failure", 9), ("", 7)])
    assert (x.resolved, x.unresolved, x.under_way, x.mean, x.median) == (1, 1, 1, 2.0, 2.0)
    none = d.runs_to_solve([])
    assert (none.resolved, none.mean, none.median, none.histogram) == (0, 0.0, 0.0, ())


def work(world, outcomes):
    """The agent's assignments `lead-<n>`, owned by `ticket:<n>`, as a brick above would say they ended."""
    owners = [OwnerWork(owner=f"ticket:{n}", outcome=o) for n, o in outcomes.items()]
    post = PostWork(scope="desk:1", scope_name="Le guichet", post="Chef", function="chief", owners=owners)
    world.assignments = Assignments(
        world.ledger, world.sessions, ids=world.registry, agents=world.folder.parent / "agents", works=lambda _: [post], clock=world.clock
    )


def tried(world, n, day, runs, role="lead"):
    """An assignment `lead-n` born on `day` that took `runs` runs: each message after the first wakes it again."""
    world.at = f"{day}T10:00:00Z"
    told = world.assignments.tell(AssignmentTell(name=f"lead-{n}", text="x", birth=Birth(role=role, owner=f"ticket:{n}")), DIRECTOR)
    for _ in range(runs - 1):
        world.agent.finish(told.run)
        world.sessions.sweep()
        told = world.assignments.tell(AssignmentTell(name=f"lead-{n}", text="again"), DIRECTOR)
    world.agent.finish(told.run)
    world.sessions.sweep()


def read(world, **window: str | int) -> AgentCosts:
    world.at = "2026-11-12T10:00:00Z"
    got: AgentCosts = world.assignments.costs("lead", **window)
    return got


def test_the_runs_of_each_whole_assignment_are_read_over_those_that_ended(world):
    for n, runs in enumerate([1, 1, 2, 5, 3, 8], 1):
        tried(world, n, "2026-11-10", runs)
    outcomes = {1: "success", 2: "success", 3: "success", 4: "success", 5: "failure"}  # the sixth is under way
    work(world, outcomes)
    x = read(world).runs
    assert (x.resolved, x.mean, x.median, x.unresolved, x.under_way) == (4, 2.25, 1.5, 1, 1)
    assert sum(b.count for b in x.histogram) == 4


def test_an_assignment_the_brick_above_does_not_tell_is_under_way(world):
    tried(world, 1, "2026-11-10", 2)
    work(world, {})
    x = read(world).runs
    assert (x.resolved, x.under_way, x.histogram) == (0, 1, [])


def test_the_window_and_the_version_narrow_the_runs_as_they_narrow_the_rest(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "lead.toml").write_text('skills = ["tdd"]\n')
    tried(world, 1, "2026-09-01", 4)
    tried(world, 2, "2026-11-09", 2)
    (folder / "lead.toml").write_text('skills = ["tdd", "pr"]\n')
    tried(world, 3, "2026-11-10", 1)
    work(world, {1: "success", 2: "success", 3: "success"})
    assert read(world).runs.resolved == 2
    assert (read(world, since="").runs.resolved, read(world, since="").runs.mean) == (3, round(7 / 3, 4))
    assert (read(world, since="", version=1).runs.resolved, read(world, since="", version=1).runs.mean) == (2, 3.0)
    assert read(world, version=1).runs.mean == 2.0


def test_the_runs_of_what_an_assignment_delegated_are_not_its_own(world):
    tried(world, 1, "2026-11-10", 2)
    world.at = "2026-11-10T11:00:00Z"
    told = world.assignments.tell(AssignmentTell(name="rev", text="x", birth=Birth(role="reviewer", owner="assignment:1")), DIRECTOR)
    world.agent.finish(told.run)
    world.sessions.sweep()
    work(world, {1: "success"})
    assert read(world).runs.mean == 2.0
