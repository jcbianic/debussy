"""password: the console's login as a rule, the format of runtime/console.auth (no I/O, no clock, no randomness: the salt
and the secret are parameters).

  digest(password, salt)                      PBKDF2-HMAC-SHA256, ROUNDS rounds, the salt in hex, the password in UTF-8: hex
  credentials(user, password, salt, secret)   the document {user, salt, hash, secret}, in that order
  document(creds) -> str                      its text, the bytes `bin/console passwd` wrote (json.dumps, no trailing newline)
  parse(text) -> dict | None                  the document read back: None when it is not JSON, not an object, or lacks a key
  user_refusal(user), password_refusal(pw)    why an identifier or a password is refused (the v1's texts), None when accepted

The secret signs the session cookies (`guildery.api.access.Session`): a new one logs every device out. The v1 (`bin/console
passwd`) and `bin/passwd` write the same document, so either reads the other's. The check of a login (constant time, tries per
address) is `Session.login`'s.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Optional

FILE = "runtime/console.auth"
ROUNDS = 300_000
KEYS = ("user", "salt", "hash", "secret")
DEFAULT_USER = "director"
MIN_LENGTH = 8

USER_REFUSED = "Identifiant : lettres, chiffres, _ ou -."
TOO_SHORT = f"{MIN_LENGTH} caractères au moins."
MISMATCH = "Les deux saisies diffèrent."


def digest(password: str, salt: str, rounds: int = ROUNDS) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), rounds).hex()


def credentials(user: str, password: str, salt: str, secret: str, rounds: int = ROUNDS) -> dict:
    return {"user": user, "salt": salt, "hash": digest(password, salt, rounds), "secret": secret}


def document(creds: dict) -> str:
    return json.dumps({k: creds[k] for k in KEYS})


def parse(text: str) -> Optional[dict]:
    try:
        a = json.loads(text or "")
    except ValueError:
        return None
    return a if isinstance(a, dict) and set(KEYS) <= set(a) else None


def user_refusal(user: str) -> Optional[str]:
    return None if re.fullmatch(r"[\w-]{1,32}", user) else USER_REFUSED


def password_refusal(password: str) -> Optional[str]:
    return TOO_SHORT if len(password) < MIN_LENGTH else None
