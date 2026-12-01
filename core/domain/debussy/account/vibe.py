"""vibe: the Mistral Vibe account, behind the port (provider.py). Vibe has no command of its own to say who is logged in, to log in or out
(`docs/research/vibe-harnais.md`, Q4): the account is the key `MISTRAL_API_KEY` in `<vibe_dir>/.env`, the instance's folder (`VIBE_HOME`).
Identity and end date are not said: Vibe does not say them. The plan is read from the file Vibe keeps of its own /whoami
(`whoami_cache.json`, under the key's hash), never asked of Mistral: empty until Vibe has run. The only file of the module that writes a key.

    vibe = Vibe("vibe", vibe_dir)    the folder is made at the first key written; never `~/.vibe`
    vibe.status()                    the key present or not, its last four characters (`.env` is the source), its plan if Vibe cached it
    prompt = vibe.login()            the address of the console where a key is made (CONSOLE_URL), waiting for the key
    prompt.answer(key)               the key written (atomically, mode 0600, the other lines kept), then tried by `probe`: a key Vibe
                                     refuses is taken out again, and the answer is a failure
    vibe.setup()                     `vibe --setup` run in the caller's terminal, waited for, under VIBE_HOME and VIBE_TEST_DISABLE_KEYRING=1 (the
                                     key goes to the file, not the Mac's keychain), without the shell's key nor any other `VIBE_*`; the file
                                     then put back in mode 0600
    vibe.logout()                    the key's line taken out of the file, the others kept
    vibe.probe(folder)               the smallest `vibe -p` (one turn, a few tokens, no tool), run in `folder`, empty, under VIBE_HOME and
                                     without the shell's own key; its export goes to a folder that is then removed

The key is in the file and in memory for as long as it takes to write it. It is not in `Status` (its last four characters are), in an
`Answer`, a `Probe` or an error: whatever Vibe says is cleaned of it first. A vibe that cannot start or does not end in time is
NOT_FOUND (`VIBE`)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path
from typing import Literal

from debussy.account.provider import About, Answer, Probe, Status
from debussy.kernel import dotenv
from debussy.kernel.errors import invalid, not_found

CONSOLE_URL = "https://console.mistral.ai/api-keys"
VAR = "MISTRAL_API_KEY"
TIMEOUT = 60.0  # a turn of the model, not a local command
SETUP = ("--setup",)  # Vibe's own sign-in screen: the browser, then the key into `<VIBE_HOME>/.env`
NO_KEYRING = "VIBE_TEST_DISABLE_KEYRING"  # a test variable of Vibe, and the only way to keep its key out of the Mac's keychain
VALID = re.compile(r"[^\s'\"#\\]{1,200}")  # one word a line of a `.env` holds as it is
HINT_FROM = 12  # a key shorter than this is not hinted at: four characters would be a third of it
CACHE = "whoami_cache.json"  # what Vibe keeps of /whoami, an entry per key: its hash (sha256, 32 hex characters), the `payload.plan_type`
CACHE_HASH = 32
PROBE = ("-p", "ping", "--max-turns", "1", "--max-tokens", "20", "--enabled-tools", "none", "--output", "json")


class Vibe:
    about = About("vibe", "VIBE", "aucune clé Mistral n'est enregistrée pour cette instance", key=VAR)

    def __init__(self, vibe: str, folder: Path, *, timeout: float = TIMEOUT):
        self._vibe, self._dir, self._timeout = vibe, folder, timeout

    def status(self) -> Status:
        key = self._key()
        if not key:
            return Status(logged_in=False)
        return Status(
            logged_in=True,
            method="api_key",
            provider="mistral",
            plan=self._plan(key),
            hint=key[-4:] if len(key) >= HINT_FROM else "",
            source=".env",
        )

    def login(self) -> KeyPrompt:
        return KeyPrompt(self)

    def setup(self) -> Answer:
        """`vibe --setup`, in front of the person: its screen, its browser. Nothing of the shell's Vibe reaches it but the folder's and the
        keyring switch, so the key lands in the instance's `.env`; the file is then put back in mode 0600."""
        env = {k: v for k, v in os.environ.items() if k != VAR and not k.startswith("VIBE_")}
        env |= {"VIBE_HOME": str(self._dir), NO_KEYRING: "1"}
        self._dir.mkdir(parents=True, exist_ok=True)
        try:
            r = subprocess.run([self._vibe, *SETUP], env=env)
        except OSError as e:
            raise not_found("VIBE", f"{self._vibe} --setup : {e}") from None
        dotenv.secure(self._dir / ".env")
        return Answer(r.returncode, "")

    def logout(self) -> Answer:
        self._write(None)
        return Answer(0, "")

    def probe(self, folder: Path) -> Probe:
        key = self._key()
        if not key:
            return Probe(False, "aucune clé Mistral n'est enregistrée pour cette instance")
        env = {k: v for k, v in os.environ.items() if k != VAR} | {"VIBE_HOME": str(self._dir)}
        with tempfile.TemporaryDirectory(prefix="debussy-vibe-probe-") as out:
            try:
                r = subprocess.run(
                    [self._vibe, *PROBE, "--output-dir", out],
                    capture_output=True,
                    text=True,
                    timeout=self._timeout,
                    stdin=subprocess.DEVNULL,
                    cwd=folder,
                    env=env,
                )
            except (OSError, subprocess.TimeoutExpired) as e:
                raise not_found("VIBE", clean(f"{self._vibe} -p : {e}", key)) from None
        said = Answer(r.returncode, clean(r.stdout, key), clean(r.stderr, key))
        return Probe(r.returncode == 0, "" if r.returncode == 0 else said.last, tuple(said.out.splitlines()))

    # ------------------------------------------------------------------------------------------------------------------ the key

    def _plan(self, key: str) -> str:
        """The plan Vibe cached for this key, `plan_type` as it wrote it (`chat`: the subscription, `api`, `mistral_code`), or "": a file
        read, no call to Mistral. Its entry is under the key's hash, and its age does not count: the type of a key does not change."""
        try:
            entries = json.loads((self._dir / CACHE).read_text(encoding="utf-8"))
            plan = entries[sha256(key.encode()).hexdigest()[:CACHE_HASH]]["payload"]["plan_type"]
        except OSError, ValueError, KeyError, TypeError:
            return ""
        return plan if isinstance(plan, str) else ""

    def _key(self) -> str:
        return dotenv.read(self._dir / ".env", VAR)

    def _write(self, key: str | None) -> None:
        dotenv.write(self._dir / ".env", VAR, key)


class KeyPrompt:
    """The login of a key: nothing runs, the key is what is awaited. It does not end on its own."""

    wants: Literal["code", "key"] = "key"
    url = CONSOLE_URL

    def __init__(self, vibe: Vibe):
        self._vibe = vibe

    def answer(self, secret: str) -> Answer:
        key = secret.strip()
        if not VALID.fullmatch(key):
            raise invalid("KEY", "ce n'est pas une clé : un seul mot, sans espace, guillemet ni #")
        self._vibe._write(key)
        try:
            with tempfile.TemporaryDirectory(prefix="debussy-vibe-login-") as empty:  # the run's folder: nothing in it to read
                tried = self._vibe.probe(Path(empty))
        except BaseException:
            self._vibe._write(None)
            raise
        if not tried.ok:
            self._vibe._write(None)
            return Answer(1, "", tried.why)
        return Answer(0, "")

    def ended(self) -> Answer | None:
        return None

    def cancel(self) -> None:
        return None


def clean(text: str, key: str) -> str:
    """What Vibe said, without the key it was given: a vibe that repeats it does not make Debussy repeat it."""
    return text.replace(key, "…") if key else text
