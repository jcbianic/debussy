"""A board's test steps (ADR 0052, D7): `[[test]]` in its file, the suite `debussy test` runs for its cards, checked whole when the file is
read and read back by `Boards.test_steps`. Pure grammar, then through the interface."""

import pytest

from debussy.board import grammar
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Livraison"

[[states]]
id = "todo"
"""

STEPS = """
[[test]]
id = "lint"
run = "uv run ruff check"
cwd = "core"

[[test]]
id = "pytest"
run = "uv run pytest --cov -k 'not slow'"
cwd = "core"
heavy = true

[[test]]
id = "e2e"
run = "pnpm e2e"
cwd = "core/console"
heavy = true
"""


def parse(steps=STEPS, board=BOARD):
    return grammar.parse(board + steps)


def refusal(steps, board=BOARD):
    with pytest.raises(DomainError) as e:
        parse(steps, board)
    assert e.value.kind is Kind.INVALID and e.value.code == "DEFINITION"
    return e.value.why


def test_a_board_declares_its_test_steps_in_order_and_a_board_without_declares_none():
    steps = parse().tests
    assert [(s.id, s.argv, s.cwd, s.heavy) for s in steps] == [
        ("lint", ("uv", "run", "ruff", "check"), "core", False),
        ("pytest", ("uv", "run", "pytest", "--cov", "-k", "not slow"), "core", True),  # split like a shell would, quotes kept together
        ("e2e", ("pnpm", "e2e"), "core/console", True),
    ]
    assert parse("").tests == ()


def test_a_step_needs_only_an_id_and_a_command_and_is_light_and_at_the_root_by_default():
    (s,) = parse('[[test]]\nid = "unit"\nrun = "make test"\n').tests
    assert (s.argv, s.cwd, s.heavy, s.report) == (("make", "test"), "", False, "")


def test_a_step_names_the_report_it_writes_a_file_of_the_repository_never_above_it():
    (s,) = parse('[[test]]\nid = "report"\nrun = "node tools/report.mjs"\ncwd = "web"\nreport = "./out/report.json"\n').tests
    assert (s.cwd, s.report) == ("web", "out/report.json")
    for path in ("/tmp/report.json", "../report.json"):
        assert "test[0].report" in refusal(f'[[test]]\nid = "report"\nrun = "make report"\nreport = "{path}"\n')


@pytest.mark.parametrize(
    ("step", "place"),
    [
        ('run = "make"', "test[0].id"),  # no id
        ('id = "Bad Id"\nrun = "make"', "test[0].id"),
        ('id = "a"', "test[0].run"),  # no command
        ('id = "a"\nrun = ""', "test[0].run"),
        ('id = "a"\nrun = "   "', "test[0].run"),
        ('id = "a"\nrun = 3', "test[0].run"),
        ('id = "a"\nrun = "echo \'oops"', "test[0].run"),  # an unclosed quote
        ('id = "a"\nrun = "make"\ncwd = "/etc"', "test[0].cwd"),
        ('id = "a"\nrun = "make"\ncwd = "../outside"', "test[0].cwd"),
        ('id = "a"\nrun = "make"\ncwd = "core/../.."', "test[0].cwd"),
        ('id = "a"\nrun = "make"\ncwd = 3', "test[0].cwd"),
        ('id = "a"\nrun = "make"\nheavy = "yes"', "test[0].heavy"),
        ('id = "a"\nrun = "make"\nspeed = 1', "test[0].speed"),
    ],
)
def test_a_step_out_of_the_grammar_is_refused_with_its_place(step, place):
    assert refusal(f"[[test]]\n{step}\n").startswith(place)


@pytest.mark.parametrize("run", ["make test && make lint", "make | tee log", "make; make", "make > out.txt", "make &", "make 2>&1"])
def test_a_command_is_run_without_a_shell_so_a_pipe_or_an_and_is_refused_and_says_what_to_do(run):
    why = refusal(f'[[test]]\nid = "a"\nrun = "{run}"\n')
    assert why.startswith("test[0].run") and "sh -c" in why


def test_a_step_that_queues_itself_is_refused_because_a_heavy_step_is_queued_by_debussy_test():
    why = refusal('[[test]]\nid = "a"\nrun = "debussy run -- pnpm e2e"\n')
    assert why.startswith("test[0].run") and "heavy = true" in why
    assert parse('[[test]]\nid = "a"\nrun = "debussy test --list"\n').tests[0].argv[0] == "debussy"  # another debussy command is no harm


def test_two_steps_with_the_same_id_are_refused():
    assert "lint est déclaré deux fois" in refusal('[[test]]\nid = "lint"\nrun = "a"\n[[test]]\nid = "lint"\nrun = "b"\n')


def test_a_board_declares_thirty_steps_at_most():
    def steps(n):
        return "".join(f'[[test]]\nid = "s{i}"\nrun = "make"\n' for i in range(n))

    assert len(parse(steps(30)).tests) == 30
    assert "30" in refusal(steps(31))


def test_the_table_is_a_list_of_tables():
    assert refusal("", board='test = "make"\n' + BOARD).startswith("test")
    assert refusal("[test]\nid = 'a'\n").startswith("test")


def test_a_board_that_takes_the_post_model_declares_no_test_step():
    why = refusal('[[test]]\nid = "a"\nrun = "make"\n', board='[board]\nname = "Poste"\nmodel = "poste"\n')
    assert "test" in why and "modèle" in why


def test_the_grammar_a_board_author_is_given_says_the_table():
    assert "[[test]]" in grammar.__doc__ and "debussy test" in grammar.__doc__ and "heavy" in grammar.__doc__


# --- through the interface


def test_the_steps_of_a_board_are_read_back_in_order_with_their_command_split(world):
    world.define("livraison", BOARD + STEPS)
    steps = world.boards.test_steps("livraison")
    assert [(s.id, s.argv, s.cwd, s.heavy) for s in steps] == [
        ("lint", ["uv", "run", "ruff", "check"], "core", False),
        ("pytest", ["uv", "run", "pytest", "--cov", "-k", "not slow"], "core", True),
        ("e2e", ["pnpm", "e2e"], "core/console", True),
    ]


def test_a_board_with_no_step_has_none_and_an_unknown_board_is_not_found(world):
    world.add_board("plain", "todo", "shipped")
    assert world.boards.test_steps("plain") == []
    with pytest.raises(DomainError) as e:
        world.boards.test_steps("nope")
    assert e.value.kind is Kind.NOT_FOUND


def test_the_steps_are_the_active_definitions(world):
    world.define("livraison", BOARD + STEPS)
    world.define("livraison", BOARD + '[[test]]\nid = "only"\nrun = "make"\n')
    assert [s.id for s in world.boards.test_steps("livraison")] == ["only"]
