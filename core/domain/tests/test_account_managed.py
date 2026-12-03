"""The Anthropic API key account, the third port of the account brick (card 334, T3, ADR 0115): the key `ANTHROPIC_API_KEY` in
`<managed_dir>/.env`, written by the login, taken out by the logout, tried by `GET /v1/models` (free, the key in the header alone).
Anthropic is played by a server of this file; no real key is ever used. No meter: nothing of it shows in the quota."""

import json
import stat
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from debussy.account import wire
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings

KEY = "sk-ant-good-1234abcd"
BAD = "sk-ant-bad-9999wxyz"


class Anthropic:
    def __init__(self) -> None:
        fake = self
        self.calls: list[tuple[str, str, str]] = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                key = self.headers.get("x-api-key", "")
                fake.calls.append((self.path, key, self.headers.get("anthropic-version", "")))
                ok = key == KEY
                self.send_response(200 if ok else 401)
                self.end_headers()
                self.wfile.write(json.dumps({"data": []} if ok else {"error": {"message": f"invalid x-api-key {key}"}}).encode())

            def log_message(self, *args: object) -> None:
                return None

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"


@pytest.fixture
def anthropic():
    fake = Anthropic()
    yield fake
    fake.server.shutdown()
    fake.server.server_close()


@pytest.fixture
def accounts(world, tmp_path, anthropic):
    settings = Settings(home=None, runtime=tmp_path / "bare", env={"DEBUSSY_ANTHROPIC_API": anthropic.url})
    return wire(world.ledger, settings, world.sessions), settings.managed_dir


def kind(e: pytest.ExceptionInfo[DomainError]) -> tuple[Kind, str]:
    return e.value.kind, e.value.code


def test_the_instance_s_folder_is_its_own_and_ignored_by_git(tmp_path):
    assert Settings(home=None, runtime=tmp_path / "r", env={}).managed_dir == tmp_path / "r" / ".managed-instance"
    named = Settings(home=None, runtime=tmp_path / "r", env={"DEBUSSY_MANAGED_DIR": "/elsewhere"})
    assert str(named.managed_dir) == "/elsewhere"


def test_without_a_key_it_is_logged_out_and_the_check_does_not_ask_anthropic(accounts, anthropic):
    acc, _ = accounts
    a = acc.show("managed")
    assert (a.harness, a.logged_in, a.hint) == ("managed", False, "")
    c = acc.check("managed")
    assert not c.ok and "clé Anthropic" in c.why and anthropic.calls == []


@pytest.mark.proves("334:C8")
def test_the_full_way_in_and_out_keeps_the_key_in_the_file_alone(accounts, anthropic):
    acc, folder = accounts
    acc.login(harness="managed")
    folder.mkdir(parents=True)
    (folder / ".env").write_text("OTHER=1\n")
    a = acc.code(f"  {KEY} \n", harness="managed")
    assert (a.logged_in, a.method, a.hint, a.source, a.login) == (True, "api_key", "abcd", ".env", None)
    assert stat.S_IMODE((folder / ".env").stat().st_mode) == 0o600
    assert (folder / ".env").read_text() == f"OTHER=1\nANTHROPIC_API_KEY={KEY}\n"
    assert KEY not in repr(a) and KEY not in repr(acc.check("managed"))
    assert anthropic.calls[-1][0] == "/v1/models" and anthropic.calls[-1][1] == KEY and anthropic.calls[-1][2]
    out = acc.logout(harness="managed")
    assert not out.logged_in and (folder / ".env").read_text() == "OTHER=1\n"


@pytest.mark.proves("334:C8")
def test_a_refused_key_is_taken_out_and_is_said_nowhere(accounts):
    acc, folder = accounts
    acc.login(harness="managed")
    with pytest.raises(DomainError) as e:
        acc.code(BAD, harness="managed")
    assert kind(e) == (Kind.INVALID, "KEY_REFUSED") and BAD not in e.value.why
    assert not (folder / ".env").exists() or "ANTHROPIC_API_KEY" not in (folder / ".env").read_text()
    assert not acc.show("managed").logged_in


def test_a_key_that_cannot_be_a_line_of_a_file_is_invalid_without_being_written(accounts):
    acc, folder = accounts
    acc.login(harness="managed")
    with pytest.raises(DomainError) as e:
        acc.code("a\nB=2", harness="managed")
    assert kind(e) == (Kind.INVALID, "KEY") and not (folder / ".env").exists()


def test_a_key_that_stopped_working_fails_the_check_without_repeating_it(accounts):
    acc, folder = accounts
    folder.mkdir(parents=True)
    (folder / ".env").write_text(f"ANTHROPIC_API_KEY={BAD}\n")
    c = acc.check("managed")
    assert not c.ok and BAD not in c.why and c.account.logged_in


def test_anthropic_unreachable_is_not_found_and_the_key_is_taken_out(world, tmp_path):
    settings = Settings(home=None, runtime=tmp_path / "bare", env={"DEBUSSY_ANTHROPIC_API": "http://127.0.0.1:9"})
    acc = wire(world.ledger, settings, world.sessions)
    acc.login(harness="managed")
    with pytest.raises(DomainError) as e:
        acc.code(KEY, harness="managed")
    assert kind(e) == (Kind.NOT_FOUND, "MANAGED") and not acc.show("managed").logged_in


def test_the_account_has_no_quota_to_show(accounts):
    acc, _ = accounts
    with pytest.raises(DomainError):
        acc.quota(harness="managed")
