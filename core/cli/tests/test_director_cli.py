"""The Director's door in the CLI (ADR 0027): `debussy start` makes the key and says how to open the console, `debussy director
password` sets the login, on a terminal only."""

import pytest
from typer.testing import CliRunner

from debussy.kernel.instance import debussy_version
from debussy.kernel.settings import Settings
from debussy_cli import app as debussy
from debussy_cli import wiring


def credentials(tmp_path):
    return Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path / "runtime")}).director


def test_start_makes_the_director_s_key_and_prints_the_console_s_door_without_it(tmp_path, start_cmd, FakeStack):
    r = start_cmd(FakeStack())
    assert (tmp_path / "runtime" / "director.key").read_text().strip()  # the gateway asks it, the console signs in with it
    assert "open      http://127.0.0.1:3150/login" in r.output and "login#" not in r.output  # the key is never in a link
    assert "login     the Director, directeur  (to change it: debussy director password --login <login>)" in r.output
    block = r.output.split("debussy is up")[1]
    assert f"version   debussy {debussy_version()} (dev)\n" in block and "checkout" not in block  # a dev run says dev, never a path


def test_the_block_says_how_to_set_the_password_when_there_is_no_login_yet(tmp_path):
    from debussy_cli import preflight, stack

    settings = Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path / "runtime")})
    assert settings.director.login() is None
    block = preflight.door(settings, stack.Site.of(settings), console=True)
    line = next(x for x in block.splitlines() if x.strip().startswith("login"))
    assert "-  (to set it: debussy director password --login <login>)" in line


def test_with_no_console_the_one_address_is_the_gateway_s(start_cmd, FakeStack):
    alone = start_cmd(FakeStack(), "--no-console").output
    assert "open      http://127.0.0.1:3151\n" in alone and "login#" not in alone


@pytest.fixture
def password(monkeypatch, tmp_path):
    """`debussy director password --login jc`, its state in `tmp_path/runtime`; `tty`: a person types it (`input`)."""

    def invoke(*extra: str, tty: bool = True, input: str = "", login: str = "jc"):
        monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path / "runtime")}))
        monkeypatch.setattr(wiring, "interactive", lambda: tty)
        return CliRunner().invoke(debussy.app, ["director", "password", "--login", login, *extra], input=input)

    return invoke


def test_the_director_sets_their_login_on_a_terminal_the_password_asked_twice_hidden(tmp_path, password):
    r = password(input="un mot de passe\nun mot de passe\n")
    assert r.exit_code == 0 and "the Director's login is set: jc" in r.output and "un mot de passe" not in r.output
    login = credentials(tmp_path).login()
    assert login is not None and login.opens("jc", "un mot de passe")
    assert password(input="un nouveau mot\nun nouveau mot\n").exit_code == 0  # set again: the former one opens nothing
    assert credentials(tmp_path).login().opens("jc", "un nouveau mot") and not credentials(tmp_path).login().opens("jc", "un mot de passe")


def test_the_director_s_password_is_never_passed_without_a_terminal(tmp_path, password):
    r = password(tty=False, input="un mot de passe\nun mot de passe\n")
    assert r.exit_code == 3 and "NOT_A_TERMINAL" in r.output
    assert credentials(tmp_path).login() is None


def test_a_password_too_short_is_refused(password):
    r = password(input="court\ncourt\n")
    assert r.exit_code == 2 and "LOGIN" in r.output


def test_the_login_is_an_identifier_and_the_name_is_what_is_shown(tmp_path, password):
    r = password("--name", "Jean-Claude", input="un mot de passe\nun mot de passe\n", login="alice")
    assert r.exit_code == 0 and "the Director's login is set: alice (Jean-Claude)" in r.output
    login = credentials(tmp_path).login()
    assert (login.login, login.name) == ("alice", "Jean-Claude") and login.opens("alice", "un mot de passe")


def test_a_login_that_is_not_an_identifier_is_refused_with_exit_2(tmp_path, password):
    r = password(input="un mot de passe\nun mot de passe\n", login="Alice")
    assert r.exit_code == 2 and "LOGIN" in r.output and credentials(tmp_path).login() is None


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


@pytest.fixture
def avatar(monkeypatch, tmp_path):
    """`debussy director avatar ...`, its state in `tmp_path/runtime`."""

    def invoke(*args: str):
        monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path / "runtime")}))
        return CliRunner().invoke(debussy.app, ["director", "avatar", *args])

    return invoke


def test_the_director_sets_then_removes_their_image(tmp_path, avatar):
    image = tmp_path / "moi.PNG"
    image.write_bytes(PNG)
    r = avatar("--file", str(image))
    assert r.exit_code == 0 and "the Director's image is set: moi.PNG" in r.output
    assert credentials(tmp_path).avatar() == (PNG, "image/png")
    r = avatar("--clear")
    assert r.exit_code == 0 and credentials(tmp_path).avatar() is None


def test_an_image_that_does_not_read_or_will_not_do_is_refused(tmp_path, avatar):
    assert avatar("--file", str(tmp_path / "absent.png")).exit_code == 1
    text = tmp_path / "note.txt"
    text.write_text("pas une image")
    r = avatar("--file", str(text))
    assert r.exit_code == 2 and "AVATAR" in r.output and credentials(tmp_path).avatar() is None


def test_the_image_asks_a_file_or_clear_and_not_both(tmp_path, avatar):
    assert avatar().exit_code == 2
    assert avatar("--file", str(tmp_path / "a.png"), "--clear").exit_code == 2
