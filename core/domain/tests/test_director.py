"""The Directors' logins in the runtime (ADR 0107): the key that signs a badge, a login each, their invitations and their badges."""

import json
import os
import re
import stat
from concurrent.futures import ThreadPoolExecutor

import pytest

from conftest import touching
from debussy.kernel import director as module
from debussy.kernel.director import Directors
from debussy.kernel.errors import DomainError, Kind

PASSWORD = "un mot de passe assez long"


class Clock:
    def __init__(self):
        self.now = 1_000_000.0

    def __call__(self):
        return self.now


@pytest.fixture(autouse=True)
def cheap_scrypt(monkeypatch):
    monkeypatch.setattr(module, "SCRYPT", (2**4, 8, 1))


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def d(tmp_path, clock):
    return Directors(tmp_path / "state", clock)


def refusal(kind, code, call, *args, **kw):
    with pytest.raises(DomainError) as e:
        call(*args, **kw)
    assert e.value.kind == kind and e.value.code == code, e.value
    return e.value


def test_the_key_is_made_once_readable_by_its_user_alone(tmp_path):
    d = Directors(tmp_path / "state")
    key = d.key()
    assert len(key) >= 40 and d.key() == key
    path = tmp_path / "state" / "director.key"
    assert path.read_text().strip() == key and path.stat().st_mode & 0o777 == 0o600
    path.write_text("ma-cle-a-moi\n")
    assert d.key() == "ma-cle-a-moi"
    path.write_text("  \n")
    assert d.key().strip() and d.key() != "ma-cle-a-moi"


def test_a_badge_opens_for_its_login_until_its_end(d, clock):
    d.found("jc", "Jean-Claude", PASSWORD)
    badge = d.opens("jc", PASSWORD)
    assert d.reads(badge) == "jc"
    clock.now += module.AGE - 1
    assert d.reads(badge) == "jc"
    clock.now += 1
    assert d.reads(badge) is None


def test_a_forged_badge_opens_nothing(d, clock, tmp_path):
    d.found("jc", "JC", PASSWORD)
    d.invite("bob")
    login, generation, end, signature = d.opens("jc", PASSWORD).split(".")
    forged = [
        f"bob.{generation}.{end}.{signature}",
        f"{login}.{int(generation) + 1}.{end}.{signature}",
        f"{login}.{generation}.{int(end) + 3600}.{signature}",
        f"{login}.{generation}.{end}.{'0' * len(signature)}",
        f"{login}.{generation}.{end}",
        "",
        "jc",
        "....",
    ]
    assert all(d.reads(b) is None for b in forged)
    other = Directors(tmp_path / "other", clock)  # signed with another key
    other.found("jc", "JC", PASSWORD)
    assert d.reads(other.opens("jc", PASSWORD)) is None


def with_bob(d):
    """jc founded, and bob active beside them: either one may be revoked, the other stays."""
    d.found("jc", "JC", PASSWORD)
    d.welcome(d.invite("bob", "Bob"), PASSWORD)


def only_revoked(d):
    """jc founded, then reset (`invite`, which closes their badges and makes them invited), then revoked: no login is active, none is left but a revoked one."""
    d.found("jc", "JC", PASSWORD)
    d.invite("jc")
    d.revoke("jc")
    assert [x.state for x in d.logins()] == ["revoked"]


def test_the_last_active_login_is_never_revoked(d):
    d.found("jc", "JC", PASSWORD)
    d.invite("alice")  # invited, not active: does not count
    refusal(Kind.REFUSED, "LAST_LOGIN", d.revoke, "jc")
    assert d.reads(d.opens("jc", PASSWORD)) == "jc"
    d.revoke("alice")
    d.welcome(d.invite("bob"), PASSWORD)
    d.revoke("jc")
    refusal(Kind.REFUSED, "LAST_LOGIN", d.revoke, "bob")
    assert [(x.login, x.state) for x in d.logins()] == [("jc", "revoked"), ("alice", "revoked"), ("bob", "active")]


