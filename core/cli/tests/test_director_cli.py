"""The Directors' logins in the CLI (ADR 0027, 0107): `debussy start` makes the key and says how to open the console (a link that founds the
first login, on a local hub), `debussy director invite`, `revoke` and `list` manage the logins, on the hub's terminal only."""

import pytest
from typer.testing import CliRunner

from debussy.kernel.instance import debussy_version
from debussy.kernel.settings import Settings
from debussy_cli import app as debussy
from debussy_cli import wiring

PASSWORD = "un mot de passe assez long"


def directors(tmp_path):
    return Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path / "runtime")}).directors


def test_start_makes_the_director_s_key_and_prints_the_console_s_door_without_it(tmp_path, start_cmd, FakeStack):
    r = start_cmd(FakeStack())
    assert (tmp_path / "runtime" / "director.key").read_text().strip()  # the gateway asks it, the console signs in with it
    assert "open      http://127.0.0.1:3150/login\n" in r.output and "login#" not in r.output  # a login exists: the key is in no link
    assert "logins    directeur  (to invite or reset one: debussy director invite <login>)" in r.output
    block = r.output.split("debussy is up")[1]
    assert f"version   debussy {debussy_version()} (dev)\n" in block and "checkout" not in block  # a dev run says dev, never a path


def test_the_block_says_no_login_yet(tmp_path):
    from debussy_cli import preflight, stack

    settings = Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path / "runtime")})
    assert settings.directors.asks() == "found"
    block = preflight.door(settings, stack.Site.of(settings), console=True)
    line = next(x for x in block.splitlines() if x.strip().startswith("logins"))
    assert "-  (to invite or reset one" in line


def test_with_no_console_the_one_address_is_the_gateway_s(start_cmd, FakeStack):
    alone = start_cmd(FakeStack(), "--no-console").output
    assert "open      http://127.0.0.1:3151\n" in alone and "login#" not in alone


@pytest.fixture
def director(monkeypatch, tmp_path):
    """`debussy director ...`, its state in `tmp_path/runtime`; `tty`: a person is at the hub's terminal."""

    def invoke(*args: str, tty: bool = True):
        monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path / "runtime")}))
        monkeypatch.setattr(wiring, "interactive", lambda: tty)
        return CliRunner().invoke(debussy.app, ["director", *args])

    return invoke


def test_invite_prints_a_link_that_serves_once(tmp_path, director):
    r = director("invite", "bob", "--name", "Bob")
    assert r.exit_code == 0, r.output
    secret = r.stdout.strip().partition("/welcome#")[2]
    assert r.stdout.strip() == f"http://127.0.0.1:3150/welcome#{secret}" and secret
    d = directors(tmp_path)
    assert d.reads(d.welcome(secret, PASSWORD)) == "bob"
    assert director("invite", "bob").exit_code == 0  # the same verb resets
    assert directors(tmp_path).logins()[0].state == "invited"


def test_invite_prints_its_link_at_the_address_the_hub_listens_on(director):
    r = director("invite", "bob", "--listen", "192.168.1.20")  # as `debussy start --listen` says it
    assert r.exit_code == 0, r.output
    assert r.stdout.strip().startswith("http://192.168.1.20:3150/welcome#")


def test_invite_and_revoke_are_refused_without_a_terminal(tmp_path, director):
    for args in (("invite", "bob"), ("revoke", "bob")):
        r = director(*args, tty=False)
        assert r.exit_code == 3 and "NOT_A_TERMINAL" in r.output, args
    assert directors(tmp_path).logins() == []


def test_a_login_that_will_not_do_is_refused(director):
    assert director("invite", "Bob").exit_code == 2


def test_revoke_closes_the_login_and_an_unknown_one_exits_1(tmp_path, director):
    directors(tmp_path).found("jc", "JC", PASSWORD)
    assert director("revoke", "jc").exit_code == 0
    assert [x.state for x in directors(tmp_path).logins()] == ["revoked"]
    assert director("revoke", "inconnu").exit_code == 1
    assert director("invite", "jc").exit_code == 3  # never given again


def test_list_prints_no_secret(tmp_path, director):
    d = directors(tmp_path)
    d.found("jc", "Jean-Claude", PASSWORD)
    secret = d.invite("bob", "Bob")
    r = director("list", tty=False)
    assert r.exit_code == 0 and "jc" in r.output and "active" in r.output and "Bob" in r.output and "invited" in r.output
    assert secret not in r.output and PASSWORD not in r.output and "scrypt" not in r.output


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


def test_the_director_sets_then_removes_a_login_s_image(tmp_path, director):
    directors(tmp_path).found("jc", "JC", PASSWORD)
    image = tmp_path / "moi.PNG"
    image.write_bytes(PNG)
    r = director("avatar", "--login", "jc", "--file", str(image))
    assert r.exit_code == 0 and "the image of jc is set: moi.PNG" in r.output
    assert directors(tmp_path).avatar("jc") == (PNG, "image/png")
    r = director("avatar", "--login", "jc", "--clear")
    assert r.exit_code == 0 and directors(tmp_path).avatar("jc") is None


def test_an_image_that_does_not_read_or_will_not_do_is_refused(tmp_path, director):
    directors(tmp_path).found("jc", "JC", PASSWORD)
    assert director("avatar", "--login", "jc", "--file", str(tmp_path / "absent.png")).exit_code == 1
    text = tmp_path / "note.txt"
    text.write_text("pas une image")
    r = director("avatar", "--login", "jc", "--file", str(text))
    assert r.exit_code == 2 and "AVATAR" in r.output and directors(tmp_path).avatar("jc") is None
    assert director("avatar", "--login", "inconnu", "--clear").exit_code == 1


def test_the_image_asks_a_file_or_clear_and_not_both(tmp_path, director):
    assert director("avatar", "--login", "jc").exit_code == 2
    assert director("avatar", "--login", "jc", "--file", str(tmp_path / "a.png"), "--clear").exit_code == 2
