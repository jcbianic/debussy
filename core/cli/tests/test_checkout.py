"""`debussy test` through typer: the steps of the caller's board (`[[test]]`, ADR 0052), else Debussy's own, run in the repository's tree; a
light step where `debussy test` runs, a heavy one as a job of the queue (a fake executor here), the first failure stopping the rest. Run from a checkout, it runs Debussy's own steps on a runtime of its own (card 72)."""

import os
import subprocess
import tempfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

from debussy import git as debussy_git
from debussy.card import Change, NewCard
from debussy.card import journal as j
from debussy.journal import Journal
from debussy.kernel.work import CONTEXT, Work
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
        self.ran, self.envs, self.fail = [], [], fail

    def run(self, steps, logged=True):
        for st in steps:
            self.ran.append((st.name, st.argv, st.cwd))
            self.envs.append(None if st.inherit else st.env)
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
    from debussy.kernel import settings as kernel_settings
    from debussy.kernel.settings import Settings

    fake = Terminal()
    monkeypatch.setattr(
        kernel_settings, "checkout", lambda start=None: None
    )  # installed: run from a checkout, `debussy test` isolates itself
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path / "runtime")}))
    monkeypatch.setattr(wiring, "stack", lambda s: fake)
    monkeypatch.setattr(stack, "running", lambda s: None)
    return fake


@pytest.fixture
def alpha(world):
    """A board `alpha` that declares its steps, and its steward's session, which a `debussy test` of the board's cards comes from."""
    world.define("alpha", BOARD)
    return world.sessions.tell(Tell(name="steward", text="x", start=Start(owner="board:alpha", cwd="/w"))).session


def debussy_checkout(root):
    (root / "core" / "cli" / "debussy_cli").mkdir(parents=True)
    return root


# --- which steps: the board's, else Debussy's, else none


def test_the_steps_of_the_board_come_before_debussys_own_which_come_before_none(tmp_path):
    declared = [
        type("S", (), {"id": "a", "argv": ["make"], "cwd": "core", "heavy": True, "report": ""})(),
        type("S", (), {"id": "report", "argv": ["make", "report"], "cwd": "core", "heavy": False, "report": "out/report.json"})(),
    ]
    root = debussy_checkout(tmp_path)
    steps = checkout.steps_for(declared, root)
    assert steps == [  # a step's report is a file of its folder: what the measure reads once the step passed
        checkout.Step("a", ("make",), root / "core", True),
        checkout.Step("report", ("make", "report"), root / "core", False, root / "core" / "out" / "report.json"),
    ]
    assert [s.id for s in checkout.steps_for([], root) or []][:2] == ["install", "ruff"]  # Debussy's own, in a checkout of Debussy
    assert checkout.steps_for([], tmp_path / "elsewhere") is None


def test_debussys_own_steps_are_the_checks_with_the_heavy_ones_marked(tmp_path):
    root = debussy_checkout(tmp_path)
    (root / "core" / "console" / "node_modules").mkdir(parents=True)  # installed: no install step
    steps = checkout.default_steps(root)
    assert [s.id for s in steps] == ["ruff", "format", "imports", "mypy", "pytest", "types", "lint", "typecheck", "test", "e2e", "report"]
    assert {s.id for s in steps if s.heavy} == {"mypy", "pytest", "typecheck", "e2e", "report"}
    assert [(s.id, s.report) for s in steps if s.report] == [("report", root / "core" / ".venv" / "debussy-report.json")]  # the last step
    assert steps[0].cwd == root / "core" and steps[-2].cwd == root / "core" / "console"
    pytest_step = next(s for s in steps if s.id == "pytest")
    assert pytest_step.argv == ("uv", "run", "pytest", "-n", "auto", "--cov", "--junitxml=.venv/junit-pytest.xml")  # every test, every core