def test_the_list_says_which_login_is_the_last_active_one(d):
    assert d.logins() == []
    d.found("jc", "JC", PASSWORD)
    d.invite("alice")
    assert [(x.login, x.last) for x in d.logins()] == [("jc", True), ("alice", False)]  # an invited login is no active one
    d.welcome(d.invite("bob"), PASSWORD)
    assert [x.last for x in d.logins()] == [False, False, False]
    d.revoke("jc")
    assert [(x.login, x.last) for x in d.logins()] == [("jc", False), ("alice", False), ("bob", True)]


def test_revoking_a_login_closes_its_badges_at_once(d):
    with_bob(d)
    badge = d.opens("jc", PASSWORD)
    d.revoke("jc")
    assert d.reads(badge) is None and d.opens("jc", PASSWORD) is None
    refusal(Kind.NOT_FOUND, "LOGIN", d.revoke, "inconnu")


def test_a_revocation_made_by_another_process_closes_the_badge_at_the_next_read(tmp_path, clock):
    gateway, terminal = Directors(tmp_path, clock), Directors(tmp_path, clock)
    with_bob(gateway)
    badge = gateway.opens("jc", PASSWORD)
    assert gateway.reads(badge) == "jc"
    terminal.revoke("jc")
    assert gateway.reads(badge) is None


def test_a_password_set_again_closes_the_former_badges(d):
    d.found("jc", "JC", PASSWORD)
    former = d.opens("jc", PASSWORD)
    secret = d.invite("jc")
    again = d.welcome(secret, "un tout autre mot de passe")
    assert d.reads(former) is None and d.reads(again) == "jc"


def test_inviting_an_existing_login_resets_it_at_once(d):
    d.found("jc", "JC", PASSWORD)
    badge = d.opens("jc", PASSWORD)
    d.invite("jc")
    assert d.reads(badge) is None and d.opens("jc", PASSWORD) is None  # neither the badge nor the password open it
    assert [(x.login, x.state) for x in d.logins()] == [("jc", "invited")]


def test_an_invitation_serves_once_and_for_a_day(d, clock):
    secret = d.invite("bob", "Bob")
    assert re.fullmatch(r"[\w-]{40,}", secret)
    assert secret not in (d.runtime / "directors.json").read_text()  # kept hashed
    badge = d.welcome(secret, PASSWORD)
    assert d.reads(badge) == "bob"
    refusal(Kind.REFUSED, "INVITATION", d.welcome, secret, PASSWORD)
    late = d.invite("alice")
    clock.now += module.INVITATION_AGE + 1
    refusal(Kind.REFUSED, "INVITATION", d.welcome, late, PASSWORD)
    refusal(Kind.REFUSED, "INVITATION", d.welcome, "pas-une-invitation", PASSWORD)
    first, second = d.invite("carl"), d.invite("carl")
    refusal(Kind.REFUSED, "INVITATION", d.welcome, first, PASSWORD)
    assert d.reads(d.welcome(second, PASSWORD)) == "carl"


def test_a_revoked_login_is_never_given_again(d):
    with_bob(d)
    d.revoke("jc")
    refusal(Kind.REFUSED, "REVOKED", d.invite, "jc")
    refusal(Kind.REFUSED, "REVOKED", d.found, "jc", "JC", PASSWORD)
    assert [x.state for x in d.logins()] == ["revoked", "active"]
    secret = d.invite("alice")
    d.revoke("alice")
    refusal(Kind.REFUSED, "INVITATION", d.welcome, secret, PASSWORD)


def test_an_unreadable_file_is_refused_not_rewritten(d, tmp_path):
    with_bob(d)
    d.revoke("jc")
    path = tmp_path / "state" / module.FILE
    path.write_text("{ not json")
    refusal(Kind.REFUSED, "DIRECTORS_UNREADABLE", d.invite, "jc")
    assert path.read_text() == "{ not json"  # the memory of the revoked is not erased


