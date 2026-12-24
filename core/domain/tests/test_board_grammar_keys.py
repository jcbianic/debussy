"""The grammar's keys are written once, in `grammar.KEYS`, and the docstring that `prompts` gives the Board Steward and the console's help
say every one the reader reads: a test fails as soon as they part. Pure grammar."""

import re
import textwrap

import pytest

from debussy.board import grammar
from debussy.board.grammar import CORE_KEYS, KEYS
from debussy.kernel.errors import DomainError

INLINE = {
    "states.sort",
    "post",
    "types.decisions.options",
    "targets.usual.figure",
}  # sets of keys written in a line, in the text of the table that holds them
HOST = {
    "states.sort": "states",
    "post": "board",
    "types.decisions.options": "types.decisions",
    "targets.usual.figure": "targets.usual",
}  # the table whose text names them
EXEMPT = {
    "presets.states",
    "targets.usual",
}  # its keys are the ids of the board's states, the names of the tracked figures: not the grammar's


def docstring() -> list[tuple[str, list[str], str]]:
    """The tables of the docstring's example: (name, its keys, its text), the keys of the lines at the table's own level."""
    lines = grammar.__doc__.split("\n")
    start = next(i for i, x in enumerate(lines) if x.strip() == "[board]")
    end = next(i for i, x in enumerate(lines) if i > start and x.startswith("Every key"))
    tables: list[tuple[str, list[str], list[str]]] = []
    for x in textwrap.dedent("\n".join(lines[start:end])).split("\n"):
        if head := re.match(r"\[{1,2}([a-z.]+)\]{1,2}", x):
            name = table_of(head[1])
            if not tables or tables[-1][0] != name or x.startswith("[["):
                tables.append((name, [], []))
            else:
                continue
        elif tables and (key := re.match(r"([a-z_]+) = ", x)):
            tables[-1][1].append(key[1])
        if tables:
            tables[-1][2].append(x)
    merged: dict[str, tuple[list[str], str]] = {}
    for name, keys, text in tables:
        known = merged.get(name, ([], ""))
        merged[name] = (known[0] + [k for k in keys if k not in known[0]], known[1] + "\n".join(text) + "\n")
    return [(name, keys, text) for name, (keys, text) in merged.items()]


def table_of(name: str) -> str:
    """`team.architect` is a table of `KEYS["team"]`: the agent's id is the file's, not the grammar's."""
    return "team" if name.startswith("team.") else name


def read(table: str) -> frozenset[str]:
    """What the docstring owes a table: the keys the reader reads, bar the core's."""
    return KEYS[table] - CORE_KEYS.get(table, frozenset())


def test_the_docstring_has_the_tables_of_the_grammar_and_no_other():
    tables = {name for name, _, _ in docstring()}
    assert {t.split(".")[0] for t in tables} == KEYS[""]
    assert tables == {t for t in KEYS if t and t not in INLINE} | EXEMPT


@pytest.mark.parametrize("table", [t for t in KEYS if t not in INLINE and t])
def test_a_table_of_the_docstring_has_exactly_the_keys_the_reader_reads(table):
    found = docstring()
    keys = {name: k for name, k, _ in found}[table]
    keys += [n.split(".")[-1] for n, _, _ in found if n.rsplit(".", 1)[0] == table and "." in n]  # a table inside it is a key of it too
    assert sorted(keys) == sorted(read(table)), f"[{table}] : the docstring and KEYS part"


@pytest.mark.parametrize("table", sorted(INLINE))
def test_the_keys_written_in_a_line_are_named_in_the_text_of_their_table(table):
    text = {name: text for name, _, text in docstring()}[HOST[table]]
    for key in read(table):
        assert re.search(rf"\b{key}\b", text), f"`{key}` of {table} is not named in the text of [{HOST[table]}]"


def test_a_core_key_is_read_though_the_docstring_does_not_list_it():
    assert all(KEYS[t] >= k for t, k in CORE_KEYS.items())


