"""director: the Director's credentials, in the instance's runtime, readable by their user alone (ADR 0027). The **key** signs the
sessions of the console (the gateway checks them), and opens one while no login is set (the link `debussy start` prints). The
**login**, the Director's name and a password kept hashed, opens one once the Director has set it (`debussy director password`).
Shared by the gateway, which checks them, and the CLI, which makes them; never a proof: a session runs as the same user (ADR 0018).

    c = Credentials(runtime)        (`Settings.director`)
    c.key()                         the key, made at first need
    c.login()                       the login set, or None
    c.set_login(name, password)     the login set, replacing the former one; a name or a password that will not do: INVALID
    login.opens(name, password)     whether they open it"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from debussy.kernel.errors import invalid

NAME_MAX = 60
PASSWORD_MIN = 8
SCRYPT = (2**15, 8, 1)  # n, r, p: about a tenth of a second, 32 MiB


@dataclass(frozen=True)
class Login:
    name: str
    hashed: str  # scrypt$<n>$<r>$<p>$<salt>$<digest>, hex

    def opens(self, name: str, password: str) -> bool:
        """Whether this name and this password open the console: the name as it was set (around spaces aside), the password exactly."""
        try:
            _, n, r, p, salt, digest = self.hashed.split("$")
            given = _scrypt(password, bytes.fromhex(salt), (int(n), int(r), int(p)))
        except ValueError:
            return False
        return hmac.compare_digest(given.hex(), digest) and name.strip() == self.name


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
            return Login(str(kept["name"]), str(kept["password"]))
        except OSError, ValueError, KeyError, TypeError:
            return None

    def set_login(self, name: str, password: str) -> Login:
        """The Director's login: their name (one line, `NAME_MAX` characters at most), a password of `PASSWORD_MIN` characters at
        least, kept hashed. It replaces the former one."""
        name = name.strip()
        if not name or len(name) > NAME_MAX or "\n" in name or "\r" in name:
            raise invalid("LOGIN", f"identifiant invalide : une ligne, {NAME_MAX} caractères au plus, non vide")
        if len(password) < PASSWORD_MIN:
            raise invalid("LOGIN", f"mot de passe trop court : {PASSWORD_MIN} caractères au moins")
        salt = os.urandom(16)
        login = Login(name, "$".join(["scrypt", *map(str, SCRYPT), salt.hex(), _scrypt(password, salt, SCRYPT).hex()]))
        self._write(self.runtime / "director.login", json.dumps({"name": login.name, "password": login.hashed}) + "\n")
        return login

    def _write(self, path: Path, text: str) -> None:
        """Written aside then put in place, readable by its user alone: the gateway never reads half a file."""
        self.runtime.mkdir(parents=True, exist_ok=True)
        aside = path.with_name(path.name + ".new")
        with os.fdopen(os.open(aside, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            f.write(text)
        os.replace(aside, path)


def _scrypt(password: str, salt: bytes, cost: tuple[int, int, int]) -> bytes:
    n, r, p = cost
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, maxmem=2**26, dklen=32)
