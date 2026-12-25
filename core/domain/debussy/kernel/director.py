"""director: the Directors' logins, in the instance's runtime, readable by their user alone (ADR 0027, replaced in part by ADR 0107).
The **key** signs the **badges** the console's door hands out, and founds the first login while none exists (the link `debussy start`
prints); founding renews it, and it opens no session (ADR 0107, amended by card 413). A **login** is a Director's immutable identifier (the `<login>` of `director:<login>`), with a display name, a password kept
hashed (12 characters at least) and a **generation** that rises when the password is set again and when the login is revoked: a badge
carries the generation it was given at, so a reset or a revocation closes it at once. A login is never given again once revoked.
The accounts are `<runtime>/directors.json`, apart from the ledger, read again when its `stat` changes (the CLI and the gateway both
write it, under a lock). Shared by the gateway, which checks the badges, and the CLI, which makes the logins; never a proof against
a session of the hub: it runs as the same user and reads the key (ADR 0018, ADR 0107).

    d = Directors(runtime, clock, exposed)  (`Settings.directors`; `exposed`: the hub listens off 127.0.0.1, ADR 0107)
    d.key()                             the key, made at first need: it signs
    d.asks()                            "found" while no login exists, revoked ones included; else "login"; an exposed hub: always "login"
    d.found(login, name, password)      the first login, with its password (the terminal's, or the console's with the key): its badge, the key
                                        renewed; REFUSED once any exists, and the key then stays
    d.invite(login, name="")            a secret for a link good once and for a day; on an existing login it resets it (password gone,
                                        generation + 1, badges closed); a revoked login: REFUSED
    d.welcome(secret, password)         the password set from the invitation, which is spent: the badge
    d.opens(login, password)            the badge, or None; costs one scrypt whether the login exists or not; a right password under
                                        12 characters no longer opens (REFUSED, which says to reset)
    d.reads(badge, key=None)            the login a badge opens for, or None: forged, over, closed by a reset or a revocation; `key`:
                                        the key as the caller just read it (the gateway names the cookie by it), not read again
    d.revoke(login)                     its badges closed; the login stays, revoked, never given again
    d.logins()                          [Login]: login, name, state (invited, active, revoked), its image's version, "" while it has none
    d.names()                           each login's display name by its key (`director:<login>`), revoked ones included: what `caller.shown` reads
    d.avatar(login), set_avatar(login, data, type), clear_avatar(login)
                                        the image, its type and its version: another with each image set, never the one of another login
    d.migrated()                        the login made of the former `director.login`, once, for `debussy start` to say"""

from __future__ import annotations

import fcntl
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import unicodedata
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from debussy.kernel.caller import LOGIN, director, key
from debussy.kernel.errors import invalid, not_found, refused

NAME_MAX = 60
PASSWORD_MIN = 12
AGE = 24 * 3600  # a badge lasts a day
INVITATION_AGE = 24 * 3600
AVATAR_MAX = 512 * 1024
AVATAR_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
SCRYPT = (2**15, 8, 1)  # n, r, p: about a tenth of a second, 32 MiB
FILE = "directors.json"


@dataclass(frozen=True)
class Login:
    login: str
    name: str
    state: str
    avatar: str  # its image's version, "" while it has none
    last: bool = False  # the only active login: `revoke` refuses it, so the edges show that rather than recompute it


