"""The settings every brick shares, the composition root, and the Session brick wired on its real adapters by `wire`."""

import hashlib
import sqlite3
import time
from pathlib import Path
from typing import cast

import pytest

from conftest import write_agent
from debussy import account, board, build, git, host, ids, instance, queue, session
from debussy.agent import AssignmentTell, Birth, Conversation
from debussy.card import Change, NewCard
from debussy.kernel import settings
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.director import Directors
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.queue import FakeExecutor, Queue
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import FakeAgent, Kit, Sessions, Start, Tell


def test_the_console_s_sources_are_the_checkout_s_or_the_runtime_s():
    assert settings.console_dir(Path("/h"), Path("/r")) == Path("/h/core/console")
    assert settings.console_dir(None, Path("/r")) == Path("/r/console")


def test_defaults_derive_from_the_home():
    s = Settings.from_env({"DEBUSSY_HOME": "/h"})
    assert (s.home, s.runtime, s.ledger, s.logs) == (
        Path("/h"),
        Path("/h/runtime"),
        Path("/h/runtime/debussy.sqlite"),
        Path("/h/runtime/logs"),
    )
    assert Settings.from_env({"DEBUSSY_HOME": "/h", "DEBUSSY_RUNTIME": "/r"}).runtime == Path("/r")


def test_home_defaults_to_the_repository_root():
    home = Settings.from_env({}).home
    assert home is not None and (home / "core" / "pyproject.toml").is_file()


def test_the_settings_carry_the_environment_for_the_bricks_to_read():
    assert Settings.from_env({"DEBUSSY_HOME": "/h", "DEBUSSY_CAP": "9"}).env["DEBUSSY_CAP"] == "9"


def test_pause_is_a_file_in_the_state(tmp_path):
    s = Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path)})
    assert not s.paused()
    (tmp_path / "PAUSE").write_text("")
    assert s.paused()


def test_the_directors_logins_are_in_the_state(tmp_path):
    assert Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path)}).directors.runtime == tmp_path and isinstance(
        Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path)}).directors, Directors
    )


def test_installed_without_a_checkout_debussy_has_no_home_and_needs_an_instance(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "checkout", lambda start=None: None)
    (tmp_path / "acme").mkdir()
    (tmp_path / "acme" / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "M"\nversion = "0.1.0"\n')
    s = Settings.from_env({"XDG_STATE_HOME": "/st"}, cwd=tmp_path / "acme")
    assert (s.home, s.runtime) == (None, Path("/st/debussy/acme"))
    with pytest.raises(DomainError) as e:
        Settings.from_env({}, cwd=tmp_path)
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "NO_INSTANCE") and str(tmp_path) in str(e.value)
    assert Settings.from_env({"DEBUSSY_RUNTIME": "/r"}, cwd=tmp_path).runtime == Path("/r")


def test_wire_reads_the_brick_variables_and_the_pause_flag(tmp_path):
    env = {"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude", "DEBUSSY_CAP": "2", "DEBUSSY_MODEL": "opus"}
    sessions = session.wire(open_ledger(":memory:"), Settings.from_env(env))
    assert sessions.list().capacity.cap == 2 and not sessions.list().capacity.paused
    sessions.tell(Tell(name="alpha", text="x", start=Start(cwd=str(tmp_path))))
    assert sessions.get("alpha").session.model == "opus"
    (tmp_path / "runtime" / "PAUSE").write_text("")
    assert sessions.list().capacity.paused