def test_debussys_fast_track_is_the_checks_then_a_light_report_with_pytest_spared_its_slow_tests_and_its_floor(tmp_path):
    root = debussy_checkout(tmp_path)
    (root / "core" / "console" / "node_modules").mkdir(parents=True)
    steps = checkout.default_steps(root, fast=True)
    assert [s.id for s in steps] == ["ruff", "format", "imports", "mypy", "pytest", "types", "lint", "typecheck", "test", "report"]
    pytest_step = next(s for s in steps if s.id == "pytest")
    assert pytest_step.argv == ("uv", "run", "pytest", "-n", "auto", "-m", "not slow", "--junitxml=.venv/junit-pytest.xml")  # no --cov
    last = steps[-1]
    assert not last.heavy and last.cwd == root / "core"  # light: it goes through no queue
    assert last.argv == ("uv", "run", "python", "tools/report.py", "--fast", ".venv/debussy-report.json")
    assert last.report == root / "core" / ".venv" / "debussy-report.json"
    assert checkout.default_steps(root)[:4] == steps[:4] and checkout.steps_for([], root, fast=True) == steps


@pytest.mark.proves("468:C6")
def test_the_fast_track_is_its_two_lanes_then_the_report(tmp_path):
    for fast in (False, True):
        root = debussy_checkout(tmp_path / str(fast))
        (root / "core" / "console" / "node_modules").mkdir(parents=True)
        whole = checkout.default_steps(root, fast)
        python, console = (checkout.default_steps(root, fast, lane=x) for x in checkout.LANES)
        assert checkout.LANES == ("python", "console")
        assert [s.id for s in python] == ["ruff", "format", "imports", "mypy", "pytest"]
        assert [s.id for s in console] == ["types", "lint", "typecheck", "test", *([] if fast else ["e2e"])]
        assert whole == [*python, *console, whole[-1]] and whole[-1].id == "report"  # the same steps, the same argv: the counts cannot move


def test_default_steps_refuses_a_lane_it_does_not_know(tmp_path):
    with pytest.raises(ValueError, match="lane"):
        checkout.default_steps(debussy_checkout(tmp_path), True, "x")  # type: ignore[arg-type]


def test_install_opens_every_lane_and_the_whole_track_when_node_modules_is_missing(tmp_path):
    root = debussy_checkout(tmp_path)
    for lane in (None, *checkout.LANES):
        steps = checkout.default_steps(root, True, lane)
        assert steps[0].id == "install" and [s.id for s in steps].count("install") == 1


def test_a_lane_lists_its_steps_alone(world, cli, terminal, repo):
    debussy_checkout(repo)
    (repo / "core" / "console" / "node_modules").mkdir(parents=True)
    r = cli("test", "--fast", "--lane", "console", "--list")
    assert r.exit_code == 0 and [x.split()[0] for x in r.output.splitlines()] == ["types", "lint", "typecheck", "test"]


def test_a_lane_runs_its_steps_and_measures_nothing_saying_so(world, cli, terminal, repo, monkeypatch):
    world.define("bare", WORK.split("[[test]]")[0])
    world.cards.create(NewCard(title="Deux", board="bare"))
    env = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    (repo / "core" / "cli" / "debussy_cli").mkdir(parents=True)
    (repo / "core" / "console" / "node_modules").mkdir(parents=True)
    committed(repo)
    r = cli("test", "--fast", "--lane", "python", env=env)
    assert r.exit_code == 0 and "all 5 steps passed" in r.output and "lane" in r.stderr and "nothing is measured" in r.stderr
    assert measures(world) == []


@pytest.mark.parametrize("args", [("--lane", "x"), ("--lane", "python")])
def test_an_unknown_lane_or_a_lane_on_a_board_with_its_own_steps_is_refused_and_runs_nothing(world, cli, terminal, alpha, args):
    r = cli("test", *args, env={"DEBUSSY_SESSION_ID": alpha})
    assert r.exit_code == 2 and terminal.ran == [] and world.queue.list() == []


