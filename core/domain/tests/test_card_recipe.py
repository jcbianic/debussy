"""A recipe a board names is run by Debussy and what it writes is deposited (ADR 0099): `recipe` gives the command to submit with a
fresh `{out}` outside the worktree; `produce` checks the job (its session, its end, its command and folder against the recipe now) and
the tree (clean), then deposits what `{out}` holds at the commit it read, with the recipe and the job on the line. A type with a recipe
is never deposited by hand, but for a server. Through `Cards`, a played queue and a made-up tree."""

import shlex
from collections.abc import Mapping
from pathlib import Path

import pytest

from debussy.card import Change, NewCard
from debussy.git import Tree
from debussy.journal import Entry, Journal
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 8
COMMIT = "3f9c2e1"
MANIFEST = '[[shots]]\nfile = "a.png"\nkey = "home"\ndescription = "L\'accueil"\nside = "after"\n'
BOARD = """
[board]
name = "Auto"

[[recipes]]
id = "parcours"
label = "Parcours réel"
run = "env E2E_SHOTS={out} pnpm e2e"
cwd = "web"

[[recipes]]
id = "docs"
run = "make docs OUT={out}"

[[recipes]]
id = "apercu"
run = "python3 -m http.server {port}"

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

[[types.artifacts]]
id = "docs"
label = "Docs"
form = "file"
recipe = "docs"

[[types.artifacts]]
id = "app"
label = "L'application"
form = "server"
recipe = "apercu"

[[types.artifacts]]
id = "notes"
label = "Notes"

[[states]]
id = "framing"

[[states]]
id = "review"
from = ["framing"]
when = { artifact = "demo" }
"""


@pytest.fixture
def card(world, tmp_path):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self"))
    world.sites = world.with_servers(tmp_path / "cards")
    world.tree = Tree(COMMIT, False, "", (), {})
    world.sites.tree = lambda root: world.tree
    world.work = Path(world.sites.open("1", [r.id for r in world.boards.repositories("self")]).works[0])
    (world.work / "web").mkdir()
    return world


def handler(w) -> Caller:
    return Caller("session", w.cards.get("1").handler.id)


def refusal(f) -> tuple[Kind, str]:
    with pytest.raises(DomainError) as e:
        f()
    return e.value.kind, e.value.code


def journal(w) -> list[Entry]:
    return Journal(w.ledger).of("card:1")


def run(w, type="demo", files: Mapping[str, bytes | str] | None = None, rc=0, as_=None, command=None):
    """`recipe` asked, its job run as the queue plays it (written `files` in `{out}`, ended `rc`); the job's id and the recipe's."""
    r = w.cards.deposits.recipe("1", type, handler(w))
    written: Mapping[str, bytes | str] = {"m.toml": MANIFEST, "a.png": PNG} if files is None else files
    for n, data in written.items():
        Path(r.out, n).write_bytes(data.encode() if isinstance(data, str) else data)
    w.executor.answers[command or shlex.join(r.argv)] = ("", rc)
    job = w.queue.submit(command.split() if command else r.argv, r.cwd, as_ or handler(w))
    w.queue.sweep()
    return job.id, r


def test_recipe_gives_the_command_with_a_fresh_out_outside_the_worktree(card):
    r = card.cards.deposits.recipe("1", "demo", handler(card))
    assert (r.recipe, r.cwd) == ("parcours", str(card.work / "web"))
    assert r.argv == ["env", f"E2E_SHOTS={r.out}", "pnpm", "e2e"]
    assert Path(r.out).is_dir() and Path(r.out).parent == card.work.parent / "recipes" and not Path(r.out).is_relative_to(card.work)
    assert card.cards.deposits.recipe("1", "demo", handler(card)).out != r.out


def test_recipe_is_refused_to_another_card_s_session_and_for_a_type_with_none_or_a_server(card):
    card.cards.create(NewCard(title="Autre", board="self"))
    other = Caller("session", card.cards.get("2").handler.id)
    assert refusal(lambda: card.cards.deposits.recipe("1", "demo", other)) == (Kind.REFUSED, "NOT_YOURS")
    assert refusal(lambda: card.cards.deposits.recipe("1", "notes", handler(card))) == (Kind.REFUSED, "RECIPE")
    assert refusal(lambda: card.cards.deposits.recipe("1", "app", handler(card))) == (Kind.REFUSED, "RECIPE")