def test_build_opens_the_one_ledger_and_wires_every_brick(tmp_path):
    d = build.build(Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude"}))
    swept = d.sweep()
    assert (tmp_path / "runtime" / "debussy.sqlite").exists()
    assert (swept["sessions"], swept["boards"]) == (session.Swept(), board.Synced())
    assert swept["host"] != host.Sampled()
    assert swept["quota"] == account.QuotaSampled()


def test_a_pass_with_nothing_to_do_writes_nothing_so_the_ledgers_mark_stays(tmp_path):
    # The console reads the ledger again when its mark moves (ADR 0087): a pass that rewrote a row as it was would wake every console
    # open, every 2 s, at rest.
    d = build.build(Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude"}))
    d.sweep()  # the first keeps what it found: its cursor, the machine's sample of the slot
    before = d.mark(True)
    if d.sweep()["host"] == host.Sampled():  # the same slot of 5 minutes: the machine sampled nothing new
        assert d.mark(True) == before


def test_the_mark_moves_with_a_file_the_consoles_shell_reads_and_a_pass_with_nothing_to_do_leaves_it(tmp_path):
    # ADR 0087, amended: the gateway watches `Debussy.mark`, the ledger's and the instance's files the console's shell reads (its upkeep,
    # its draft, its boards' list), which it then reads again when the mark moves rather than every 2 s; a pass that rewrote a board's
    # file as it was would wake them all, at rest.
    folder = tmp_path / "acme"
    (folder / "boards").mkdir(parents=True)
    (folder / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n')
    (folder / "boards" / "k7m2qx.toml").write_text('[board]\nname = "Deux"\n[[states]]\nid = "todo"\n')
    env = {"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(tmp_path / "rt")}
    s = Settings.from_env({**env, "DEBUSSY_CLAUDE": "/nonexistent/claude"})
    build.init_ledger(s)
    d = build.build(s)
    d.sweep()  # the first adopts the board and keeps what it found
    before = d.mark(True)
    if d.sweep()["host"] == host.Sampled():  # the same slot of 5 minutes: the machine sampled nothing new
        assert d.mark(True) == before
    before = d.mark(True)
    (folder / "boards" / "brouillon.toml").write_text("")  # a file of the folder that is no board yet: `unloaded`
    assert d.mark(True) != before
    assert build.marking(lambda wait: None, lambda: "x")(False) is None  # the ledger's lock held: no mark yet, the stamp not read
    assert build.marking(lambda wait: "3.7", lambda: "ab12")(True) == "3.7.ab12"


def test_the_labels_of_the_kinds_of_post_the_board_and_the_instance_give_reach_the_agent_brick(tmp_path):
    d = _instance(tmp_path, "")
    shown = {p.function_name for place in d.assignments.agents().places for h in place.agents for p in h.posts}
    assert shown == {"Board Steward", "Instance Steward"}
    assert {*board.FUNCTIONS, *instance.FUNCTIONS} >= {"stage-steward", "task-steward"}
    assert all(board.FUNCTIONS.values()) and all(instance.FUNCTIONS.values())


def test_the_names_of_the_boards_reach_the_agent_brick_to_say_where_a_conversation_is_held(tmp_path):
    d = _instance(tmp_path, "")
    (tmp_path / "agents").mkdir()
    (tmp_path / "agents" / "dev.toml").write_text('instructions = "Tu codes."\n')
    d.assignments._ids.adopt(["dev"], "agent")
    at = Birth(role="dev", owner="board:a", title="Dev · a")
    d.assignments.tell(Conversation(agent="dev", text="bonjour", at=at), DIRECTOR)
    d.assignments.tell(Conversation(agent="dev", text="ailleurs", at=at.model_copy(update={"owner": "board:gone"})), DIRECTOR)
    assert d.assignments.agent("dev").places == {"board:a": "a"}


def test_a_missing_claude_ends_the_run_as_failed_not_lost(tmp_path):
    sessions = build.build(Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude"})).sessions
    t = sessions.tell(Tell(name="alpha", text="x", start=Start(cwd=str(tmp_path))))
    for _ in range(1000):
        sessions.sweep()
        if sessions.get("alpha").runs[0].status not in ("starting", "running"):
            break
        time.sleep(0.01)
    assert sessions.get("alpha").runs[0].status == "failed" and t.outcome == "started"


def test_init_ledger_creates_then_finds_it_up_to_date_and_keeps_its_sessions(tmp_path):
    s = Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude"})
    first = build.init_ledger(s)
    assert (first.what, first.version, first.path) == ("created", len(MIGRATIONS), s.ledger) and s.ledger.exists()
    build.build(s).sessions.tell(Tell(name="alpha", text="x", start=Start()))
    assert build.init_ledger(s).what == "up to date"
    assert [x.name for x in build.build(s).sessions.list().sessions] == ["alpha"]


def test_a_ledger_init_ledger_creates_adopts_the_boards_and_agents_the_instance_carries(tmp_path):
    folder = tmp_path / "acme"
    for kind in ("boards", "agents"):
        (folder / kind).mkdir(parents=True)
    (folder / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n')
    (folder / "boards" / "k7m2qx.toml").write_text(
        '[board]\nname = "Deux"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'
    )
    (folder / "agents" / "m2k7qx.toml").write_text('name = "Ravel"\n')
    s = Settings.from_env(
        {
            "DEBUSSY_HOME": str(tmp_path),
            "DEBUSSY_INSTANCE": str(folder),
            "DEBUSSY_RUNTIME": str(tmp_path / "rt"),
            "DEBUSSY_CLAUDE": "/nonexistent/claude",
        }
    )
    assert build.init_ledger(s).what == "created"  # `debussy start` on a new machine: the services open the ledger after it
    debussy = build.build(s)
    assert "k7m2qx" in debussy.boards.sync().registered
    assert debussy.assignments._templates.referents.refusal("m2k7qx") == ""


def test_a_ledger_behind_the_code_is_migrated_by_init_ledger_alone(tmp_path):
    s = Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude"})
    s.ledger.parent.mkdir(parents=True)
    Ledger(s.ledger, MIGRATIONS[:-1])  # the ledger of the Debussy the instance pins, one migration behind this code
    with pytest.raises(DomainError) as e:  # a command of this code (a branch's) only opens it: it refuses, and touches nothing
        build.build(s)
    assert e.value.code == "LEDGER_BEHIND" and Ledger(s.ledger, MIGRATIONS[:-1]).version == len(MIGRATIONS) - 1
    assert build.init_ledger(s).what == f"migrated v{len(MIGRATIONS) - 1} -> v{len(MIGRATIONS)}"  # `debussy start`, the instance down
    build.build(s)


def _before_ids(ledger: Ledger) -> None:
    ledger.db.execute(
        "INSERT INTO boards (id, name, definition, created_at, updated_at, requester_kind) "
        "VALUES ('old', 'Old', '{}', '2026-11-01T00:00:00Z', '2026-11-01T00:00:00Z', 'director')"
    )


def _keeps_a_correspondence(ledger: Ledger) -> None:
    ledger.db.execute("INSERT INTO ids (id, kind, at) VALUES ('k7m2qx', 'agent', '2026-11-01T00:00:00Z')")
    ledger.db.execute("INSERT INTO id_rekey (kind, old, new) VALUES ('agent', 'ravel', 'k7m2qx')")


@pytest.mark.parametrize(
    ("migrations", "fill"),
    [
        (MIGRATIONS[: MIGRATIONS.index(ids.SCHEMA_V2)], _before_ids),  # a ledger from before ids were emitted
        (MIGRATIONS, _keeps_a_correspondence),
        (MIGRATIONS[:-1], _keeps_a_correspondence),
    ],
    ids=["before-the-ids", "keeps-a-correspondence", "behind-and-keeps-one"],
)
def test_init_ledger_refuses_a_ledger_whose_files_never_got_their_ids_and_leaves_it_byte_for_byte(tmp_path, migrations, fill):
    s = Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude"})
    s.ledger.parent.mkdir(parents=True)
    ledger = Ledger(s.ledger, migrations)
    fill(ledger)
    ledger.db.close()

    def fingerprint() -> str:  # the ledger file, byte for byte (the read-only probe may leave an empty -wal and a -shm: no page of it)
        return hashlib.sha256(s.ledger.read_bytes()).hexdigest()

    before = fingerprint()
    with pytest.raises(DomainError) as e:
        build.init_ledger(s)
    assert (
        e.value.kind == "refused" and e.value.code == "LEDGER_BEFORE_IDS" and build.IDS_FROM in e.value.why and str(s.ledger) in e.value.why
    )
    assert fingerprint() == before


def test_an_instance_that_installs_its_debussy_has_its_ledger_migrated_by_that_one_alone(tmp_path):
    folder = tmp_path / "acme"
    (folder / ".venv").mkdir(parents=True)  # where the instance installs the Debussy it pins
    (folder / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n')
    s = Settings.from_env(
        {
            "DEBUSSY_HOME": str(tmp_path),
            "DEBUSSY_INSTANCE": str(folder),
            "DEBUSSY_RUNTIME": str(tmp_path / "rt"),
            "DEBUSSY_CLAUDE": "/nonexistent/claude",
        }
    )
    s.ledger.parent.mkdir(parents=True)
    Ledger(s.ledger, MIGRATIONS[:-1])
    with pytest.raises(DomainError) as e:  # this code (a checkout's) starts the instance: refused, the ledger as it was
        build.init_ledger(s)
    assert e.value.code == "LEDGER_NOT_ITS_DEBUSSY" and Ledger(s.ledger, MIGRATIONS[:-1]).version == len(MIGRATIONS) - 1
    build.its_own_debussy(s, folder / ".venv/lib/python3.12/site-packages/debussy/build.py")
    with pytest.raises(DomainError):
        build.its_own_debussy(s, tmp_path / "checkout/core/domain/debussy/build.py")
    packages = folder / ".venv/lib/python3.12/site-packages"  # `init --dev`: the instance installs a checkout by its path
    packages.mkdir(parents=True)
    (packages / "_editable_impl_debussy.pth").write_text(str((tmp_path / "checkout/core/domain").resolve()))
    build.its_own_debussy(s, tmp_path / "checkout/core/domain/debussy/build.py")  # that checkout is its own Debussy: it migrates
    with pytest.raises(DomainError):
        build.its_own_debussy(s, tmp_path / "another/core/domain/debussy/build.py")  # another checkout is still not


def test_a_ledger_up_to_date_is_opened_by_any_debussy_and_one_without_an_instance_migrated_by_any(tmp_path):
    folder = tmp_path / "acme"
    (folder / ".venv").mkdir(parents=True)
    (folder / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n')
    s = Settings.from_env(
        {
            "DEBUSSY_HOME": str(tmp_path),
            "DEBUSSY_INSTANCE": str(folder),
            "DEBUSSY_RUNTIME": str(tmp_path / "rt"),
            "DEBUSSY_CLAUDE": "/nonexistent/claude",
        }
    )
    assert build.init_ledger(s).what == "created" and build.init_ledger(s).what == "up to date"
    bare = Settings.from_env({"DEBUSSY_HOME": str(tmp_path / "bare"), "DEBUSSY_CLAUDE": "/nonexistent/claude"})
    build.its_own_debussy(bare, tmp_path / "checkout/core/domain/debussy/build.py")  # no instance: a dev's ledger


def test_ledger_says_what_a_migration_did():
    L = build.LedgerState
    assert (L(Path("l"), 3, 1).what, L(Path("l"), 3, 3).what, L(Path("l"), 3, 0).what) == ("migrated v1 -> v3", "up to date", "created")


def test_every_brick_lives_in_the_one_ledger():
    ledger = open_ledger(":memory:")
    tables = {r[0] for r in ledger.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"sessions", "runs", "events", "messages", "debussy_engine"} <= tables


def _instance(folder: Path, priority: str) -> build.Debussy:
    (folder / "boards").mkdir(parents=True)
    (folder / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n' + priority)
    for id in ("a", "b"):
        (folder / "boards" / f"{id}.toml").write_text(
            f'[board]\nname = "{id}"\n[[states]]\nid = "build"\n[[states]]\nid = "landing"\n[[types]]\nid = "card"\nlabel = "Carte"\n'
        )
    env = {"DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(folder / "runtime"), "DEBUSSY_CLAUDE": "/nonexistent/claude"}
    d = build.build(Settings.from_env(env))
    d.boards._ids.adopt(["a", "b"], "board")
    d.boards.sync()
    return d


def _settled(tmp_path: Path) -> build.Debussy:
    """The instance built and its folder pass run until it acts no more: what follows is read within the 30 s of its last read."""
    d = _instance(tmp_path, "")
    for _ in range(3):
        d.boards.sync()
    return d


@pytest.mark.proves("653:C3")
def test_under_the_built_instance_a_board_s_file_written_is_adopted_by_the_next_pass(tmp_path):
    d = _settled(tmp_path)
    file = tmp_path / "boards" / "a.toml"
    file.write_text(file.read_text().replace('name = "a"', 'name = "Après"'))
    assert d.boards.sync().adopted == ["a"]


@pytest.mark.proves("653:C4")
def test_under_the_built_instance_a_board_refused_for_want_of_an_agent_is_registered_by_the_pass_that_follows_its_file(tmp_path):
    d = _settled(tmp_path)
    d.boards._ids.adopt(["c"], "board")
    (tmp_path / "boards" / "c.toml").write_text('[board]\nname = "c"\nsteward = "m2k7qx"\n[[states]]\nid = "todo"\n')
    assert "c" not in d.boards.sync().registered
    d.boards.sync()
    write_agent(tmp_path / "agents", "m2k7qx", 'name = "Ravel"\n')
    assert "c" in d.boards.sync().registered


def test_without_a_priority_the_instance_orders_nothing(tmp_path):
    assert _instance(tmp_path, "").ranking() is None


def test_what_waits_is_ranked_by_the_function_of_its_agent_then_by_the_board_and_the_state_of_its_card(tmp_path):
    d = _instance(tmp_path, '[priority]\nposts = ["board-steward"]\nboards = ["b", "a"]\nstates = ["landing", "build"]\n')
    rank = d.ranking()
    assert rank is not None
    a = d.cards.create(NewCard(title="x", board="a")).id
    b = d.cards.create(NewCard(title="y", board="b")).id
    d.cards.set(str(b), Change.to_state("landing"))
    on = {card: d.assignments.birth(f"agent-{card}", Birth(role="card-handler", owner=f"card:{card}")).key for card in (a, b)}
    assert rank("board:a", "board-steward") == (0, 1, 2)
    assert rank(on[b], "card-handler") == (1, 0, 0)
    assert rank(on[a], "card-handler") == (1, 1, 1)
    assert rank("director", "x") == (1, 2, 2)


def test_a_session_is_ranked_by_the_kind_of_post_the_agent_that_plays_it_holds_read_once_a_pass(tmp_path):
    d = _instance(tmp_path, '[priority]\nposts = ["instance-steward", "board-steward"]\n')
    reads = 0
    kinds = d.assignments.kinds

    def counted() -> dict[str, str]:
        nonlocal reads
        reads += 1
        return kinds()

    object.__setattr__(d.assignments, "kinds", counted)
    rank = d.ranking()
    assert rank is not None and reads == 0
    assert rank("board:a", "instance-steward") == (0, 0, 0)
    assert rank("board:a", "board-steward") == (1, 0, 0)
    assert rank("board:a", "ravel") == (2, 0, 0)
    assert reads == 1
    assert d.ranking() is not None and reads == 1


def test_a_priority_that_names_no_kind_of_post_reads_no_post(tmp_path):
    d = _instance(tmp_path, '[priority]\nboards = ["b"]\n')
    object.__setattr__(d.assignments, "kinds", lambda: pytest.fail("the posts were read"))
    rank = d.ranking()
    assert rank is not None and rank("board:b", "board-steward") == (0, 0, 0)


def test_a_card_s_place_is_ranked_from_the_light_read_never_from_its_page(tmp_path):
    d = _instance(tmp_path, '[priority]\nboards = ["b"]\n')
    object.__setattr__(d.cards, "get", lambda key: pytest.fail("the card's page was read"))
    rank = d.ranking()
    assert rank is not None and rank("card:99", "handler") == rank("director", "handler")


def test_a_boards_routine_asks_the_quota_of_the_account_brick_the_composition_root_wires_in(tmp_path):
    s = Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude"})
    d = build.build(s)
    text = '[board]\nname = "B"\n[[types]]\nid = "w"\n[[states]]\nid = "todo"\n[[routines]]\nid = "r"\nevery = "1h"\ntitle = "T"\n[routines.when]\nquota = "ok"\n'
    with sqlite3.connect(s.ledger) as db:
        db.execute("INSERT INTO boards VALUES ('b', 'B', ?, 't', 't', 'director', '')", (text,))
    assert d.boards.sweep().opened == [1]
    assert d.cards.get("1").card.routine == "r"


def test_an_agent_s_page_shows_the_posts_the_boards_and_the_instance_give_it(tmp_path):
    d = _instance(tmp_path, "")
    held = [(p.scope, p.function) for p in d.assignments.agent("board-steward").posts]
    assert held == [("board:a", "board-steward"), ("board:b", "board-steward")]
    assert [(p.scope, p.function) for p in d.assignments.agent("instance-steward").posts] == [("instance:acme", "instance-steward")]


def test_a_request_of_the_instance_wakes_its_steward_and_one_of_a_board_its_own(tmp_path):
    d = _instance(tmp_path, "")
    d.boards.sync()
    post = {d.boards.addressee(b.id): b.id for b in d.boards.list().boards}
    one = d.cards.create(NewCard(title="Une requête", board=post[("instance", "")])).id
    two = d.cards.create(NewCard(title="Une autre", board=post[("steward", "a")])).id
    d.cards.sweep()
    d.cards.sweep()
    told = [(s.name, m.body) for s in d.sessions.list().sessions for m in d.sessions.get(s.name).messages if "t'attend" in m.body]
    assert len(told) == 2
    assert any(f"La requête {one}" in body and name != "steward-a" for name, body in told)
    assert any(f"La requête {two}" in body and name == "steward-a" for name, body in told)


def _acme(tmp_path: Path, local: str | None = None, toml_extra: str = "") -> Path:
    folder = tmp_path / "acme"
    folder.mkdir()
    (folder / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "A"\nversion = "0.1.0"\n' + toml_extra)
    if local is not None:
        (folder / ".env.local").write_text(local)
    return folder


def test_env_local_gives_this_machine_s_settings_under_the_shell(tmp_path):
    folder = _acme(tmp_path, "# a comment\nDEBUSSY_GATEWAY_PORT=4001\nexport DEBUSSY_CONSOLE_PORT = '4000'\nDEBUSSY_CAP=9\nnot a line\n")
    env = Settings.from_env({"DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(tmp_path / "r")}).env
    assert (env["DEBUSSY_GATEWAY_PORT"], env["DEBUSSY_CONSOLE_PORT"]) == ("4001", "4000")
    assert "DEBUSSY_CAP" not in env
    shell = Settings.from_env({"DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(tmp_path / "r"), "DEBUSSY_GATEWAY_PORT": "5000"})
    assert shell.env["DEBUSSY_GATEWAY_PORT"] == "5000"


def test_without_env_local_the_instance_has_its_own_hidden_claude_folder(tmp_path):
    folder = _acme(tmp_path)
    s = Settings.from_env({"DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(tmp_path / "r")})
    assert s.claude_dir == folder / ".claude-instance"
    assert Settings.from_env({"DEBUSSY_HOME": "/h", "HOME": "/u"}, cwd=tmp_path).claude_dir == Path(
        "/h/runtime/.claude-instance"
    )  # bare: never ~/.claude


@pytest.mark.proves("333:C3")
def test_the_benches_are_in_the_runtime_with_or_without_an_instance(tmp_path):
    folder = _acme(tmp_path)
    s = Settings.from_env({"DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(tmp_path / "r")})
    assert s.benches == tmp_path / "r" / "benches"
    moved = Settings.from_env({"DEBUSSY_INSTANCE": str(folder), "XDG_STATE_HOME": str(tmp_path / "xdg"), "HOME": "/u"})
    assert moved.benches == tmp_path / "xdg" / "debussy" / "acme" / "benches"
    assert Settings.from_env({"DEBUSSY_HOME": "/h", "HOME": "/u"}, cwd=tmp_path).benches == Path("/h/runtime/benches")


def test_env_local_places_the_claude_folder_elsewhere(tmp_path):
    folder = _acme(tmp_path, "DEBUSSY_CLAUDE_DIR=.other\n")
    s = Settings.from_env({"DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(tmp_path / "r")})
    assert s.claude_dir == folder / ".other"
    far = Settings.from_env({"DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(tmp_path / "r"), "DEBUSSY_CLAUDE_DIR": "/elsewhere"})
    assert far.claude_dir == Path("/elsewhere")


def test_the_instance_says_which_claude_folder_it_runs_under(tmp_path):
    folder = _acme(tmp_path)
    s = Settings.from_env(
        {"DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(tmp_path / "r"), "DEBUSSY_CLAUDE": "/nonexistent/claude"}
    )
    build.init_ledger(s)
    assert build.build(s).instance.about().claude_dir == folder / ".claude-instance"


def test_no_agent_born_under_the_built_instance_may_take_a_decision(tmp_path):
    d = _instance(tmp_path, "")
    d.assignments._ids.adopt(["lead"], "agent")
    d.assignments.tell(AssignmentTell(name="lead-1", text="go", birth=Birth(role="lead", owner="ticket:1")), DIRECTOR)
    with sqlite3.connect(d.settings.ledger) as db:  # a generic agent, declared nowhere: what none runs is still added
        kit = Kit.model_validate_json(db.execute("SELECT kit FROM assignments WHERE name = 'lead-1'").fetchone()[0])
        args = db.execute("SELECT args FROM assignments WHERE name = 'lead-1'").fetchone()[0]
    assert kit.denied == ("Bash(debussy card decide *)",) and args == ""


def test_a_read_only_birth_under_the_built_instance_reads_bash_as_what_the_module_git_reads(tmp_path):
    d = _instance(tmp_path, "")
    (tmp_path / "agents").mkdir()
    (tmp_path / "agents" / "dev.toml").write_text('allowed_tools = ["Read", "Write", "Bash"]\n')
    d.assignments._ids.adopt(["dev"], "agent")
    d.assignments.tell(AssignmentTell(name="talk-1", text="go", birth=Birth(role="dev", owner="board:a", read_only=True)), DIRECTOR)
    with sqlite3.connect(d.settings.ledger) as db:
        kit = Kit.model_validate_json(db.execute("SELECT kit FROM assignments WHERE name = 'talk-1'").fetchone()[0])
    assert kit.tools == ("Read", *git.READS) and "Bash(git log *)" in git.READS
    assert kit.denied == ("Bash(debussy card decide *)", "Write", "Edit", "NotebookEdit", "Agent")


def test_the_end_of_a_detached_job_wakes_the_session_that_owns_it_once(tmp_path, monkeypatch):
    agent, executor = FakeAgent(), FakeExecutor()  # nothing runs for real: the test plays each end and each pass, so no clock decides it
    monkeypatch.setattr(
        session,
        "wire",
        lambda ledger, s, terms=None, labels=None, pace=lambda runner: "", runners=None: Sessions(
            ledger, agent, media=s.runtime / "media" / "sessions", terms=terms, labels=labels, pace=pace, runners=runners
        ),
    )
    monkeypatch.setattr(
        queue,
        "wire",
        lambda ledger, s, *, pressure=None, terms_for=lambda owner: queue.Terms(), named_for=lambda owner: queue.Named(owner): Queue(
            ledger,
            executor,
            env=s.env,
            paused=s.paused,
            terms_for=terms_for,  # the machine's load is not read: it would hold a job
            named_for=named_for,
        ),
    )
    d = build.build(Settings.from_env({"DEBUSSY_HOME": str(tmp_path)}))
    first = d.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd=str(tmp_path))))
    agent.finish(first.run)
    d.sweep()
    owner = d.sessions.get("alpha").session.id
    executor.stay = True
    job = d.queue.submit(["true"], str(tmp_path), Caller("session", owner), detached=True)

    def told() -> list[str]:
        return [m.body for m in d.sessions.get("alpha").messages if f"Ton job {job.id}" in m.body]

    d.sweep()
    assert told() == []
    assert d.queue.get(job.id).state == "running"
    executor.finish(job.id, 0)
    d.sweep()
    assert len(told()) == 1 and "code 0" in told()[0] and f"debussy run output --id {job.id}" in told()[0]
    d.sweep()
    assert len(told()) == 1


def test_the_end_of_a_detached_job_of_the_director_is_marked_told_with_no_message(tmp_path):
    d = build.build(Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude"}))
    job = d.queue.submit(["true"], str(tmp_path), DIRECTOR, detached=True)
    db = sqlite3.connect(tmp_path / "runtime" / "debussy.sqlite")
    for _ in range(1000):
        d.sweep()
        if db.execute("SELECT told_at FROM jobs WHERE id = ?", (job.id,)).fetchone()[0]:
            break
        time.sleep(0.01)
    db.close()
    assert d.sessions.list().sessions == []


def test_a_delegation_is_bounded_by_the_team_of_the_board_its_root_owner_leads_to_and_by_no_other_owner(tmp_path):
    d = _instance(tmp_path, "")
    (tmp_path / "agents").mkdir()
    (tmp_path / "agents" / "cage.toml").write_text("")
    d.assignments._ids.adopt(["cage"], "agent")
    d.boards.edit(
        "a",
        '[board]\nname = "a"\nrecruits = ["cage"]\n[[states]]\nid = "build"\n[[states]]\nid = "landing"\n[[types]]\nid = "card"\nlabel = "Carte"\n',
        DIRECTOR,
    )
    on_a, on_b = d.cards.create(NewCard(title="x", board="a")).id, d.cards.create(NewCard(title="y", board="b")).id
    team = build.delegation_team(d.cards, d.boards)
    assert team(f"card:{on_a}") == ["board-steward", "cage"] == team("board:a")
    assert team(f"card:{on_b}") is None and team("board:b") is None
    assert team("director") is None and team("hr") is None and team("card:999") is None and team("agent:x") is None


def test_the_members_of_an_owner_are_its_boards_whole_team_bounded_or_not(tmp_path):
    d = _instance(tmp_path, "")
    (tmp_path / "agents").mkdir()
    (tmp_path / "agents" / "cage.toml").write_text("")
    d.assignments._ids.adopt(["cage"], "agent")
    d.boards.edit(
        "a",
        '[board]\nname = "a"\nrecruits = ["cage"]\n[[states]]\nid = "build"\n[[states]]\nid = "landing"\n[[types]]\nid = "card"\nlabel = "Carte"\n',
        DIRECTOR,
    )
    on_a, on_b = d.cards.create(NewCard(title="x", board="a")).id, d.cards.create(NewCard(title="y", board="b")).id
    members = build.team_members(d.cards, d.boards)
    assert members(f"card:{on_a}") == ("board:a", ["board-steward", "cage"]) == members("board:a")
    assert members(f"card:{on_b}") == ("board:b", ["board-steward"]) == members("board:b")
    for none in ("director", "hr", "card:999", "board:zz", "agent:x"):
        assert members(none) is None


def test_without_env_local_the_instance_has_its_own_hidden_vibe_folder(tmp_path):
    folder = _acme(tmp_path)
    s = Settings.from_env({"DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(tmp_path / "r")})
    assert s.vibe_dir == folder / ".vibe-instance"
    assert Settings.from_env({"DEBUSSY_HOME": "/h", "HOME": "/u"}, cwd=tmp_path).vibe_dir == Path(
        "/h/runtime/.vibe-instance"
    )  # never ~/.vibe


def test_env_local_places_the_vibe_folder_and_names_its_executable(tmp_path):
    folder = _acme(tmp_path, "DEBUSSY_VIBE_DIR=.v\nDEBUSSY_VIBE=/opt/vibe\n")
    s = Settings.from_env({"DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(tmp_path / "r")})
    assert s.vibe_dir == folder / ".v" and s.env["DEBUSSY_VIBE"] == "/opt/vibe"
    far = Settings.from_env({"DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(tmp_path / "r"), "DEBUSSY_VIBE_DIR": "/elsewhere"})
    assert far.vibe_dir == Path("/elsewhere")


def test_the_instance_says_which_vibe_folder_it_runs_under(tmp_path):
    folder = _acme(tmp_path)
    s = Settings.from_env(
        {"DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(tmp_path / "r"), "DEBUSSY_CLAUDE": "/nonexistent/claude"}
    )
    build.init_ledger(s)
    assert build.build(s).instance.about().vibe_dir == folder / ".vibe-instance"


def test_the_pass_says_how_long_each_step_held_the_ledger(world):
    swept = world.debussy.sweep()
    steps = ("quota", "runners", "sessions", "assignments", "rewordings", "boards", "plan", "cards", "board", "host", "queue", "jobs")
    assert set(swept) == {*steps, "lock"}
    assert set(swept["lock"]) == set(steps) and all(m.taken >= 0 for m in swept["lock"].values())


def test_every_step_of_a_pass_says_how_long_it_took_of_the_ledger(tmp_path):
    from debussy.kernel.sqlite import LedgerTime

    d = build.build(Settings.from_env({"DEBUSSY_HOME": str(tmp_path)}))
    lock = cast(dict[str, LedgerTime], d.sweep()["lock"])
    assert lock and all(isinstance(t, LedgerTime) and t.elapsed >= t.held for t in lock.values())


def _two_boards_one_agent(folder: Path) -> build.Debussy:
    (folder / "boards").mkdir(parents=True)
    (folder / "guides").mkdir()
    (folder / "agents").mkdir()
    (folder / "agents" / "cage.toml").write_text('instructions = "Tu es cage."\n')
    (folder / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n')
    for id in ("alpha", "beta"):
        (folder / "guides" / f"{id}.md").write_text(f"# Guide du board {id}\n")
        (folder / "boards" / f"{id}.toml").write_text(
            f'[board]\nname = "{id}"\nguide = "guides/{id}.md"\nrecruits = ["cage"]\n[[states]]\nid = "build"\n'
            '[[states]]\nid = "landing"\n[[types]]\nid = "card"\nlabel = "Carte"\n'
        )
    env = {"DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(folder / "runtime"), "DEBUSSY_CLAUDE": "/nonexistent/claude"}
    d = build.build(Settings.from_env(env))
    d.boards._ids.adopt(["alpha", "beta"], "board")
    d.assignments._ids.adopt(["cage"], "agent")
    d.boards.sync()
    return d


@pytest.mark.proves("467:C1")
def test_a_card_s_handler_is_given_its_board_s_guide_and_not_another_s(tmp_path):
    d = _two_boards_one_agent(tmp_path)
    on_beta = d.cards.create(NewCard(title="x", board="beta")).id
    born = d.assignments.birth("cage-1", Birth(role="cage", owner=f"card:{on_beta}"))
    told = d.assignments.terms(born.key, "cage")
    assert told is not None and told.kit is not None
    assert told.kit.instructions == "Tu es cage.\n\n# Guide du board beta"
    assert "alpha" not in told.kit.instructions


@pytest.mark.proves("664:C3")
def test_a_lot_s_steward_and_a_card_s_handler_are_given_the_same_meaning(tmp_path):
    d = _two_boards_one_agent(tmp_path)
    file = tmp_path / "boards" / "beta.toml"
    file.write_text(file.read_text() + '[lots]\nmeaning = "Une version."\n')
    d.boards.sync()
    on_beta = d.cards.create(NewCard(title="x", board="beta")).id
    told = []
    for name, owner, thread in [("cage-1", f"card:{on_beta}", ""), ("lot-1", "board:beta", "lot:1.9.0")]:
        born = d.assignments.birth(name, Birth(role="cage", owner=owner, thread=thread))
        terms = d.assignments.terms(born.key, "cage")
        assert terms is not None and terms.kit is not None
        told.append(terms.kit.instructions)
    assert told[0] == told[1]
    assert told[0].endswith("## Ce qu'un lot veut dire sur ce board\n\nUne version.")


def test_the_guidance_of_the_director_is_empty(tmp_path):
    d = _two_boards_one_agent(tmp_path)
    assert build.board_guidance(d.cards, d.boards)("director", "cage") == ""