def test_detach_hands_the_lane_to_the_job(world, cli, terminal, repo, monkeypatch):
    world.define("bare", WORK.split("[[test]]")[0])
    world.cards.create(NewCard(title="Deux", board="bare"))
    (repo / "core" / "cli" / "debussy_cli").mkdir(parents=True)
    world.executor.stay = True
    env = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    assert cli("test", "--fast", "--lane", "console", "--detach", env=env).exit_code == 0
    assert [j.command for j in world.queue.list()] == ["debussy test --board bare --fast --lane console"]


@pytest.mark.proves("468:C4")
def test_the_ci_runs_every_lane_and_its_fast_check_is_green_only_when_every_lane_is():
    ci = (Path(__file__).parents[3] / ".github" / "workflows" / "ci.yml").read_text()
    lane, fast = ci.split("\n  lane:")[1].split("\n  fast:")[0], ci.split("\n  fast:")[1].split("\n  full:")[0]
    assert f"lane: [{', '.join(checkout.LANES)}]" in lane  # a third lane in default_steps breaks this
    assert "matrix.lane" in lane.split("concurrency:")[1].split("steps:")[0]  # or the two legs of a pull request cancel each other
    assert "uv run debussy test --fast --lane ${{ matrix.lane }}" in lane
    assert "needs: lane" in fast and "if: always()" in fast  # a skipped job counts as passed for a required check
    assert 'test "$LANES" = success' in fast and "needs.lane.result" in fast


def test_the_consoles_types_are_generated_before_its_tests_which_import_them(tmp_path):
    for fast in (False, True):
        ids = [s.id for s in checkout.default_steps(debussy_checkout(tmp_path / str(fast)), fast)]
        assert ids.index("types") < ids.index("lint") < ids.index("test")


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


def test_a_step_run_here_carries_no_context_of_the_instance_and_finds_its_launcher_first(world, cli, terminal, alpha):
    """ADR 0075: `debussy test` reached through the launcher has the instance's context; the steps it runs here do not."""
    r = cli("test", env={"DEBUSSY_SESSION_ID": alpha, "DEBUSSY_JOB_ID": "9", **dict.fromkeys(CONTEXT, "/the/instance")})
    assert r.exit_code == 0 and len(terminal.envs) == 3
    for env in terminal.envs:
        assert env is not None and not set(CONTEXT) & env.keys() and "DEBUSSY_SESSION_ID" not in env  # who asks is the gateway's to say
        assert env["DEBUSSY_JOB_ID"] == "9" and env["PATH"].split(os.pathsep)[0] == str(Work.of(world.debussy.settings).bin)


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


def test_detach_hands_the_fast_track_to_the_job(world, cli, terminal, alpha):
    world.executor.stay = True
    assert cli("test", "--board", "alpha", "--fast", "--detach", env={"DEBUSSY_SESSION_ID": alpha}).exit_code == 0
    assert [j.command for j in world.queue.list()] == ["debussy test --board alpha --fast"]


def test_fast_in_a_checkout_of_debussy_lists_its_fast_track(world, cli, terminal, repo):
    debussy_checkout(repo)
    (repo / "core" / "console" / "node_modules").mkdir(parents=True)
    r = cli("test", "--fast", "--list")
    assert r.exit_code == 0 and [x.split()[0] for x in r.output.splitlines()][-5:] == ["types", "lint", "typecheck", "test", "report"]
    assert "-m not slow" in r.output and "e2e" not in r.output and "--cov" not in r.output
    assert r.output.splitlines()[-1].startswith("report    light uv run python tools/report.py --fast ")


def test_a_board_that_declares_its_steps_has_no_fast_track_and_fast_runs_them_all_saying_so(world, cli, terminal, alpha):
    r = cli("test", "--fast", env={"DEBUSSY_SESSION_ID": alpha})
    assert r.exit_code == 0 and "all 3 steps passed" in r.output and "with no fast track: every one runs" in r.output
    assert [j.command for j in world.queue.list()] == ["uv run pytest --cov", "pnpm e2e"]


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