def test_a_password_under_twelve_characters_will_not_do(d):
    short = "x" * (module.PASSWORD_MIN - 1)
    assert module.PASSWORD_MIN == 12
    refusal(Kind.INVALID, "PASSWORD", d.found, "jc", "JC", short)
    secret = d.invite("bob")
    refusal(Kind.INVALID, "PASSWORD", d.welcome, secret, short)
    assert d.reads(d.welcome(secret, "x" * 12)) == "bob"  # the invitation was not spent by the refusal


def test_a_right_password_under_twelve_no_longer_opens(tmp_path, clock):
    hashed = module.hashed("court")
    (tmp_path / "directors.json").write_text(
        json.dumps({"logins": {"jc": {"name": "JC", "password": hashed, "generation": 1, "state": "active"}}})
    )
    d = Directors(tmp_path, clock)
    err = refusal(Kind.REFUSED, "PASSWORD_SHORT", d.opens, "jc", "court")
    assert "invite jc" in err.why


@pytest.mark.parametrize("login", ["", "1abc", "-a", "A", "a b", "a_b", "é", "a" * 33, "a\n"])
def test_a_login_is_a_letter_then_letters_digits_and_dashes(d, login):
    refusal(Kind.INVALID, "LOGIN", d.invite, login)
    refusal(Kind.INVALID, "LOGIN", d.found, login, "x", PASSWORD)
    d.invite("a" + "b1-" * 10 + "z")


def test_a_name_is_one_line_of_sixty_characters(d):
    refusal(Kind.INVALID, "NAME", d.invite, "bob", "a\nb")
    refusal(Kind.INVALID, "NAME", d.invite, "bob", "x" * 61)
    d.invite("bob", "  Bob  ")
    assert d.logins()[0].name == "Bob"
    d.invite("alice")
    assert {x.login: x.name for x in d.logins()} == {"bob": "Bob", "alice": "alice"}


def test_an_unknown_login_costs_one_scrypt_as_a_known_one(d, monkeypatch):
    d.found("jc", "JC", PASSWORD)
    d.invite("bob")
    calls: list[tuple[object, ...]] = []
    real = module._scrypt

    def spy(*a):
        calls.append(a)
        return real(*a)

    monkeypatch.setattr(module, "_scrypt", spy)
    assert d.opens("jc", "mauvais mot de passe") is None
    assert d.opens("inconnu", "mauvais mot de passe") is None
    assert d.opens("bob", "mauvais mot de passe") is None
    assert len(calls) == 3


def test_found_makes_the_first_login_and_no_other(d):
    d.found("jc", "Jean-Claude", PASSWORD)
    assert d.reads(d.opens("jc", PASSWORD)) == "jc" and d.opens("jc", "autre mot de passe") is None
    refusal(Kind.REFUSED, "EXISTS", d.found, "bob", "Bob", PASSWORD)
    d.invite("jc")
    d.revoke("jc")
    assert [x.state for x in d.logins()] == ["revoked"]
    refusal(Kind.REFUSED, "EXISTS", d.found, "alice", "Alice", PASSWORD)


def test_found_gives_the_badge_of_the_first_login(d):
    assert d.reads(d.found("jc", "Jean-Claude", PASSWORD)) == "jc"


@pytest.mark.proves("413:C4")
def test_founding_renews_the_key_and_the_former_signs_nothing(d):
    before = d.key()
    badge = d.found("jc", "JC", PASSWORD)
    after = d.key()
    assert after != before and d.reads(badge) == "jc"
    login, generation, end, _ = badge.split(".")
    old = module._signed(before, login, generation, end)
    assert d.reads(f"{login}.{generation}.{end}.{old}") is None
    assert stat.S_IMODE((d.runtime / "director.key").stat().st_mode) == 0o600