@dataclass
class Directors:
    runtime: Path
    clock: Callable[[], float] = time.time
    exposed: bool = False  # the hub listens on the local network: the key opens no door, whatever the logins say
    _seen: tuple[int, int, int] | None = field(default=None, init=False, repr=False, compare=False)
    _kept: dict[str, Any] = field(default_factory=dict, init=False, repr=False, compare=False)

    def key(self) -> str:
        """The key: read from the runtime, or made there if it is missing or empty (an empty key opens nothing). Deleted, a new one is
        made, and every badge it signed is over."""
        path = self.runtime / "director.key"
        if path.is_file() and (key := path.read_text().strip()):
            return key
        key = secrets.token_urlsafe(32)
        self._write(path, key + "\n")
        return key

    def asks(self, *, settled: bool = False) -> Literal["found", "login"]:
        """What the door shows. `settled`: after a founding under way has ended (it holds the lock, with the key already renewed and the
        login not yet written): for a caller whose key was refused, to tell a wrong key from a founding that was another's."""
        if settled:
            with self._locked():
                pass
        return "login" if self.exposed or self._read()["logins"] else "found"

    def found(self, login: str, name: str, password: str) -> str:
        """The first login, which renews the key (the one that was printed signs nothing any more): its badge, signed by the new key.
        The key is written before the login, so a death between the two leaves a new key and no login, never a login the old key signs."""
        _check(login, name)
        _long(password)
        with self._edit() as kept:
            if kept["logins"].get(login, {}).get("state") == "revoked":
                raise refused("REVOKED", f"le login {login} est révoqué, et un login révoqué ne se réattribue jamais")
            if kept["logins"]:
                raise refused("EXISTS", "un login existe déjà : `debussy director invite <login>` en invite un autre")
            self._write(self.runtime / "director.key", secrets.token_urlsafe(32) + "\n")
            kept["logins"][login] = {"name": name.strip() or login, "password": hashed(password), "generation": 1, "state": "active"}
        return self._badge(login, 1)

    def invite(self, login: str, name: str = "", *, reset: bool = True) -> str:
        """An invitation's secret, spent once within a day. `reset=False` (the console): an active login is refused (`ACTIVE`), not given a
        new password; only a new login, or an invited one whose link is made again, is invited. The terminal resets."""
        _check(login, name)
        secret = secrets.token_urlsafe(32)
        with self._edit() as kept:
            account = kept["logins"].get(login)
            if account and account["state"] == "revoked":
                raise refused("REVOKED", f"le login {login} est révoqué, et un login révoqué ne se réattribue jamais")
            if account and account["state"] == "active" and not reset:
                raise refused(
                    "ACTIVE",
                    f"le login {login} est actif : son mot de passe se réinitialise au terminal, `debussy director invite {login}`",
                )
            if account is None:
                account = kept["logins"][login] = {"name": name.strip() or login, "generation": 0}
            elif name.strip():
                account["name"] = name.strip()
            account.update(
                password="", state="invited", generation=account["generation"] + 1,
                invitation={"hash": _digest(secret), "end": self.clock() + INVITATION_AGE},
            )  # fmt: skip
        return secret

    def welcome(self, secret: str, password: str) -> str:
        _long(password)
        with self._edit() as kept:
            for login, account in kept["logins"].items():
                held = account.get("invitation")
                if held and hmac.compare_digest(held["hash"], _digest(secret)) and held["end"] > self.clock():
                    del account["invitation"]
                    account.update(password=hashed(password), state="active", generation=account["generation"] + 1)
                    return self._badge(login, account["generation"])
        raise refused("INVITATION", "cette invitation ne sert plus : une invitation sert une fois, pendant une journée")

    def opens(self, login: str, password: str) -> str | None:
        account = self._read()["logins"].get(login)
        stored = account.get("password") if account and account["state"] == "active" else ""
        right = verifies(password, stored or _DUMMY)  # the same cost, whether the login exists or not
        if not (stored and right):
            return None
        if len(password) < PASSWORD_MIN:
            raise refused("PASSWORD_SHORT", f"ce mot de passe fait moins de {PASSWORD_MIN} caractères : `debussy director invite {login}`")
        return self._badge(login, account["generation"])

    def reads(self, badge: str | None, key: str | None = None) -> str | None:
        login, _, rest = (badge or "").partition(".")
        generation, _, rest = rest.partition(".")
        end, _, signature = rest.partition(".")
        if not (generation.isdigit() and end.isdigit() and int(end) > self.clock()):
            return None
        if not hmac.compare_digest(signature.encode(), _signed(key or self.key(), login, generation, end).encode()):
            return None
        account = self._read()["logins"].get(login)
        if account and account["state"] == "active" and account["generation"] == int(generation):
            return str(login)
        return None

    def revoke(self, login: str) -> None:
        """Closes a login for good. The last active login is refused (`LAST_LOGIN`), at the terminal as on the console: its badges are
        closed by resetting it (`invite`), so the seat is never left without a Director."""
        with self._edit() as kept:
            account = kept["logins"].get(login)
            if account is None:
                raise not_found("LOGIN", f"aucun login {login}")
            if _sole(kept["logins"]) == login:
                raise refused(
                    "LAST_LOGIN",
                    f"{login} est le dernier login actif : pour fermer ses badges, `debussy director invite {login}` le réinitialise",
                )
            account.pop("invitation", None)
            account.update(password="", state="revoked", generation=account["generation"] + 1)

    def logins(self) -> list[Login]:
        accounts = self._read()["logins"]
        sole = _sole(accounts)
        return [Login(login, a["name"], a["state"], self._pictured(login), login == sole) for login, a in accounts.items()]

    def names(self) -> dict[str, str]:
        """How a person reads each Director, by its key (`caller.key`): one `stat`, no image looked for. A revoked login keeps its name on what it signed."""
        return {key(director(login)): a["name"] or login for login, a in self._read()["logins"].items()}

    def migrated(self) -> str | None:
        """The login made of the former `director.login`, the first time it is asked; None after."""
        if not self._read().get("migrated"):
            return None
        with self._edit() as kept:
            login, kept["migrated"] = kept.get("migrated"), None
        return login

    def avatar(self, login: str) -> tuple[bytes, str, str] | None:
        """A login's image, its content type and its version, all of one file whatever replaces it meanwhile; None while there is none."""
        if not LOGIN.fullmatch(login):
            return None
        for content_type, extension in AVATAR_TYPES.items():
            try:
                with (self.runtime / f"directors.avatar.{login}.{extension}").open("rb") as image:
                    return image.read(), content_type, _version(login, os.fstat(image.fileno()))
            except OSError:
                continue
        return None

    def _pictured(self, login: str) -> str:
        """The version of a login's image, which is not read; "" while there is none."""
        for extension in AVATAR_TYPES.values():
            try:
                return _version(login, (self.runtime / f"directors.avatar.{login}.{extension}").stat())
            except OSError:
                continue
        return ""

    def set_avatar(self, login: str, data: bytes, content_type: str) -> None:
        """A login's image: a PNG, a JPEG or a WebP (its content type is given, and its bytes must be of that kind) of `AVATAR_MAX`
        bytes at most. It replaces the former one, whatever its type."""
        self._known(login)
        content_type = content_type.split(";")[0].strip().lower()
        if content_type not in AVATAR_TYPES:
            raise invalid("AVATAR", "image invalide : PNG, JPEG ou WebP")
        if not data or len(data) > AVATAR_MAX:
            raise invalid("AVATAR", f"image invalide : non vide, {AVATAR_MAX // 1024} Ko au plus")
        if not _is(content_type, data):
            raise invalid("AVATAR", f"image invalide : ce n'est pas un fichier {content_type}")
        self.clear_avatar(login)
        self._write(self.runtime / f"directors.avatar.{login}.{AVATAR_TYPES[content_type]}", data)

    def clear_avatar(self, login: str) -> None:
        """A login's image removed; nothing to do when there is none."""
        self._known(login)
        for extension in AVATAR_TYPES.values():
            (self.runtime / f"directors.avatar.{login}.{extension}").unlink(missing_ok=True)

    def _known(self, login: str) -> None:
        if login not in self._read()["logins"]:
            raise not_found("LOGIN", f"aucun login {login}")

    def _badge(self, login: str, generation: int) -> str:
        end = str(int(self.clock()) + AGE)
        return f"{login}.{generation}.{end}.{_signed(self.key(), login, str(generation), end)}"

    def _read(self) -> dict[str, Any]:
        """The accounts, read again only when the file's `stat` changed (one `stat` per request, and a revocation made by the CLI is
        seen by the next one). The former `director.login` is taken over here, once."""
        path = self.runtime / FILE
        try:
            st = path.stat()
        except OSError:
            if (self.runtime / "director.login").is_file():
                with self._edit():
                    pass
                return self._read()
            return {"logins": {}}
        seen = (st.st_mtime_ns, st.st_size, st.st_ino)
        if seen != self._seen:
            try:
                kept = json.loads(path.read_text())
                if not isinstance(kept["logins"], dict):
                    raise TypeError
            except OSError, ValueError, KeyError, TypeError:
                kept = {"logins": {}}
            self._kept, self._seen = kept, seen
        return self._kept

    @contextmanager
    def _locked(self) -> Iterator[None]:
        self.runtime.mkdir(parents=True, exist_ok=True)
        with open(self.runtime / "directors.lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    @contextmanager
    def _edit(self) -> Iterator[dict[str, Any]]:
        """A read-modify-write of the accounts, under a lock: the CLI and the gateway both write them."""
        with self._locked():
            path = self.runtime / FILE
            try:
                kept = json.loads(path.read_text())
                if not isinstance(kept["logins"], dict):
                    raise TypeError
            except FileNotFoundError:
                kept = {"logins": {}}
                self._take_over(kept)
            except OSError, ValueError, KeyError, TypeError:
                raise refused(
                    "DIRECTORS_UNREADABLE",
                    f"{FILE} ne se lit plus : rétablissez-le ou déplacez-le, il garde la mémoire des logins révoqués",
                ) from None
            yield kept
            self._write(path, json.dumps(kept, indent=1) + "\n")
            self._seen = None

    def _take_over(self, kept: dict[str, Any]) -> None:
        """The former `director.login` becomes the first login (its login if it has one, else its name if that is a login, else its reduced form; the name kept to show),
        its password's hash and its image kept; the file is renamed `director.login.old`, not deleted."""
        former = self.runtime / "director.login"
        try:
            old = json.loads(former.read_text())
            name, password = str(old["name"]), str(old["password"])
        except OSError, ValueError, KeyError, TypeError:
            return
        named = str(old.get("login", ""))  # a file written since ADR 0102 carries the login it signed with
        login = named if LOGIN.fullmatch(named) else name if LOGIN.fullmatch(name) else _reduced(name)
        kept["logins"][login] = {"name": name, "password": password, "generation": 1, "state": "active"}
        kept["migrated"] = login
        for extension in AVATAR_TYPES.values():
            image = self.runtime / f"director.avatar.{extension}"
            if image.is_file():
                os.replace(image, self.runtime / f"directors.avatar.{login}.{extension}")
        os.replace(former, self.runtime / "director.login.old")

    def _write(self, path: Path, content: str | bytes) -> None:
        """Written aside then put in place, readable by its user alone: the gateway never reads half a file."""
        self.runtime.mkdir(parents=True, exist_ok=True)
        aside = path.with_name(path.name + ".new")
        with os.fdopen(os.open(aside, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
            f.write(content.encode() if isinstance(content, str) else content)
        os.replace(aside, path)


def _version(login: str, image: os.stat_result) -> str:
    """What tells an image from the login's former ones and from any other login's: a browser keeps each under it."""
    return f"{login}-{image.st_mtime_ns:x}-{image.st_size:x}"


def _sole(accounts: dict[str, Any]) -> str | None:
    """The login that is the only active one, else None: the one rule behind `LAST_LOGIN`."""
    active = [login for login, a in accounts.items() if a["state"] == "active"]
    return active[0] if len(active) == 1 else None


def _check(login: str, name: str) -> None:
    if not LOGIN.fullmatch(login):
        raise invalid("LOGIN", "login invalide : une lettre, puis des lettres minuscules, chiffres et tirets, 32 caractères au plus")
    name = name.strip()
    if len(name) > NAME_MAX or "\n" in name or "\r" in name:
        raise invalid("NAME", f"nom invalide : une ligne, {NAME_MAX} caractères au plus")


def _long(password: str) -> None:
    if len(password) < PASSWORD_MIN:
        raise invalid("PASSWORD", f"mot de passe trop court : {PASSWORD_MIN} caractères au moins")


def _reduced(name: str) -> str:
    """A free name made a login: `Jean Bianic` gives `jean-bianic`, a leading digit gets a `d`, nothing left gives `director`."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    login = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")
    if login[:1].isdigit():
        login = "d" + login
    return login[:32].rstrip("-") or "director"


def hashed(password: str) -> str:
    salt = os.urandom(16)
    return "$".join(["scrypt", *map(str, SCRYPT), salt.hex(), _scrypt(password, salt, SCRYPT).hex()])


def verifies(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, digest = stored.split("$")
        given = _scrypt(password, bytes.fromhex(salt), (int(n), int(r), int(p)))
    except ValueError:
        return False
    return hmac.compare_digest(given.hex(), digest)


def _digest(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def _signed(key: str, login: str, generation: str, end: str) -> str:
    return hmac.new(key.encode(), f"{login}|{generation}|{end}".encode(), hashlib.sha256).hexdigest()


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


_DUMMY = "$".join(["scrypt", *map(str, SCRYPT), "00" * 16, "00" * 32])  # what an unknown login is checked against