@pytest.fixture
def from_a_checkout(world, repo, terminal, monkeypatch, tmp_path):
    """Debussy run from a checkout (`repo`) over an instance's ledger one migration behind this code, with one light and one heavy step
    of its own: what the isolated run opens is real (a temporary runtime, its own ledger), the light step is played, the heavy one is `true`.
    Gives `invoke(*args, env=)`, the instance's ledger file and the temporary runtimes made (`cli` would hand the world's bricks over)."""
    from debussy.build import build
    from debussy.kernel import settings as kernel_settings
    from debussy.kernel.settings import Settings
    from debussy.kernel.sqlite import Ledger
    from debussy.schema import MIGRATIONS
    from debussy_cli import app as debussy

    runtime = tmp_path / "instance-runtime"
    runtime.mkdir()
    Ledger(runtime / "debussy.sqlite", MIGRATIONS[:-1], migrate=True).db.close()
    monkeypatch.setattr(kernel_settings, "checkout", lambda start=None: repo)
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"DEBUSSY_RUNTIME": str(runtime)}))
    monkeypatch.setattr(wiring, "debussy", lambda s=None: build(s or wiring.settings()))
    monkeypatch.setattr(wiring, "interactive", lambda: False)
    monkeypatch.delenv("DEBUSSY_SESSION_ID", raising=False)
    monkeypatch.delenv("DEBUSSY_JOB_ID", raising=False)
    made = []
    real = tempfile.mkdtemp

    def mkdtemp(*a, **k):
        made.append(real(*a, **k))
        return made[-1]

    monkeypatch.setattr(tempfile, "mkdtemp", mkdtemp)
    steps = [
        checkout.Step("lint", ("uv", "run", "ruff", "check"), repo),
        checkout.Step("pytest", ("true",), repo, heavy=True),
    ]
    monkeypatch.setattr(checkout, "default_steps", lambda root, fast=False, lane=None: steps)
    (repo / "core" / "cli" / "debussy_cli").mkdir(parents=True)

    def invoke(*args, env=None):
        for k, v in (env or {}).items():
            monkeypatch.setenv(k, v)
        return CliRunner().invoke(debussy.app, list(args))

    return invoke, runtime / "debussy.sqlite", made


def _jobs_and_version(ledger_file):
    import sqlite3

    db = sqlite3.connect(ledger_file)
    try:
        return db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0], db.execute("PRAGMA user_version").fetchone()[0]
    finally:
        db.close()


def test_from_a_checkout_the_suite_runs_on_a_runtime_of_its_own_and_the_instance_s_ledger_keeps_its_version(from_a_checkout, terminal):
    cli, ledger_file, made = from_a_checkout
    before = _jobs_and_version(ledger_file)
    r = cli("test")
    assert r.exit_code == 0, r.output
    assert [n for n, *_ in terminal.ran] == ["lint"] and "all 2 steps passed" in r.output
    assert _jobs_and_version(ledger_file) == before and before[0] == 0  # no job written in the instance's ledger, its version unchanged
    assert len(made) == 1 and made[0] != str(ledger_file.parent) and not os.path.exists(made[0])  # a runtime of its own, removed


@pytest.mark.parametrize("fast", [False, True])
def test_from_a_checkout_nothing_is_measured_and_it_says_so(from_a_checkout, fast):
    cli, _, _ = from_a_checkout
    r = cli("test", *(["--fast"] * fast), env={"DEBUSSY_SESSION_ID": "unknown"})
    assert r.exit_code == 0, r.output
    assert "nothing is measured" in r.output and "measured card" not in r.output and "was not measured" not in r.output


def test_from_a_checkout_the_suite_does_not_detach(from_a_checkout, terminal):
    cli, ledger_file, made = from_a_checkout
    r = cli("test", "--detach")
    assert r.exit_code == 2 and "--detach" in r.output and terminal.ran == [] and made == []
    assert _jobs_and_version(ledger_file)[0] == 0