FULL = """
[board]
name = "Livraison"
steward = { agents = "chef", threshold = 60, brief = "Le travail." }
guide = "guides/livraison.md"

[team.chef]
instructions = "Tu travailles pour ce board."

[[repositories]]
id = "app"
repository = "acme/app"
default = true

[[recipes]]
id = "apercu"
run = "node serve.mjs --port {port}"

[[states]]
id = "todo"
sort = { by = "entered" }

[[states]]
id = "done"
end = "success"
when = { children = "ended" }

[[columns]]
id = "all"
states = ["todo", "done"]

[[types]]
id = "idea"

[[types.artifacts]]
id = "page"
form = "server"
recipe = "apercu"

[[types.decisions]]
id = "framing"
on = ["page"]
options = [{ id = "go", label = "Go", green = true }]

[[types.journal]]
id = "question"

[activity]
first = "failed"

[artifacts]
first = ["page"]

[watch]
steward = "gardien"
stalled = "30m"


[lots]
steward = "gestionnaire"
[split]
parent = "idea"

[targets]
lead = { idea = "2d" }

[targets.usual]
coverage = { side = "low", low = 80 }

[[routines]]
id = "hygiene"
every = "30m"
title = "Hygiène"

[routines.when]
quota = "ok"

[routines.arms]
group = "framed"
type = "idea"

[[presets]]
id = "cadrage"

[presets.states]
todo = 1

[presets.paused]
states = ["todo"]

[[test]]
id = "pytest"
run = "uv run pytest"
"""

INLINED = {  # where the reader reads the inline sets: the text to put a key in
    "states.sort": ('sort = { by = "entered" }', 'sort = { by = "entered", zzz = 1 }'),
    "post": ('brief = "Le travail." }', 'brief = "Le travail.", zzz = 1 }'),
    "types.decisions.options": ("green = true }", "green = true, zzz = 1 }"),
    "targets.usual.figure": ("low = 80 }", "low = 80, zzz = 1 }"),
}


def test_the_example_of_the_test_is_a_board():
    assert grammar.parse(FULL).name == "Livraison"


@pytest.mark.parametrize("table", sorted(t for t in KEYS if t and t not in INLINE and t not in EXEMPT))
def test_the_reader_refuses_a_key_the_table_does_not_know(table):
    head = f"[[{table}]]" if f"[[{table}]]" in FULL else "[team.chef]" if table == "team" else f"[{table}]"
    text = FULL.replace(f"{head}\n", f"{head}\nzzz = 1\n", 1)
    assert text != FULL, f"{head} is not in the example"
    with pytest.raises(DomainError) as e:
        grammar.parse(text)
    assert re.match(r"[a-z_.\[\]0-9]*zzz : clé inconnue", e.value.why)


@pytest.mark.parametrize("table", sorted(INLINE))
def test_the_reader_refuses_a_key_a_line_does_not_know(table):
    old, new = INLINED[table]
    assert old in FULL
    with pytest.raises(DomainError) as e:
        grammar.parse(FULL.replace(old, new, 1))
    assert "zzz" in e.value.why


TUNABLE = """
[board]
name = "B"
{board}

[[states]]
id = "todo"

[[types]]
id = "idea"
handler = {handler}
"""


def tuned(handler='{ agents = "dev", tunable = true }', board=""):
    return grammar.parse(TUNABLE.format(handler=handler, board=board))


def test_a_card_type_exposes_its_tuning_in_the_long_form_of_its_handler():
    assert tuned().cards.types[0].handler.tunable is True


def test_a_card_type_exposes_nothing_by_default():
    assert tuned('{ agents = "dev", brief = "Le travail." }').cards.types[0].handler.tunable is False
    assert tuned('"dev"').cards.types[0].handler.tunable is False


def test_tunable_is_a_boolean():
    with pytest.raises(DomainError) as e:
        tuned('{ agents = "dev", tunable = "oui" }')
    assert "types[0].handler.tunable" in e.value.why


@pytest.mark.parametrize("board", ['steward = { agents = "chef", tunable = true }'])
def test_tunable_is_refused_outside_the_handler_of_a_type_and_says_where_it_goes(board):
    with pytest.raises(DomainError) as e:
        tuned(board=board)
    assert "board.steward.tunable" in e.value.why
    assert "types[].handler" in e.value.why
