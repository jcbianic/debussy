"""The Director's credentials in the runtime (ADR 0027): the key that signs a session, and the login that opens one once it is set."""

import pytest

from debussy.kernel.director import Credentials
from debussy.kernel.errors import DomainError, Kind


def test_the_key_is_made_once_readable_by_its_user_alone(tmp_path):
    c = Credentials(tmp_path / "state")
    key = c.key()
    assert len(key) >= 40 and c.key() == key  # made at first need, then read
    path = tmp_path / "state" / "director.key"
    assert path.read_text().strip() == key and path.stat().st_mode & 0o777 == 0o600
    path.write_text("ma-cle-a-moi\n")  # the Director may choose it
    assert c.key() == "ma-cle-a-moi"
    path.write_text("  \n")  # an empty key opens nothing: a new one is made
    assert c.key().strip() and c.key() != "ma-cle-a-moi"


def test_no_login_until_the_director_sets_one(tmp_path):
    c = Credentials(tmp_path)
    assert c.login() is None
    login = c.set_login("  Jean-Claude ", "un mot de passe")
    assert login.name == "Jean-Claude" and c.login() == login
    assert "un mot de passe" not in (tmp_path / "director.login").read_text()  # kept hashed
    assert (tmp_path / "director.login").stat().st_mode & 0o777 == 0o600


def test_a_login_opens_with_its_name_and_its_password_alone(tmp_path):
    login = Credentials(tmp_path).set_login("jc", "un mot de passe")
    assert login.opens("jc", "un mot de passe") and login.opens(" jc ", "un mot de passe")
    assert not login.opens("jc", "un autre") and not login.opens("JC", "un mot de passe") and not login.opens("", "")
    again = Credentials(tmp_path).set_login("jc", "un nouveau mot")  # replaced: the former password opens nothing
    assert again.opens("jc", "un nouveau mot") and not again.opens("jc", "un mot de passe")


@pytest.mark.parametrize(
    ("name", "password"), [("", "un mot de passe"), ("a\nb", "un mot de passe"), ("x" * 61, "un mot de passe"), ("jc", "court")]
)
def test_a_name_or_a_password_that_will_not_do_is_refused(tmp_path, name, password):
    with pytest.raises(DomainError) as e:
        Credentials(tmp_path).set_login(name, password)
    assert e.value.kind == Kind.INVALID and e.value.code == "LOGIN"
    assert Credentials(tmp_path).login() is None


def test_a_login_file_that_does_not_read_is_no_login(tmp_path):
    (tmp_path / "director.login").write_text("pas du json")
    assert Credentials(tmp_path).login() is None


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 20
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"0" * 20


def test_the_avatar_is_kept_replaced_and_cleared_readable_by_its_user_alone(tmp_path):
    c = Credentials(tmp_path / "state")
    assert c.avatar() is None
    c.set_avatar(PNG, "image/png")
    assert c.avatar() == (PNG, "image/png")
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in (tmp_path / "state").glob("director.avatar.*"))
    c.set_avatar(JPEG, "IMAGE/JPEG; charset=x")  # replaced, whatever the type: one image at a time
    assert c.avatar() == (JPEG, "image/jpeg") and len(list((tmp_path / "state").glob("director.avatar.*"))) == 1
    c.set_avatar(WEBP, "image/webp")
    assert c.avatar() == (WEBP, "image/webp")
    c.clear_avatar()
    assert c.avatar() is None
    c.clear_avatar()  # nothing to remove: no error


@pytest.mark.parametrize(
    ("data", "content_type"),
    [
        (PNG, "image/gif"),
        (PNG, "text/html"),
        (b"", "image/png"),
        (PNG + b"0" * 512 * 1024, "image/png"),
        (JPEG, "image/png"),
        (PNG, "image/jpeg"),
        (PNG, "image/webp"),
    ],
)
def test_an_image_that_will_not_do_is_refused_and_keeps_the_former_one(tmp_path, data, content_type):
    c = Credentials(tmp_path)
    c.set_avatar(PNG, "image/png")
    with pytest.raises(DomainError) as e:
        c.set_avatar(data, content_type)
    assert e.value.kind == Kind.INVALID and e.value.code == "AVATAR"
    assert c.avatar() == (PNG, "image/png")