def test_the_checkout_an_instance_runs_takes_its_board_s_steps_as_an_installed_debussy_does(
    world, cli, terminal, alpha, repo, monkeypatch, tmp_path
):
    from debussy.kernel import settings as kernel_settings
    from debussy.kernel.settings import Settings

    folder = tmp_path / "dev-instance"  # `debussy instance init --dev`: the instance's Debussy is a checkout, pinned by its path
    folder.mkdir()
    (folder / "debussy.toml").write_text('[instance]\nid = "dev"\nname = "Dev"\nversion = "0.1.0"\n')
    env = {"DEBUSSY_RUNTIME": str(tmp_path / "runtime"), "DEBUSSY_INSTANCE": str(folder)}
    monkeypatch.setattr(kernel_settings, "checkout", lambda start=None: repo)
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env(env))
    r = cli("test", "--list", env={"DEBUSSY_SESSION_ID": alpha})
    assert r.exit_code == 0 and [line.split()[0] for line in r.output.splitlines()] == [
        "lint",
        "pytest",
        "e2e",
    ]  # the board's, not Debussy's own


def test_the_help_of_test_says_what_it_runs_and_how_to_follow_a_long_suite(world, cli):
    out = " ".join(cli("test", "--help").output.split())
    assert "board's" in out and "heavy" in out and "--list" in out and "--detach" in out and "debussy run wait --id N" in out
    assert "debussy run -- <command>" in out  # what is heavy and no step of the board goes through the line as well
    assert "--fast" in out and "fast track" in out and "--lane" in out and "under 3 minutes on the CI, in two lanes" in out
    assert "(`[[test]]`)" in out  # the table's name is read whole: the help's markup takes a bracket for a style unless it is escaped


# --- the measure taken once every step passed in a card's session (ADR 0072)

WORK = """
[board]
name = "Travail"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "build"

[[test]]
id = "lint"
run = "uv run ruff check"
cwd = "core"

[[test]]
id = "pytest"
run = "uv run pytest --cov"
cwd = "core"
heavy = true
"""


@pytest.fixture
def work(world):
    """A card on a board that declares test steps, and the environment of its handler's session."""
    world.define("work", WORK)
    world.cards.create(NewCard(title="Une", board="work"))
    return {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}


def measures(world):
    return [e for e in Journal(world.ledger).of("card:1") if e.kind == "measured"]


def untimed(line):
    """The named numbers of a measure's line but the durations, the one figure two runs do not share."""
    return {k: v for k, v in j_measure(line).report.items() if not k.startswith("time.")}


def committed(repo):
    """The repository of `repo` with one commit holding a 2-line source file."""
    (repo / "a.py").write_text("1\n2\n")
    for args in (["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-q", "-m", "x"]):
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def test_when_every_step_passed_in_a_cards_session_its_tree_is_measured_once_and_said(world, cli, terminal, work, repo):
    committed(repo)
    r = cli("test", env=work)
    [line] = measures(world)
    assert r.exit_code == 0 and "all 2 steps passed" in r.output and line.text in r.output and line.text.startswith("mesure ")
    assert line.actor.ref == work["DEBUSSY_SESSION_ID"]


def test_debussy_test_measures_the_tree_where_it_ran(world, cli, terminal, work, repo):
    committed(repo)
    cli("test", env=work)
    [line] = measures(world)
    here = debussy_git.tree(repo)
    assert here is not None and j.measurement(line).commit == here.commit


@pytest.mark.parametrize("fast", [False, True])
def test_a_step_that_fails_leaves_the_card_unmeasured(world, cli, terminal, work, repo, fast):
    committed(repo)
    terminal.fail = "lint"
    assert cli("test", *(["--fast"] * fast), env=work).exit_code == 1 and measures(world) == []


