"""managed: the Anthropic API key account of the harness `managed` (card 334, ADR 0115), behind the port (provider.py). Claude Managed
Agents is billed to a Console organisation and has no CLI to sign in to: the account is the key `ANTHROPIC_API_KEY` in
`<managed_dir>/.env`, the instance's folder. Identity and plan are not said. No `Meter`: nothing of it shows in the quota.

    managed = Managed(managed_dir)   the folder is made at the first key written
    managed.status()                 the key present or not, its last four characters (`.env` is the source)
    prompt = managed.login()         the Console's page where a key is made (CONSOLE_URL), waiting for the key
    prompt.answer(key)               the key written (atomically, mode 0600, the other lines kept), then tried by `probe`: a key Anthropic
                                     refuses is taken out again, and the answer is a failure
    managed.logout()                 the key's line taken out of the file, the others kept
    managed.probe(folder)            `GET /v1/models` (free), the key in the `x-api-key` header alone; `folder` is not used

The key is in the file and in memory for as long as it takes to write it. It is not in `Status` (its last four characters are), in an
`Answer`, a `Probe` or an error. An Anthropic that cannot be reached is NOT_FOUND (`MANAGED`)."""

from __future__ import annotations

import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Literal

from debussy.account.provider import About, Answer, Probe, Status
from debussy.kernel import dotenv
from debussy.kernel.errors import invalid, not_found

API = "https://api.anthropic.com"  # `DEBUSSY_ANTHROPIC_API` replaces it (the tests: a played Anthropic)
API_VERSION = "2023-06-01"
API_TIMEOUT = 10.0
CONSOLE_URL = "https://platform.claude.com/settings/keys"
VAR = "ANTHROPIC_API_KEY"
VALID = re.compile(r"[^\s'\"#\\]{1,200}")  # one word a line of a `.env` holds as it is
HINT_FROM = 12  # a key shorter than this is not hinted at: four characters would be a third of it


class Managed:
    about = About("managed", "MANAGED", "aucune clé Anthropic n'est enregistrée pour cette instance", key=VAR)

    def __init__(self, folder: Path, *, api: str = API, api_timeout: float = API_TIMEOUT):
        self._dir, self._api, self._api_timeout = folder, api.rstrip("/"), api_timeout

    def status(self) -> Status:
        key = self._key()
        if not key:
            return Status(logged_in=False)
        return Status(logged_in=True, method="api_key", provider="anthropic", hint=key[-4:] if len(key) >= HINT_FROM else "", source=".env")

    def login(self) -> KeyPrompt:
        return KeyPrompt(self)

    def logout(self) -> Answer:
        self._write(None)
        return Answer(0, "")

    def probe(self, folder: Path) -> Probe:
        key = self._key()
        if not key:
            return Probe(False, self.about.logged_out)
        request = urllib.request.Request(f"{self._api}/v1/models", headers={"x-api-key": key, "anthropic-version": API_VERSION})
        try:
            with urllib.request.urlopen(request, timeout=self._api_timeout):
                return Probe(True, "")
        except urllib.error.HTTPError as e:
            return Probe(False, f"Anthropic a répondu {e.code}")  # its body is not read: it may repeat the key
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise not_found("MANAGED", f"Anthropic n'est pas joignable : {type(e).__name__}") from None

    def _key(self) -> str:
        return dotenv.read(self._dir / ".env", VAR)

    def _write(self, key: str | None) -> None:
        dotenv.write(self._dir / ".env", VAR, key)


class KeyPrompt:
    """The login of a key: nothing runs, the key is what is awaited. It does not end on its own."""

    wants: Literal["code", "key"] = "key"
    url = CONSOLE_URL

    def __init__(self, managed: Managed):
        self._managed = managed

    def answer(self, secret: str) -> Answer:
        key = secret.strip()
        if not VALID.fullmatch(key):
            raise invalid("KEY", "ce n'est pas une clé : un seul mot, sans espace, guillemet ni #")
        self._managed._write(key)
        try:
            tried = self._managed.probe(self._managed._dir)
        except BaseException:
            self._managed._write(None)
            raise
        if not tried.ok:
            self._managed._write(None)
            return Answer(1, "", tried.why)
        return Answer(0, "")

    def ended(self) -> Answer | None:
        return None

    def cancel(self) -> None:
        return None