def test_produce_deposits_a_version_at_the_commit_read_with_its_recipe_and_job(card):
    job, _ = run(card)
    p = card.cards.deposits.produce("1", "demo", job, handler(card))
    assert (p.type, p.version, p.commit, p.recipe, p.job, p.ignored) == ("demo", 1, COMMIT, "parcours", job, [])
    [line] = [e for e in journal(card) if e.kind == "artifact"]
    assert (line.data["type"], line.data["recipe"], line.data["job"], line.data["commit"]) == ("demo", "parcours", str(job), COMMIT)
    card.tree = Tree("aaaaaaa", False, "", (), {})
    job2, _ = run(card)
    assert card.cards.deposits.produce("1", "demo", job2, handler(card)).version == 2


def test_what_the_recipe_wrote_beside_the_manifest_s_images_is_told_ignored(card):
    job, _ = run(card, files={"m.toml": MANIFEST, "a.png": PNG, "extra.png": PNG, "log.txt": "x"})
    assert card.cards.deposits.produce("1", "demo", job, handler(card)).ignored == ["extra.png", "log.txt"]


def test_a_recipe_of_a_file_deposits_its_files(card):
    job, _ = run(card, "docs", files={"a.md": "a", "b.md": "b"})
    p = card.cards.deposits.produce("1", "docs", job, handler(card))
    assert (p.version, p.commit, p.artifacts) == (1, COMMIT, 2)


def test_produce_fills_the_entry_condition_on_the_artifact(card):
    with pytest.raises(DomainError):
        card.cards.set("1", Change.to_state("review"))
    job, _ = run(card)
    card.cards.deposits.produce("1", "demo", job, handler(card))
    assert card.cards.set("1", Change.to_state("review")).state == "review"


def refuses_and_leaves_the_journal(card, f, code, kind=Kind.REFUSED):
    before = len(journal(card))
    assert refusal(f) == (kind, code)
    assert len(journal(card)) == before


def test_a_job_of_another_card_or_one_that_lives_or_is_absent_is_refused_JOB(card):
    card.cards.create(NewCard(title="Autre", board="self"))
    other = Caller("session", card.cards.get("2").handler.id)
    job, _ = run(card, as_=other)
    refuses_and_leaves_the_journal(card, lambda: card.cards.deposits.produce("1", "demo", job, handler(card)), "JOB")
    refuses_and_leaves_the_journal(card, lambda: card.cards.deposits.produce("1", "demo", 999, handler(card)), "JOB")
    card.executor.stay = True
    r = card.cards.deposits.recipe("1", "demo", handler(card))
    live = card.queue.submit(r.argv, r.cwd, handler(card))
    card.queue.sweep()
    refuses_and_leaves_the_journal(card, lambda: card.cards.deposits.produce("1", "demo", live.id, handler(card)), "JOB")


def test_a_job_that_failed_deposits_nothing_FAILED(card):
    job, _ = run(card, rc=2)
    refuses_and_leaves_the_journal(card, lambda: card.cards.deposits.produce("1", "demo", job, handler(card)), "FAILED")


def test_a_job_that_is_not_the_recipe_as_it_is_now_is_refused_MOVED(card):
    job, r = run(card, command="env E2E_SHOTS=x pnpm e2e --other")
    refuses_and_leaves_the_journal(card, lambda: card.cards.deposits.produce("1", "demo", job, handler(card)), "MOVED")
    elsewhere = card.work.parent / "elsewhere"
    elsewhere.mkdir()
    r = card.cards.deposits.recipe("1", "demo", handler(card))
    argv = ["env", f"E2E_SHOTS={elsewhere}", "pnpm", "e2e"]  # an out that is not under the card's recipes
    card.executor.answers[shlex.join(argv)] = ("", 0)
    j = card.queue.submit(argv, r.cwd, handler(card))
    card.queue.sweep()
    refuses_and_leaves_the_journal(card, lambda: card.cards.deposits.produce("1", "demo", j.id, handler(card)), "MOVED")
    r = card.cards.deposits.recipe("1", "demo", handler(card))
    card.executor.answers[shlex.join(r.argv)] = ("", 0)
    j = card.queue.submit(r.argv, str(card.work), handler(card))  # another folder
    card.queue.sweep()
    refuses_and_leaves_the_journal(card, lambda: card.cards.deposits.produce("1", "demo", j.id, handler(card)), "MOVED")