def test_the_director_and_a_session_of_no_card_measure_nothing_and_the_tests_still_pass(world, cli, terminal, alpha, work, repo):
    committed(repo)
    assert cli("test", "--board", "work").exit_code == 0  # the Director's
    assert cli("test", env={"DEBUSSY_SESSION_ID": alpha}).exit_code == 0  # a board steward's: no card
    assert measures(world) == []


def test_listing_the_steps_or_detaching_the_suite_measures_nothing(world, cli, terminal, work, repo):
    committed(repo)
    world.executor.stay = True
    assert cli("test", "--list", env=work).exit_code == 0 and cli("test", "--detach", env=work).exit_code == 0
    assert measures(world) == []


def test_the_fast_track_measures_the_card_once_every_step_passed(world, cli, terminal, work, repo):
    committed(repo)
    r = cli("test", "--fast", env=work)
    [line] = measures(world)
    assert r.exit_code == 0 and "all 2 steps passed" in r.output and line.text in r.output and line.text.startswith("mesure ")
    assert "measures nothing" not in r.output and "measures nothing" not in r.stderr


def test_the_fast_track_measures_with_the_fast_suite(world, cli, terminal, repo, monkeypatch):
    world.define("bare", WORK.split("[[test]]")[0])  # a board that declares no step: Debussy's own run, its fast track under --fast
    world.cards.create(NewCard(title="Deux", board="bare"))
    env = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    (repo / "core" / "cli" / "debussy_cli").mkdir(parents=True)
    monkeypatch.setattr(checkout, "default_steps", lambda root, fast=False, lane=None: [checkout.Step("lint", ("lint",), root)])
    committed(repo)
    assert cli("test", "--fast", env=env).exit_code == 0
    [line] = [e for e in Journal(world.ledger).of("card:1") if e.kind == "measured"]
    assert j_measure(line).suite == "fast"


def test_a_full_run_measures_with_the_full_suite(world, cli, terminal, work, repo):
    committed(repo)
    assert cli("test", env=work).exit_code == 0
    assert [j_measure(e).suite for e in measures(world)] == ["full"]


def test_a_boards_own_steps_measure_with_the_full_suite_even_with_fast(world, cli, terminal, work, repo):
    committed(repo)
    assert cli("test", "--fast", env=work).exit_code == 0  # the board declares its steps: no fast track, every one runs
    assert [j_measure(e).suite for e in measures(world)] == ["full"]


def test_a_job_that_runs_the_suite_measures_the_card_of_its_session(world, cli, terminal, work, repo):
    committed(repo)
    assert cli("test", env={**work, "DEBUSSY_JOB_ID": "9"}).exit_code == 0 and len(measures(world)) == 1


def test_a_measure_that_cannot_be_taken_is_said_and_the_tests_still_pass(world, cli, terminal, work, repo):
    r = cli("test", env=work)  # the repository has no commit: git says nothing of its tree
    assert r.exit_code == 0 and "all 2 steps passed" in r.output and "the tree was not measured" in r.output
    assert measures(world) == []
    world.cards.set("1", Change.archived())
    committed(repo)
    r = cli("test", env=work)
    assert r.exit_code == 0 and "the tree was not measured" in r.output and measures(world) == []


# --- the report of named numbers (ADR 0072): a step writes it, it is erased before the suite and kept by the measure as it was written

REPORT_STEP = "report"


@pytest.fixture
def reporting(world, terminal, work, repo, monkeypatch):
    """Steps of the card's board with a last one, `report`, that writes a file; what the terminal says of the file as each step starts."""
    path = repo / "report.json"
    monkeypatch.setattr(
        checkout,
        "steps_for",
        lambda declared, root, fast=False, lane=None: [
            checkout.Step("lint", ("lint",), root),
            checkout.Step(REPORT_STEP, ("report",), root, report=path),
        ],
    )
    seen: list[bool] = []
    run = terminal.run

    def write(steps, logged=True):
        seen.append(path.exists())
        if steps[0].name == REPORT_STEP and terminal.fail != REPORT_STEP:
            path.write_text(terminal.report)
        run(steps, logged)

    terminal.report = '{"complexity.python": 22, "made.up": 1}'
    monkeypatch.setattr(terminal, "run", write)
    committed(repo)
    return type("Reporting", (), {"path": path, "seen": seen})


