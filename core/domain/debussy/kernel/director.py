"""director: the Director's credentials, in the instance's runtime, readable by their user alone (ADR 0027). The **key** signs the
sessions of the console (the gateway checks them), and opens one while no login is set (the link `debussy start` prints). The
**login** (a stable identifier, `kernel.caller.LOGIN`, which signs the Director's acts as `director:<login>`), a **name** to show and a
password kept hashed, opens one once the Director has set it (`debussy director password`). A file from before the signed login
(its name alone) reads with `login=""` and opens by its name until the Director sets a login (ADR 0102).
Shared by the gateway, which checks them, and the CLI, which makes them; never a proof: a session runs as the same user (ADR 0018).

    c = Credentials(runtime)        (`Settings.director`)
    c.key()                         the key, made at first need
    c.login()                       the login set, or None
    c.set_login(login, password, name="")  the login set, replacing the former one; a login, a name or a password that will not do: INVALID
    login.opens(identifier, password)      whether they open it
    c.avatar()                      the Director's image (bytes and content type), or None
    c.set_avatar(data, type)        the image kept (PNG, JPEG or WebP, `AVATAR_MAX` bytes at most), replacing the former one; else INVALID
    c.clear_avatar()                the image removed"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from debussy.kernel.caller import LOGIN
from debussy.kernel.errors import invalid

NAME_MAX = 60
PASSWORD_MIN = 8
AVATAR_MAX = 512 * 1024
AVATAR_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}  # content type -> the file's extension
SCRYPT = (2**15, 8, 1)  # n, r, p: about a tenth of a second, 32 MiB


@dataclass(frozen=True)
class Login:
    login: str  # the identifier that signs the Director's acts; "" for a file from before it (ADR 0102)
    name: str  # what a person reads: the login unless the Director gave another
    hashed: str  # scrypt$<n>$<r>$<p>$<salt>$<digest>, hex

    def opens(self, identifier: str, password: str) -> bool:
        """Whether this identifier and this password open the console: the login as it was set (around spaces aside), the name while there
        is no login yet; the password exactly."""
        try:
            _, n, r, p, salt, digest = self.hashed.split("$")
            given = _scrypt(password, bytes.fromhex(salt), (int(n), int(r), int(p)))
        except ValueError:
            return False
        return hmac.compare_digest(given.hex(), digest) and identifier.strip() == (self.login or self.name)


@dataclass(frozen=True)
class Credentials:
    runtime: Path

    def key(self) -> str:
        """The key: read from the runtime, or made there if it is missing or empty (an empty key opens nothing). Deleted, a new one is
        made, and every session it signed is over."""
        path = self.runtime / "director.key"
        if path.is_file() and (key := path.read_text().strip()):
            return key
        key = secrets.token_urlsafe(32)
        self._write(path, key + "\n")
        return key

    def login(self) -> Login | None:
        """The login the Director set; None while there is none (or its file does not read)."""
        try:
            kept = json.loads((self.runtime / "director.login").read_text())
            return Login(str(kept.get("login", "")), str(kept["name"]), str(kept["password"]))
        except OSError, ValueError, KeyError, TypeError:
            return None

    def set_login(self, login: str, password: str, name: str = "") -> Login:
        """The Director's login: an identifier (`LOGIN`), a name to show (one line, `NAME_MAX` characters at most; the login by default), a
        password of `PASSWORD_MIN` characters at least, kept hashed. It replaces the former one."""
        login, name = login.strip(), name.strip()
        if not name and (former := self.login()) is not None and former.login in ("", login):
            name = former.name  # a file from before the login, or the same login again: the name it was shown by is kept
        name = name or login
        if LOGIN.fullmatch(login) is None:
            raise invalid(
                "LOGIN", "identifiant invalide : une lettre minuscule, puis des lettres minuscules, chiffres ou tirets, 32 au plus"
            )
        if len(name) > NAME_MAX or "\n" in name or "\r" in name:
            raise invalid("LOGIN", f"nom invalide : une ligne, {NAME_MAX} caractères au plus")
        if len(password) < PASSWORD_MIN:
            raise invalid("LOGIN", f"mot de passe trop court : {PASSWORD_MIN} caractères au moins")
        salt = os.urandom(16)
        made = Login(login, name, "$".join(["scrypt", *map(str, SCRYPT), salt.hex(), _scrypt(password, salt, SCRYPT).hex()]))
        self._write(self.runtime / "director.login", json.dumps({"login": made.login, "name": made.name, "password": made.hashed}) + "\n")
        return made

    def avatar(self) -> tuple[bytes, str] | None:
        """The Director's image and its content type; None while there is none."""
        for content_type, extension in AVATAR_TYPES.items():
            try:
                return (self.runtime / f"director.avatar.{extension}").read_bytes(), content_type
            except OSError:
                continue
        return None

    def set_avatar(self, data: bytes, content_type: str) -> None:
        """The Director's image: a PNG, a JPEG or a WebP (its content type is given, and its bytes must be of that kind) of
        `AVATAR_MAX` bytes at most. It replaces the former one, whatever its type."""
        content_type = content_type.split(";")[0].strip().lower()
        if content_type not in AVATAR_TYPES:
            raise invalid("AVATAR", "image invalide : PNG, JPEG ou WebP")
        if not data or len(data) > AVATAR_MAX:
            raise invalid("AVATAR", f"image invalide : non vide, {AVATAR_MAX // 1024} Ko au plus")
        if not _is(content_type, data):
            raise invalid("AVATAR", f"image invalide : ce n'est pas un fichier {content_type}")
        self.clear_avatar()
        self._write(self.runtime / f"director.avatar.{AVATAR_TYPES[content_type]}", data)

    def clear_avatar(self) -> None:
        """The Director's image removed; nothing to do when there is none."""
        for extension in AVATAR_TYPES.values():
            (self.runtime / f"director.avatar.{extension}").unlink(missing_ok=True)

    def _write(self, path: Path, content: str | bytes) -> None:
        """Written aside then put in place, readable by its user alone: the gateway never reads half a file."""
        self.runtime.mkdir(parents=True, exist_ok=True)
        aside = path.with_name(path.name + ".new")
        with os.fdopen(os.open(aside, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
            f.write(content.encode() if isinstance(content, str) else content)
        os.replace(aside, path)


def _is(content_type: str, data: bytes) -> bool:
    """Whether the bytes begin as a file of that type does (its signature)."""
    match content_type:
        case "image/png":
            return data.startswith(b"\x89PNG\r\n\x1a\n")
        case "image/jpeg":
            return data.startswith(b"\xff\xd8\xff")
        case _:
            return data[:4] == b"RIFF" and data[8:12] == b"WEBP"


def _scrypt(password: str, salt: bytes, cost: tuple[int, int, int]) -> bytes:
    n, r, p = cost
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, maxmem=2**26, dklen=32)
