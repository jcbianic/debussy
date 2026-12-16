"""The server of a card (ADR 0097): the Director launches, reads and stops a server on the card's worksite, for an artifact of the form
`server` whose deposit says "ready to look at, at this commit". Through `Cards.servers`, on an in-memory ledger, real short processes."""

import time

import pytest

from conftest import seen_of
from debussy.card import Change, Decide, NewCard
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.process import runs

HANDLER = Caller("session", "id-0001")
COMMIT = "0123456789abcdef"
BOARD = """
[board]
name = "Auto"

[[recipes]]
id = "apercu"
run = "python3 -m http.server {port} --bind 127.0.0.1"
cwd = "web"
ready = "3m"

[[recipes]]
id = "boom"
run = "python3 -c 'import sys; print(\\"boom\\"); sys.exit(3)'"

[[types]]
id = "work"

[[types.artifacts]]
id = "app"
label = "L'application"
form = "server"
recipe = "apercu"

[[types.artifacts]]
id = "broken"
label = "Le cassé"
form = "server"
recipe = "boom"

[[types.artifacts]]
id = "notes"
label = "Les notes"

[[types.decisions]]
id = "look"
label = "Verdict"
on = ["app"]
options = [{ id = "ok", label = "Validé", green = true }]

[[states]]
id = "framing"
label = "Cadrage"

[[states]]
id = "shown"
label = "Montrée"
when = { decision = "look" }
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
    while (s := w.cards.servers.read("1", "app")).state not in states and time.monotonic() < end:
        time.sleep(0.05)
    return s


def test_a_server_is_off_with_what_its_board_declares_before_anything_is_deposited(card):
    s = card.cards.servers.read("1", "app")
    assert (s.state, s.port, s.commit, s.path, s.cwd, s.within) == ("off", 0, "", "", "web", 60)
    assert s.run[-2:] == ["--bind", "127.0.0.1"] and "{port}" in s.run


def test_the_whole_cycle_deposit_serve_read_stop(card, tmp_path):
    worktree(card, tmp_path)
    card.cards.deposits.deposit("1", "app", [], HANDLER, commit=COMMIT, path="/panier")
    started = card.cards.servers.switch("1", "app", True)
    assert started.state == "starting" and started.port > 0 and (started.commit, started.path) == (COMMIT, "/panier")
    up = waits(card)
    assert up.state == "up" and up.port == started.port
    assert card.cards.servers.switch("1", "app", True).port == started.port  # never a second one
    stopped = card.cards.servers.switch("1", "app", False)
    assert (stopped.state, stopped.why) == ("off", "manual")
    assert card.cards.servers.read("1", "app").state == "off"


def test_a_server_that_fails_says_its_code_and_the_end_of_its_log(card, tmp_path):
    worktree(card, tmp_path, "")
    card.cards.deposits.deposit("1", "broken", [], HANDLER, commit=COMMIT)
    assert card.cards.servers.switch("1", "broken", True).state in ("starting", "failed")
    end = time.monotonic() + 8
    while (s := card.cards.servers.read("1", "broken")).state == "starting" and time.monotonic() < end:
        time.sleep(0.05)
    assert (s.state, s.why, s.code, s.tail) == ("failed", "exit", 3, ["boom"])


def test_only_the_director_launches_or_stops_a_server(card, tmp_path):
    worktree(card, tmp_path)
    card.cards.deposits.deposit("1", "app", [], HANDLER, commit=COMMIT)
    assert refusal(lambda: card.cards.servers.switch("1", "app", True, HANDLER)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert refusal(lambda: card.cards.servers.switch("1", "app", False, HANDLER)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert card.cards.servers.read("1", "app").state == "off"


def test_a_type_that_is_no_server_a_missing_deposit_or_a_missing_folder_are_refused(card, tmp_path):
    assert refusal(lambda: card.cards.servers.switch("1", "notes", True)) == (Kind.INVALID, "SERVER")
    assert refusal(lambda: card.cards.servers.switch("1", "app", True)) == (Kind.REFUSED, "NOT_DEPOSITED")
    card.cards.deposits.deposit("1", "app", [], HANDLER, commit=COMMIT)
    assert refusal(lambda: card.cards.servers.switch("1", "app", True)) == (Kind.NOT_FOUND, "SERVER_CWD")  # no `web` in the worktree
    assert card.cards.servers.read("1", "app").state == "off"


def test_a_server_of_a_card_at_a_runner_is_refused_and_says_where(card, tmp_path):
    worktree(card, tmp_path)
    card.cards.deposits.deposit("1", "app", [], HANDLER, commit=COMMIT)
    card.atelier["1"] = "A"
    with pytest.raises(DomainError) as e:
        card.cards.servers.switch("1", "app", True)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "AT_RUNNER") and "atelier A" in e.value.why
    assert card.cards.servers.read("1", "app").state == "off"
    assert card.cards.servers.switch("1", "app", False).state == "off"  # ending one is never refused


def test_with_no_worksite_there_is_no_server(world):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self"))
    world.cards.deposits.deposit("1", "app", [], HANDLER, commit=COMMIT)
    assert refusal(lambda: world.cards.servers.switch("1", "app", True)) == (Kind.NOT_FOUND, "WORKSITE")


def test_the_deposit_of_a_server_is_one_version_per_commit_and_the_last_is_read(card):
    card.cards.deposits.deposit("1", "app", [], HANDLER, commit=COMMIT)
    card.cards.deposits.deposit("1", "app", [], HANDLER, commit="fedcba9876543210", path="/x")
    shelf = next(t for g in card.cards.get("1").groups for t in g.types if t.type == "app")
    assert len(shelf.versions) == 2
    last = card.cards.servers.read("1", "app")
    assert (last.commit, last.path) == ("fedcba9876543210", "/x")


def test_the_drift_of_the_worktree_from_the_deposit_is_read_in_every_state_and_none_without_a_worktree(card, tmp_path):
    import subprocess

    assert card.cards.servers.read("1", "app").drift is None  # nothing deposited, no worktree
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
    card.cards.deposits.deposit("1", "app", [], HANDLER, commit=deposited)
    off = card.cards.servers.read("1", "app")
    assert off.state == "off" and off.drift is not None
    assert (off.drift.gap, off.drift.ahead, off.drift.modified, off.drift.deposited) == ("at", 0, 0, deposited[:7])
    assert off.drift.head == git("rev-parse", "--short", "HEAD")
    git("commit", "-q", "--allow-empty", "-m", "two")
    card.cards.servers.switch("1", "app", True)
    up = waits(card)
    assert up.state == "up" and up.drift is not None and (up.drift.gap, up.drift.ahead) == ("ahead", 1)
    card.cards.servers.switch("1", "app", False)


# --- T3: no process forgotten (ADR 0097)


def up(card, tmp_path):
    worktree(card, tmp_path)
    card.cards.deposits.deposit("1", "app", [], HANDLER, commit=COMMIT)
    card.cards.servers.switch("1", "app", True)
    assert waits(card).state == "up"
    return pid_of(tmp_path)


def pid_of(tmp_path) -> int:
    import json

    return int(json.loads((tmp_path / "cards" / "1" / "serve" / "app.json").read_text())["pid"])


def gone(pid: int) -> bool:
    """The group runs nothing: gone, or zombies an init has not reaped yet (`runs`)."""
    return not runs(pid)


def test_a_decision_on_the_card_stops_its_servers(card, tmp_path):
    pid = up(card, tmp_path)
    card.cards.write("1", Decide(seen=seen_of(card.cards, "1"), decision="look", option="ok"))
    s = card.cards.servers.read("1", "app")
    assert (s.state, s.why) == ("off", "verdict") and gone(pid)


def test_archiving_the_card_stops_its_servers(card, tmp_path):
    pid = up(card, tmp_path)
    card.cards.set("1", Change.archived())
    assert (card.cards.servers.read("1", "app").why, gone(pid)) == ("archive", True)


def test_purging_the_board_stops_the_servers_of_its_cards(card, tmp_path):
    pid = up(card, tmp_path)
    card.cards.purge("self")
    assert gone(pid) and not (tmp_path / "cards" / "1").exists()


def test_the_pass_hands_the_sweep_to_the_chantier_which_stops_a_server_past_its_end_of_life(card, tmp_path):
    import json

    pid = up(card, tmp_path)
    record = tmp_path / "cards" / "1" / "serve" / "app.json"
    old = json.loads(record.read_text())
    record.write_text(json.dumps({**old, "started": old["started"] - 7200}))
    card.cards.sweep()  # read from the disk: a read of the server would judge it too
    kept = json.loads(record.read_text())
    assert (kept["state"], kept["why"]) == ("off", "expired") and gone(pid)


def test_the_servers_that_live_name_their_cards(card, tmp_path):
    assert card.cards.servers.live().servers == []
    up(card, tmp_path)
    view = card.cards.servers.live()
    (one,) = view.servers
    assert (one.card, one.title, one.type, one.label, one.state) == (1, "Le tri", "app", "L'application", "up")
    assert one.until and one.started_at
    card.cards.servers.switch("1", "app", False)
    assert card.cards.servers.live().servers == []


def test_halting_stops_every_server_with_the_word_stop(card, tmp_path):
    pid = up(card, tmp_path)
    halted = card.cards.servers.halt()
    assert [(x.card, x.state, x.why) for x in halted.servers] == [(1, "off", "stop")] and gone(pid)
    assert card.cards.servers.read("1", "app").why == "stop"
    assert card.cards.servers.halt().servers == []


def test_a_third_server_in_the_instance_is_refused_and_the_refusal_names_the_two(card, tmp_path):
    up(card, tmp_path)
    for n in ("2", "3"):
        card.cards.create(NewCard(title=f"Autre {n}", board="self"))
        place = card.sites.open(n, [r.id for r in card.boards.repositories("self")])
        from pathlib import Path

        Path(place.works[0], "web").mkdir(parents=True, exist_ok=True)
        card.cards.deposits.deposit(n, "app", [], Caller("session", f"id-000{n}"), commit=COMMIT)
    card.cards.servers.switch("2", "app", True)
    kind, code = refusal(lambda: card.cards.servers.switch("3", "app", True))
    assert (kind, code) == (Kind.REFUSED, "SERVERS")
    assert card.cards.servers.read("3", "app").state == "off"


def test_the_server_of_a_recipe_is_launched_with_its_ready(card, tmp_path):
    worktree(card, tmp_path)
    card.cards.deposits.deposit("1", "app", [], HANDLER, commit=COMMIT, path="/")
    assert card.cards.servers.switch("1", "app", True).within == 180
    assert card.cards.servers.read("1", "app").within == 180
    card.cards.servers.switch("1", "app", False)
    card.cards.deposits.deposit("1", "broken", [], HANDLER, commit=COMMIT, path="/")
    assert card.cards.servers.switch("1", "broken", True).within == 60  # a flat server keeps the default