def test_the_report_file_is_erased_before_the_suite_and_its_text_goes_to_the_measure(world, cli, terminal, work, reporting):
    reporting.path.write_text('{"debts.lists": 1}')  # what an earlier run left
    assert cli("test", env=work).exit_code == 0
    assert reporting.seen == [False, False]  # not there when the first step starts, nor when the report step does
    [line] = measures(world)
    assert untimed(line) == {"complexity.python": 22, "made.up": 1}


@pytest.mark.parametrize("fast", [False, True])
def test_a_report_that_fails_does_not_fail_the_suite_and_the_tree_is_measured_without_it(world, cli, terminal, work, reporting, fast):
    terminal.fail = REPORT_STEP
    reporting.path.write_text('{"debts.lists": 1}')
    r = cli("test", *(["--fast"] * fast), env=work)
    assert r.exit_code == 0 and "report failed (exit 1)" in r.output and "without its report" in r.output
    [line] = measures(world)
    assert untimed(line) == {} and not j_measure(line).unreadable


def test_a_report_step_that_writes_structure_leaves_it_in_the_measured_line(world, cli, terminal, work, reporting):
    terminal.report = '{"structure": {"bricks": {}, "edges": {"added": [], "removed": []}, "names": {"added": [], "removed": []}, "unmeasured": {"console": "console"}}}'
    assert cli("test", env=work).exit_code == 0
    [line] = measures(world)
    s = j_measure(line).structure
    assert s is not None and s.unmeasured == {"console": "console"} and s.edges is not None and s.edges.added == ()


def test_an_empty_report_is_one_that_cannot_be_read(world, cli, terminal, work, reporting):
    terminal.report = ""
    assert cli("test", env=work).exit_code == 0  # an empty file is a report that cannot be read, and the line says so
    assert j_measure(measures(world)[0]).unreadable


def test_a_step_before_the_report_that_fails_writes_no_measure(world, cli, terminal, work, reporting):
    terminal.fail = "lint"
    assert cli("test", env=work).exit_code == 1 and measures(world) == [] and not reporting.path.exists()


def j_measure(line):
    from debussy.card import journal

    return journal.measurement(line)


# --- the durations of the steps (ADR 0072): a light step timed here, a heavy one by its job's run, never its wait in line


def test_each_step_is_timed_and_a_heavy_one_counts_its_run_not_its_wait(world, cli, terminal, work, repo, monkeypatch):
    committed(repo)
    ticks = iter([100.0, 102.5])  # the light step starts, ends
    monkeypatch.setattr(checkout, "_timer", lambda: next(ticks))
    get = world.queue.get

    def waited(id):  # asked at 10:00:00, waited five minutes in line, ran seven seconds
        return get(id).model_copy(
            update={"requested_at": "2026-11-08T10:00:00Z", "started_at": "2026-11-08T10:05:00Z", "ended_at": "2026-11-08T10:05:07Z"}
        )

    monkeypatch.setattr(world.queue, "get", waited)
    assert cli("test", env=work).exit_code == 0
    [line] = measures(world)
    assert j_measure(line).report == {"time.lint": 2.5, "time.pytest": 7.0, "time.total": 9.5}


def test_a_job_that_never_ran_leaves_its_step_without_a_duration(world, cli, terminal, work, repo, monkeypatch):
    committed(repo)
    get = world.queue.get
    monkeypatch.setattr(world.queue, "get", lambda id: get(id).model_copy(update={"started_at": None}))
    assert cli("test", env=work).exit_code == 0
    assert "time.pytest" not in j_measure(measures(world)[0]).report