def test_a_refused_found_leaves_the_key_as_it_was(d):
    d.found("jc", "JC", PASSWORD)
    key = d.key()
    refusal(Kind.REFUSED, "EXISTS", d.found, "bob", "Bob", PASSWORD)
    assert d.key() == key
    other = Directors(d.runtime / "other")
    key = other.key()
    refusal(Kind.INVALID, "LOGIN", other.found, "Bad Login", "x", PASSWORD)
    refusal(Kind.INVALID, "NAME", other.found, "bob", "x" * 61, PASSWORD)
    refusal(Kind.INVALID, "PASSWORD", other.found, "bob", "x", "court")
    assert other.key() == key and other.logins() == []


@pytest.mark.proves("413:C8")
def test_two_founds_at_once_make_one_login(d):
    seats = [Directors(d.runtime), Directors(d.runtime)]

    def found(i):
        try:
            return seats[i].found(f"jc{i}", "JC", PASSWORD)
        except DomainError as e:
            return e.code

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(found, [0, 1]))
    assert sorted(r == "EXISTS" for r in results) == [False, True]
    assert len(d.logins()) == 1


def test_directors_json_is_readable_by_its_user_alone(d):
    d.found("jc", "JC", PASSWORD)
    path = d.runtime / "directors.json"
    assert path.stat().st_mode & 0o777 == 0o600
    assert PASSWORD not in path.read_text()


def test_the_key_founds_while_no_login_exists_and_never_after(d):
    assert d.asks() == "found"
    d.invite("bob")
    assert d.asks() == "login"
    d2 = Directors(d.runtime / "elsewhere")
    only_revoked(d2)
    assert d2.asks() == "login"


def test_an_exposed_seat_never_asks_to_found(tmp_path):
    exposed = Directors(tmp_path, exposed=True)
    assert Directors(tmp_path).asks() == "found"
    assert exposed.asks() == "login"
    exposed.found("jc", "JC", PASSWORD)
    assert exposed.asks() == "login"


def test_the_former_login_becomes_the_first(tmp_path, clock):
    hashed = module.hashed("un mot de passe")
    (tmp_path / "director.login").write_text(json.dumps({"name": "Jean Bianic", "password": hashed}))
    (tmp_path / "director.avatar.png").write_bytes(PNG)
    d = Directors(tmp_path, clock)
    [first] = d.logins()
    assert (first.login, first.name, first.state) == ("jean-bianic", "Jean Bianic", "active")
    assert d.avatar("jean-bianic") == (PNG, "image/png", first.avatar) and not list(tmp_path.glob("director.avatar.*"))
    assert not (tmp_path / "director.login").exists() and (tmp_path / "director.login.old").exists()
    assert d.asks() == "login" and d.migrated() == "jean-bianic" and d.migrated() is None  # told once
    assert d.reads(d.opens("jean-bianic", "un mot de passe")) == "jean-bianic"  # the hash is kept: 14 characters, it opens


@pytest.mark.parametrize(
    ("name", "login"), [("jc", "jc"), ("Jean Bianic", "jean-bianic"), ("Éloïse D.", "eloise-d"), ("42", "d42"), ("---", "director")]
)
def test_the_former_name_is_made_a_login(tmp_path, name, login):
    (tmp_path / "director.login").write_text(json.dumps({"name": name, "password": module.hashed("un mot de passe")}))
    assert [x.login for x in Directors(tmp_path).logins()] == [login]


def test_the_former_login_keeps_the_login_it_signed_with(tmp_path):
    """A `director.login` written since ADR 0102 carries its login: it is the first login, whatever its name."""
    former = {"login": "jc", "name": "Jean Bianic", "password": module.hashed("un mot de passe")}
    (tmp_path / "director.login").write_text(json.dumps(former))
    assert [(x.login, x.name) for x in Directors(tmp_path).logins()] == [("jc", "Jean Bianic")]


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 20
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"0" * 20


def image(d, login="jc"):
    """A login's image and its type."""
    data, content_type, _ = d.avatar(login)
    return data, content_type


