"""No verb that creates takes an id (ADR 0071): the system emits it, so `create` and `pull` declare no `--id`, and no body of a creation
the gateway takes has an `id` field."""

import typer
import typer.main
from fastapi.routing import APIRoute

from debussy_gateway.app import create_app
from debussy_cli import app as debussy

CREATING = ("create", "pull")


def creators_with_an_id(command, path: tuple[str, ...] = ()) -> tuple[list[str], list[str]]:
    """The creating verbs found under `command` (their paths) and those among them that declare `--id`."""
    found, wrong = [], []
    if hasattr(command, "commands"):  # typer builds its own click: a group is read by what it holds
        for name, sub in command.commands.items():
            f, w = creators_with_an_id(sub, (*path, name))
            found, wrong = found + f, wrong + w
    elif path and path[-1] in CREATING:
        found.append(" ".join(path))
        if any("--id" in p.opts or "--id" in p.secondary_opts for p in command.params):
            wrong.append(" ".join(path))
    return found, wrong


def test_no_verb_that_creates_takes_an_id():
    found, wrong = creators_with_an_id(typer.main.get_command(debussy.app))
    assert {"board create", "agent create", "instance agents pull", "card create"} <= set(found)  # the guard sees the verbs it guards
    assert wrong == [], f"a verb that creates takes an id, which the system emits: {wrong}"


def test_the_guard_fails_when_a_creating_verb_takes_an_id():
    board = typer.Typer()

    @board.command("create")
    def create(id: str = typer.Option("")): ...

    @board.command("list")
    def list_(id: str = typer.Option("")): ...  # only creation is guarded

    root = typer.Typer()
    root.add_typer(board, name="board")
    root.command("noop")(lambda: None)
    assert creators_with_an_id(typer.main.get_command(root)) == (["board create"], ["board create"])


def test_no_body_of_a_creation_the_gateway_takes_has_an_id():
    doc = create_app(sweep_every=0).openapi()  # the contract: every route, nothing opened
    made = {
        path: op
        for path, ops in doc["paths"].items()
        for verb, op in ops.items()
        if verb == "post" and op["operationId"].startswith(("create_", "pull_"))
    }
    assert {"/boards", "/cards"} <= set(made)  # the guard sees the creations it guards
    for path, op in made.items():
        schema = op["requestBody"]["content"]["application/json"]["schema"]
        body = doc["components"]["schemas"][schema["$ref"].rsplit("/", 1)[1]] if "$ref" in schema else schema
        assert "id" not in body.get("properties", {}), f"POST {path}: the body of a creation has an id field, which the system emits"