def test_the_board_edited_between_the_job_and_the_deposit_is_MOVED(card):
    job, _ = run(card)
    card.define("self", BOARD.replace("pnpm e2e", "pnpm e2e --all"))
    refuses_and_leaves_the_journal(card, lambda: card.cards.deposits.produce("1", "demo", job, handler(card)), "MOVED")


def test_a_dirty_tree_or_none_deposits_nothing(card):
    job, _ = run(card)
    card.tree = Tree(COMMIT, True, "", (), {})
    refuses_and_leaves_the_journal(card, lambda: card.cards.deposits.produce("1", "demo", job, handler(card)), "DIRTY")
    card.sites.tree = lambda root: None
    refuses_and_leaves_the_journal(card, lambda: card.cards.deposits.produce("1", "demo", job, handler(card)), "TREE", Kind.NOT_FOUND)


def test_a_manifest_that_says_another_commit_is_refused_COMMIT(card):
    job, _ = run(card, files={"m.toml": 'commit = "fedcba9"\n' + MANIFEST, "a.png": PNG})
    refuses_and_leaves_the_journal(card, lambda: card.cards.deposits.produce("1", "demo", job, handler(card)), "COMMIT")


def test_a_type_with_a_recipe_refuses_a_deposit_by_hand(card, tmp_path):
    f = tmp_path / "a.md"
    f.write_text("x")
    for t in ("demo", "docs"):
        refuses_and_leaves_the_journal(card, lambda t=t: card.cards.deposits.deposit("1", t, [f], handler(card)), "RECIPE")
    assert card.cards.deposits.deposit("1", "notes", [f], handler(card))


def test_a_server_with_a_recipe_is_still_deposited_by_its_commit(card):
    assert card.cards.deposits.deposit("1", "app", [], handler(card), commit=COMMIT)[0].type == "app"


def test_a_job_that_failed_shows_failed_in_the_history(card):
    job, _ = run(card, rc=2)
    assert [(x.id, x.ending, x.code, x.cwd) for x in card.cards._history([card.cards.get("1").handler.id])][-1][:3] == (job, "failed", 2)


def shown(w, type="demo"):
    """The artifacts of the card as its page reads them."""
    return [a for a in w.cards.get("1").artifacts if a.type == type]


def test_an_artifact_produced_by_a_recipe_says_its_recipe_job_and_commit(card):
    job, _ = run(card, "docs", files={"a.md": "a"})
    card.cards.deposits.produce("1", "docs", job, handler(card))
    [a] = shown(card, "docs")
    assert (a.recipe, a.recipe_label, a.job, a.commit) == ("docs", "docs", job, COMMIT)  # a recipe with no label is read by its id
    job2, _ = run(card)
    card.cards.deposits.produce("1", "demo", job2, handler(card))
    assert [(a.recipe, a.recipe_label, a.job, a.commit) for a in shown(card)] == [("parcours", "Parcours réel", job2, COMMIT)]


def test_an_artifact_deposited_by_hand_says_no_recipe(card, tmp_path):
    f = tmp_path / "a.md"
    f.write_text("x")
    card.cards.deposits.deposit("1", "notes", [f], handler(card))
    [a] = shown(card, "notes")
    assert (a.recipe, a.recipe_label, a.job) == ("", "", 0)


def test_a_recipe_renamed_since_is_shown_by_its_label_now(card):
    job, _ = run(card)
    card.cards.deposits.produce("1", "demo", job, handler(card))
    card.define("self", BOARD.replace('label = "Parcours réel"', 'label = "Parcours neuf"'))
    assert shown(card)[0].recipe_label == "Parcours neuf"
    card.define(
        "self",
        BOARD.replace('id = "parcours"\nlabel = "Parcours réel"\n', 'id = "autre"\n').replace('recipe = "parcours"', 'recipe = "autre"'),
    )
    assert shown(card)[0].recipe_label == "parcours"  # the recipe is gone: its id stays
