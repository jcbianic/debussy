"""`debussy test` through typer: the steps of the caller's board (`[[test]]`, ADR 0052), else Debussy's own, run in the repository's tree; a
light step where `debussy test` runs, a heavy one as a job of the queue (a fake executor here), the first failure stopping the rest."""

import subprocess

import pytest

from debussy.session import Start, Tell
from debussy_cli import checkout, stack, wiring

BOARD = """
[board]
name = "Livraison"

[[states]]
id = "todo"

[[test]]
id = "lint"
run = "uv run ruff check"
cwd = "core"

[[test]]
id = "pytest"
run = "uv run pytest --cov"
cwd = "core"
heavy = true

[[test]]
id = "e2e"
run = "pnpm e2e"
heavy = true
"""


class Terminal:
    """The stack's `run` for light steps: what ran, in order, with its folder; `fail` names the step that exits 1."""

    def __init__(self, fail=""):
        self.ran, self.fail = [], fail

    def run(self, steps, logged=True):
        for st in steps:
            self.ran.append((st.name, st.argv, st.cwd))
            if st.name == self.fail:
                raise stack.StartError(f"{st.name} failed (exit 1)")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A git repository in `tmp_path/repo`, the process in its `sub/` folder."""
    root = tmp_path / "repo"
    (root / "sub").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    monkeypatch.chdir(root / "sub")
    return root.resolve()


@pytest.fixture
def terminal(world, repo, monkeypatch, tmp_path):
    """The stack where light steps run, recording them, and settings with no checkout: `debussy test` runs in `repo`, whatever Debussy is."""
    from debussy.kernel.settings import Settings

    fake = Terminal()
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path / "runtime")}))
    monkeypatch.setattr(wiring, "stack", lambda s: fake)
    monkeypatch.setattr(stack, "running", lambda s: None)
    return fake


@pytest.fixture
def alpha(world):
    """A board `alpha` that declares its steps, and its master's session, which a `debussy test` of the board's cards comes from."""
    world.define("alpha", BOARD)
    return world.sessions.tell(Tell(name="master", text="x", start=Start(owner="board:alpha", cwd="/w"))).session


def debussy_checkout(root):
    (root / "core" / "cli" / "debussy_cli").mkdir(parents=True)
    return root


# --- which steps: the board's, else Debussy's, else none


def test_the_steps_of_the_board_come_before_debussys_own_which_come_before_none(tmp_path):
    declared = [type("S", (), {"id": "a", "argv": ["make"], "cwd": "core", "heavy": True})()]
    root = debussy_checkout(tmp_path)
    steps = checkout.steps_for(declared, root)
    assert steps == [checkout.Step("a", ("make",), root / "core", True)]
    assert [s.id for s in checkout.steps_for([], root) or []][:2] == ["install", "ruff"]  # Debussy's own, in a checkout of Debussy
    assert checkout.steps_for([], tmp_path / "elsewhere") is None


def test_debussys_own_steps_are_the_checks_with_the_heavy_ones_marked(tmp_path):
    root = debussy_checkout(tmp_path)
    (root / "core" / "console" / "node_modules").mkdir(parents=True)  # installed: no install step
    steps = checkout.default_steps(root)
    assert [s.id for s in steps] == ["ruff", "format", "imports", "mypy", "pytest", "lint", "test", "typecheck", "e2e"]
    assert {s.id for s in steps if s.heavy} == {"mypy", "pytest", "typecheck", "e2e"}
    assert steps[0].cwd == root / "core" and steps[-1].cwd == root / "core" / "console"


# --- running


def test_a_session_of_a_board_runs_its_boards_steps_the_light_in_line_and_the_heavy_through_the_queue(world, cli, terminal, alpha, repo):
    world.executor.answers["uv run pytest --cov"] = ("3 passed\n", 0)
    r = cli("test", env={"DEBUSSY_SESSION_ID": alpha})
    assert r.exit_code == 0 and "all 3 steps passed" in r.output and "3 passed" in r.output
    assert terminal.ran == [("lint", ("uv", "run", "ruff", "check"), repo / "core")]  # the light step ran where `debussy test` runs
    jobs = world.queue.list()
    assert [(j.command, j.owner, j.cwd) for j in jobs] == [
        ("uv run pytest --cov", alpha, str(repo / "core")),  # one job per heavy step, owned by the session, in the tree of the repository
        ("pnpm e2e", alpha, str(repo)),
    ]
    assert "pytest… (queue)" in r.output


def test_the_first_failure_stops_the_rest_with_exit_1_and_names_the_step(world, cli, terminal, alpha):
    world.executor.answers["uv run pytest --cov"] = ("boom\n", 1)
    r = cli("test", env={"DEBUSSY_SESSION_ID": alpha})
    assert r.exit_code == 1 and "pytest failed (exit 1)" in r.output and "all" not in r.output
    assert [j.command for j in world.queue.list()] == ["uv run pytest --cov"]  # e2e was never asked


def test_a_light_failure_stops_before_the_heavy_steps_are_asked(world, cli, terminal, alpha):
    terminal.fail = "lint"
    r = cli("test", env={"DEBUSSY_SESSION_ID": alpha})
    assert r.exit_code == 1 and "lint failed (exit 1)" in r.output and world.queue.list() == []


def test_a_heavy_step_that_is_cancelled_is_a_failure_that_says_so(world, cli, terminal, alpha):
    world.executor.stay = True
    world.queue._sleep = lambda s: world.queue.cancel(1)  # while the step waits, someone cancels it
    r = cli("test", env={"DEBUSSY_SESSION_ID": alpha})
    assert r.exit_code == 1 and "cancelled" in r.output and "pytest failed (exit 130)" in r.output


def test_under_a_job_every_step_runs_in_line_and_none_is_queued(world, cli, terminal, alpha):
    r = cli("test", env={"DEBUSSY_SESSION_ID": alpha, "DEBUSSY_JOB_ID": "9"})
    assert r.exit_code == 0 and [n for n, *_ in terminal.ran] == ["lint", "pytest", "e2e"] and world.queue.list() == []


def test_the_director_names_the_board_and_a_directors_test_goes_through_the_queue_too(world, cli, terminal, alpha):
    r = cli("test", "--board", "alpha")
    assert r.exit_code == 0 and [j.owner for j in world.queue.list()] == ["director", "director"]


def test_a_board_that_declares_nothing_or_does_not_exist_is_not_found_and_says_what_to_write(world, cli, terminal):
    world.add_board("plain", "todo", "shipped")
    r = cli("test", "--board", "plain")
    assert r.exit_code == 1 and "[[test]]" in r.output and terminal.ran == []
    assert cli("test", "--board", "nope").exit_code == 1


def test_without_a_board_a_checkout_of_debussy_runs_its_own_steps(world, cli, terminal, repo):
    debussy_checkout(repo)
    (repo / "core" / "console" / "node_modules").mkdir(parents=True)
    r = cli("test", "--list")
    assert r.exit_code == 0 and r.output.splitlines()[0].split()[:2] == ["ruff", "light"]
    assert "pytest" in r.output and "heavy" in r.output


def test_without_a_board_and_outside_debussys_checkout_there_is_nothing_to_run(world, cli, terminal):
    r = cli("test")
    assert r.exit_code == 1 and "--board" in r.output and terminal.ran == []


def test_the_tree_tested_is_the_repositorys_root_whatever_folder_the_command_is_run_from(world, cli, terminal, alpha, repo):
    r = cli(
        "test", "--list", env={"DEBUSSY_SESSION_ID": alpha}
    )  # run from repo/sub: a card's worktree has its own root, not Debussy's clone
    assert r.exit_code == 0 and str(repo / "core") in r.output and "sub" not in r.output.replace(str(repo), "")


def test_list_says_what_would_run_light_or_heavy_and_runs_nothing(world, cli, terminal, alpha):
    r = cli("test", "--list", env={"DEBUSSY_SESSION_ID": alpha})
    lines = [x.split() for x in r.output.splitlines()]
    assert r.exit_code == 0 and [(x[0], x[1]) for x in lines] == [("lint", "light"), ("pytest", "heavy"), ("e2e", "heavy")]
    assert terminal.ran == [] and world.queue.list() == []


def test_detach_queues_one_job_for_the_whole_suite_and_prints_its_id(world, cli, terminal, alpha):
    world.executor.stay = True
    r = cli("test", "--board", "alpha", "--detach", "--timeout", "3600", env={"DEBUSSY_SESSION_ID": alpha})
    assert (r.exit_code, r.output.strip()) == (0, "1")
    (job,) = world.queue.list()
    assert (job.command, job.owner, job.timeout_s) == ("debussy test --board alpha", alpha, 3600)
    assert (
        world.ledger.db.execute("SELECT detached FROM jobs WHERE id = ?", (job.id,)).fetchone()[0] == 1
    )  # its end wakes the session that asked
    assert terminal.ran == []


def test_under_a_job_there_is_nothing_to_detach(world, cli, terminal, alpha):
    r = cli("test", "--detach", env={"DEBUSSY_SESSION_ID": alpha, "DEBUSSY_JOB_ID": "9"})
    assert r.exit_code == 2 and world.queue.list() == []


def test_an_installed_debussy_with_no_repository_has_nothing_to_test(world, cli, terminal, monkeypatch, tmp_path):
    from debussy.kernel import settings as kernel_settings
    from debussy.kernel.settings import Settings

    monkeypatch.setattr(kernel_settings, "checkout", lambda start=None: None)  # installed: no checkout of Debussy to fall back on
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path / "state")}))
    monkeypatch.chdir(tmp_path)  # not a repository
    assert cli("test").exit_code == 1 and terminal.ran == []


def test_the_help_of_test_says_what_it_runs_and_how_to_follow_a_long_suite(world, cli):
    out = " ".join(cli("test", "--help").output.split())
    assert "board's" in out and "heavy" in out and "--list" in out and "--detach" in out and "debussy run wait --id N" in out
    assert "debussy run -- <command>" in out  # what is heavy and no step of the board goes through the line as well
