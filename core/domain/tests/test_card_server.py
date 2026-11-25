"""The server of a card (ADR 0097): the Director launches, reads and stops a server on the card's worksite, for an artifact of the form
`server` whose deposit says "ready to look at, at this commit". Through `Cards`, on an in-memory ledger, real short processes."""

import time

import pytest

from debussy.card import NewCard
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

HANDLER = Caller("session", "id-0001")
COMMIT = "0123456789abcdef"
BOARD = """
[board]
name = "Auto"

[[types]]
id = "work"

[[types.artifacts]]
id = "app"
label = "L'application"
form = "server"
run = "python3 -m http.server {port} --bind 127.0.0.1"
cwd = "web"

[[types.artifacts]]
id = "broken"
label = "Le cassé"
form = "server"
run = "python3 -c 'import sys; print(\\"boom\\"); sys.exit(3)'"

[[types.artifacts]]
id = "notes"
label = "Les notes"

[[states]]
id = "framing"
label = "Cadrage"
"""


@pytest.fixture
def card(world, tmp_path):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self"))
    world.sites = world.with_servers(tmp_path / "cards")
    return world


def refusal(f) -> tuple[Kind, str]:
    with pytest.raises(DomainError) as e:
        f()
    return e.value.kind, e.value.code


def worktree(w, tmp_path, sub="web"):
    """The card's work folder (named by its repository's id), and `sub` made in it."""
    place = w.sites.open("1", [r.id for r in w.boards.repositories("self")])
    folder = place.works[0] if not sub else place.works[0] + "/" + sub
    from pathlib import Path

    Path(folder).mkdir(parents=True, exist_ok=True)
    return folder


def waits(w, states=("up", "failed")):
    end = time.monotonic() + 8
    while (s := w.cards.server("1", "app")).state not in states and time.monotonic() < end:
        time.sleep(0.05)
    return s


def test_a_server_is_off_with_what_its_board_declares_before_anything_is_deposited(card):
    s = card.cards.server("1", "app")
    assert (s.state, s.port, s.commit, s.path, s.cwd, s.within) == ("off", 0, "", "", "web", 60)
    assert s.run[-2:] == ["--bind", "127.0.0.1"] and "{port}" in s.run


def test_the_whole_cycle_deposit_serve_read_stop(card, tmp_path):
    worktree(card, tmp_path)
    card.cards.deposit_set("1", "app", [], HANDLER, commit=COMMIT, path="/panier")
    started = card.cards.serve("1", "app")
    assert started.state == "starting" and started.port > 0 and (started.commit, started.path) == (COMMIT, "/panier")
    up = waits(card)
    assert up.state == "up" and up.port == started.port
    assert card.cards.serve("1", "app").port == started.port  # never a second one
    stopped = card.cards.stop_server("1", "app")
    assert (stopped.state, stopped.why) == ("off", "manual")
    assert card.cards.server("1", "app").state == "off"


def test_a_server_that_fails_says_its_code_and_the_end_of_its_log(card, tmp_path):
    worktree(card, tmp_path, "")
    card.cards.deposit_set("1", "broken", [], HANDLER, commit=COMMIT)
    assert card.cards.serve("1", "broken").state in ("starting", "failed")
    end = time.monotonic() + 8
    while (s := card.cards.server("1", "broken")).state == "starting" and time.monotonic() < end:
        time.sleep(0.05)
    assert (s.state, s.why, s.code, s.tail) == ("failed", "exit", 3, ["boom"])


def test_only_the_director_launches_or_stops_a_server(card, tmp_path):
    worktree(card, tmp_path)
    card.cards.deposit_set("1", "app", [], HANDLER, commit=COMMIT)
    assert refusal(lambda: card.cards.serve("1", "app", HANDLER)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert refusal(lambda: card.cards.stop_server("1", "app", HANDLER)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert card.cards.server("1", "app").state == "off"


def test_a_type_that_is_no_server_a_missing_deposit_or_a_missing_folder_are_refused(card, tmp_path):
    assert refusal(lambda: card.cards.serve("1", "notes")) == (Kind.INVALID, "SERVER")
    assert refusal(lambda: card.cards.serve("1", "app")) == (Kind.REFUSED, "NOT_DEPOSITED")
    card.cards.deposit_set("1", "app", [], HANDLER, commit=COMMIT)
    assert refusal(lambda: card.cards.serve("1", "app")) == (Kind.NOT_FOUND, "SERVER_CWD")  # no `web` in the worktree
    assert card.cards.server("1", "app").state == "off"


def test_with_no_worksite_there_is_no_server(world):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self"))
    world.cards.deposit_set("1", "app", [], HANDLER, commit=COMMIT)
    assert refusal(lambda: world.cards.serve("1", "app")) == (Kind.NOT_FOUND, "WORKSITE")


def test_the_deposit_of_a_server_is_one_version_per_commit_and_the_last_is_read(card):
    card.cards.deposit_set("1", "app", [], HANDLER, commit=COMMIT)
    card.cards.deposit_set("1", "app", [], HANDLER, commit="fedcba9876543210", path="/x")
    shelf = next(t for g in card.cards.get("1").groups for t in g.types if t.type == "app")
    assert len(shelf.versions) == 2
    last = card.cards.server("1", "app")
    assert (last.commit, last.path) == ("fedcba9876543210", "/x")


def test_the_drift_of_the_worktree_from_the_deposit_is_read_in_every_state_and_none_without_a_worktree(card, tmp_path):
    import subprocess

    assert card.cards.server("1", "app").drift is None  # nothing deposited, no worktree
    folder = worktree(card, tmp_path, "web")
    root = str(__import__("pathlib").Path(folder).parent)

    def git(*a):
        return subprocess.run(
            ["git", "-C", root, "-c", "user.name=t", "-c", "user.email=t@e.org", "-c", "commit.gpgsign=false", *a],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    git("init", "-q", "-b", "main")
    (__import__("pathlib").Path(folder) / "index.html").write_text("hi")
    git("add", "-A")
    git("commit", "-q", "-m", "one")
    deposited = git("rev-parse", "HEAD")
    card.cards.deposit_set("1", "app", [], HANDLER, commit=deposited)
    off = card.cards.server("1", "app")
    assert off.state == "off" and off.drift is not None
    assert (off.drift.gap, off.drift.ahead, off.drift.modified, off.drift.deposited) == ("at", 0, 0, deposited[:7])
    assert off.drift.head == git("rev-parse", "--short", "HEAD")
    git("commit", "-q", "--allow-empty", "-m", "two")
    card.cards.serve("1", "app")
    up = waits(card)
    assert up.state == "up" and up.drift is not None and (up.drift.gap, up.drift.ahead) == ("ahead", 1)
    card.cards.stop_server("1", "app")
