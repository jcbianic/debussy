"""What this machine already has, found and used (card 463, T4): Claude Code logged in outside the instance, a Mistral key in `~/.vibe/.env`
or `MISTRAL_API_KEY`. `found` reads it on demand and keeps nothing, and says no key but its last four characters; `adopt` is the act:
Claude opens its own sign-in (no credential is ever copied), Vibe's key is copied into the instance's `.env`, then tried like a pasted one."""

import json
import stat

import pytest

from conftest import LOGGED_IN
from debussy.account.vibe import Vibe
from debussy.kernel.errors import DomainError, Kind

KEY = "sk-good-1234abcd"
BAD = "sk-bad-9999wxyz"
OUT = {"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty"}


@pytest.fixture
def fresh(world, tmp_path):
    return world._accounts(tmp_path / "claude", added=False)


def machine_key(world, key=KEY, plan=None):
    folder = world.machine_home / ".vibe"
    folder.mkdir(parents=True)
    (folder / ".env").write_text(f"OTHER=1\nMISTRAL_API_KEY={key}\n")
    if plan:
        import hashlib

        entry = {"format": 3, "stored_at_timestamp": 1, "payload": {"plan_type": plan}}
        (folder / "whoami_cache.json").write_text(json.dumps({hashlib.sha256(key.encode()).hexdigest()[:32]: entry}))


@pytest.mark.proves("463:C13")
def test_claude_is_found_from_the_machine_not_the_instance(world, fresh):
    world.claude(account=OUT, machine=LOGGED_IN)
    assert not fresh.show("claude").logged_in
    found = fresh.found("claude")
    assert found.logged_in and found.email == LOGGED_IN["email"]
    world.claude(machine=OUT)
    assert not fresh.found("claude").logged_in


@pytest.mark.proves("463:C13")
def test_adopting_claude_ends_by_itself_connects_adds_and_forgets_the_failure(world, fresh):
    world.claude(account=OUT, machine=LOGGED_IN, next=LOGGED_IN, probe_fails=True)
    fresh.add("claude")
    fresh.probe(force=True)
    assert fresh.quota().problem != ""  # a failure kept while logged out: only the connection may forget it
    world.claude(by_itself=True)
    fresh.adopt(harness="claude")
    for _ in range(500):  # the browser of the machine finishes the sign-in on its own
        account = fresh.show("claude")
        if account.logged_in and not account.login:  # the credential is written before `auth login` ends: only its end connects
            break
        import time

        time.sleep(0.01)
    assert account.logged_in and not account.login
    assert [p.harness for p in fresh.providers() if p.added] == ["claude"]
    assert fresh.quota().problem == ""


@pytest.mark.proves("463:C13")
def test_vibe_is_found_by_its_hint_source_and_plan_never_its_key(world, fresh):
    machine_key(world, plan="chat")
    found = fresh.found("vibe")
    assert (found.logged_in, found.hint, found.source, found.plan) == (True, "abcd", "~/.vibe/.env", "chat")
    assert KEY not in found.model_dump_json()
    assert not fresh.show("vibe").logged_in


@pytest.mark.proves("463:C13")
def test_vibe_is_found_in_the_environment_when_the_file_has_nothing(tmp_path):
    vibe = Vibe("vibe", tmp_path / "instance", home=tmp_path / "home", env={"MISTRAL_API_KEY": KEY})
    found = vibe.machine()
    assert (found.logged_in, found.hint, found.source) == (True, "abcd", "MISTRAL_API_KEY")
    assert not Vibe("vibe", tmp_path / "instance", home=tmp_path / "home", env={}).machine().logged_in


@pytest.mark.proves("463:C13")
def test_adopting_vibe_copies_the_key_in_0600_and_connects(world, fresh):
    machine_key(world)
    account = fresh.adopt(harness="vibe")
    assert account.logged_in and account.hint == "abcd"
    env = world.vibe_dir / ".env"
    assert f"MISTRAL_API_KEY={KEY}" in env.read_text() and stat.S_IMODE(env.stat().st_mode) == 0o600
    assert [p.harness for p in fresh.providers() if p.added] == ["vibe"]


@pytest.mark.proves("463:C13")
def test_a_refused_key_is_not_kept_and_the_machine_is_left_intact(world, fresh):
    machine_key(world, BAD)
    before = (world.machine_home / ".vibe" / ".env").read_text()
    with pytest.raises(DomainError) as e:
        fresh.adopt(harness="vibe")
    assert e.value.code == "KEY_REFUSED" and BAD not in str(e.value)
    assert not fresh.show("vibe").logged_in
    assert "MISTRAL_API_KEY" not in (world.vibe_dir / ".env").read_text() if (world.vibe_dir / ".env").exists() else True
    assert (world.machine_home / ".vibe" / ".env").read_text() == before


@pytest.mark.proves("463:C13")
def test_adopting_with_nothing_found_is_invalid(world, fresh):
    for harness in ("claude", "vibe"):
        world.claude(machine=OUT)
        with pytest.raises(DomainError) as e:
            fresh.adopt(harness=harness)
        assert (e.value.kind, e.value.code) == (Kind.INVALID, "NOTHING_FOUND")


@pytest.mark.proves("463:C13")
def test_a_refused_adopt_leaves_the_key_the_instance_already_has(world, fresh):
    machine_key(world)
    fresh.adopt(harness="vibe")
    (world.machine_home / ".vibe" / ".env").write_text(f"MISTRAL_API_KEY={BAD}\n")
    with pytest.raises(DomainError) as e:
        fresh.adopt(harness="vibe")
    assert e.value.code == "KEY_REFUSED"
    assert fresh.show("vibe").logged_in
    assert f"MISTRAL_API_KEY={KEY}" in (world.vibe_dir / ".env").read_text()