def test_the_avatar_is_kept_per_login_replaced_and_cleared_readable_by_its_user_alone(d):
    d.found("jc", "JC", PASSWORD)
    d.invite("bob")
    assert d.avatar("jc") is None
    d.set_avatar("jc", PNG, "image/png")
    assert image(d) == (PNG, "image/png") and d.avatar("bob") is None
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in d.runtime.glob("directors.avatar.*"))
    d.set_avatar("jc", JPEG, "IMAGE/JPEG; charset=x")  # replaced, whatever the type: one image at a time
    assert image(d) == (JPEG, "image/jpeg") and len(list(d.runtime.glob("directors.avatar.jc.*"))) == 1
    d.set_avatar("jc", WEBP, "image/webp")
    assert image(d) == (WEBP, "image/webp")
    d.clear_avatar("jc")
    assert d.avatar("jc") is None
    d.clear_avatar("jc")
    refusal(Kind.NOT_FOUND, "LOGIN", d.set_avatar, "inconnu", PNG, "image/png")


def test_an_image_has_a_version_no_other_has_which_the_list_says_and_reads_none(d):
    """By which a browser tells it from the one before it, set at another moment or of another size, and from another login's, both the same."""
    d.found("jc", "JC", PASSWORD)
    d.invite("bob")
    assert [x.avatar for x in d.logins()] == ["", ""]
    versions = []
    for login, data, moment in (("jc", PNG, 1), ("jc", PNG[:-1] + b"1", 2), ("jc", PNG + b"0", 2), ("bob", PNG, 1)):
        d.set_avatar(login, data, "image/png")
        os.utime(next(d.runtime.glob(f"directors.avatar.{login}.*")), (moment, moment))
        with touching() as touched:
            versions.append(next(x.avatar for x in d.logins() if x.login == login))
        assert not any("avatar" in t for t in touched)
        assert d.avatar(login) == (data, "image/png", versions[-1])  # that of the image given
    assert len({*versions}) == 4 and all(re.fullmatch("[a-z0-9-]+", v) for v in versions)  # which an address takes as it is
    d.clear_avatar("jc")
    assert [x.avatar for x in d.logins()] == ["", versions[-1]]


@pytest.mark.parametrize(
    ("data", "content_type"),
    [(PNG, "image/gif"), (PNG, "text/html"), (b"", "image/png"), (PNG + b"0" * 512 * 1024, "image/png"), (JPEG, "image/png")],
)
def test_an_image_that_will_not_do_is_refused_and_the_former_kept(d, data, content_type):
    d.found("jc", "JC", PASSWORD)
    d.set_avatar("jc", PNG, "image/png")
    refusal(Kind.INVALID, "AVATAR", d.set_avatar, "jc", data, content_type)
    assert image(d) == (PNG, "image/png")


def test_a_file_that_does_not_read_holds_no_login(tmp_path):
    (tmp_path / "directors.json").write_text("pas du json")
    d = Directors(tmp_path)
    assert d.logins() == [] and d.asks() == "found" and d.reads("a.1.9999999999.b") is None


def test_an_invitation_that_does_not_reset_refuses_an_active_login_and_renews_an_invited_one(d):
    d.found("jc", "Jean-Claude", PASSWORD)
    err = refusal(Kind.REFUSED, "ACTIVE", d.invite, "jc", reset=False)
    assert "jc" in err.why
    assert [(x.login, x.state) for x in d.logins()] == [("jc", "active")]
    assert d.opens("jc", PASSWORD)
    first = d.invite("bob", "Bob", reset=False)
    second = d.invite("bob", reset=False)
    refusal(Kind.REFUSED, "INVITATION", d.welcome, first, PASSWORD)
    assert d.welcome(second, PASSWORD)
    assert d.invite("jc") and [x.state for x in d.logins() if x.login == "jc"] == ["invited"]  # the terminal still resets
