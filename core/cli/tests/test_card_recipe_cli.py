"""`debussy card artifact --run | --detach | --job` through typer, on the in-memory bricks and a played queue (ADR 0099): the recipe is a job
of the line, followed here; with 0 its `{out}` is deposited at the commit Debussy read. The played executor writes a manifest in `{out}`."""

from pathlib import Path

import pytest

from debussy.card import NewCard
from debussy.git import Tree

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 8
MANIFEST = '[[shots]]\nfile = "a.png"\nkey = "home"\ndescription = "L\'accueil"\nside = "after"\n'
BOARD = """
[board]
name = "Auto"

[[recipes]]
id = "parcours"
run = "env E2E_SHOTS={out} pnpm e2e"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "demo"
label = "Démo"
form = "captures"
recipe = "parcours"
axes = { theme = ["light", "dark"] }
default = { theme = "light" }

[[states]]
id = "framing"
"""


@pytest.fixture
def card(world, tmp_path):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self"))
    sites = world.with_servers(tmp_path / "cards")
    sites.tree = lambda root: Tree("3f9c2e1", False, "", (), {})
    place = sites.open("1", [r.id for r in world.boards.repositories("self")])
    Path(place.works[0]).mkdir(parents=True, exist_ok=True)
    start = world.executor.start

    def writes(job, command, cwd, env, mem_mib=0):
        for word in command.replace("'", "").split():
            if word.startswith("E2E_SHOTS="):
                out = Path(word.partition("=")[2])
                (out / "m.toml").write_text(MANIFEST)
                (out / "a.png").write_bytes(PNG)
        return start(job, command, cwd, env, mem_mib)

    world.executor.start = writes
    world.me = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    return world


def test_run_deposits_and_says_the_version_the_commit_the_recipe_and_the_job(card, cli):
    r = cli("card", "artifact", "--id", "1", "--type", "demo", "--run", env=card.me)
    assert r.exit_code == 0 and "deposited demo v1 at 3f9c2e1 by recipe parcours (job #1)" in r.output
    assert cli("card", "artifact", "--id", "1", "--type", "demo", "--run", env=card.me).output.strip().endswith("(job #2)")


def test_a_failed_job_exits_1_and_deposits_nothing(card, cli):
    start = card.executor.start

    def red(job, command, cwd, env, mem_mib=0):
        card.executor.answers[command] = ("boom\n", 2)
        return start(job, command, cwd, env, mem_mib)

    card.executor.start = red
    r = cli("card", "artifact", "--id", "1", "--type", "demo", "--run", env=card.me)
    assert r.exit_code == 1 and "RECIPE: parcours failed (exit 2): nothing deposited" in r.output
    assert [x.kind for x in card.cards.get("1").journal if x.kind == "artifact"] == []


def test_detach_prints_the_job_alone_and_job_deposits_it_later(card, cli):
    card.executor.stay = True
    r = cli("card", "artifact", "--id", "1", "--type", "demo", "--run", "--detach", env=card.me)
    assert r.exit_code == 0 and r.output.strip() == "1"
    assert [x for x in card.cards.get("1").journal if x.kind == "artifact"] == []
    out = Path(card.queue.get(1).command.split("E2E_SHOTS=")[1].split()[0])
    (out / "m.toml").write_text(MANIFEST)
    (out / "a.png").write_bytes(PNG)
    card.executor.finish(1, 0)
    r = cli("card", "artifact", "--id", "1", "--type", "demo", "--job", "1", env=card.me)
    assert r.exit_code == 0 and "deposited demo v1 at 3f9c2e1 by recipe parcours (job #1)" in r.output


def test_run_inside_a_job_is_refused_INLINE(card, cli):
    r = cli("card", "artifact", "--id", "1", "--type", "demo", "--run", env={**card.me, "DEBUSSY_JOB_ID": "9"})
    assert r.exit_code == 2 and "INLINE" in r.output and card.queue.list() == []


@pytest.mark.parametrize(
    "extra", [["--file", "x"], ["--url", "https://a.b"], ["--commit", "abc"], ["--path", "/x"], ["--show"], ["--interactive"]]
)
def test_run_and_job_do_not_combine_with_a_deposit_by_hand(card, cli, extra):
    assert cli("card", "artifact", "--id", "1", "--type", "demo", "--run", *extra, env=card.me).exit_code == 2
    assert cli("card", "artifact", "--id", "1", "--type", "demo", "--job", "1", *extra, env=card.me).exit_code == 2


def test_detach_without_run_and_run_with_job_are_invalid(card, cli):
    assert cli("card", "artifact", "--id", "1", "--type", "demo", "--detach", env=card.me).exit_code == 2
    assert cli("card", "artifact", "--id", "1", "--type", "demo", "--run", "--job", "1", env=card.me).exit_code == 2
    assert card.queue.list() == []
