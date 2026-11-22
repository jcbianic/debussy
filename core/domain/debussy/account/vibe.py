"""vibe: the Mistral Vibe account, behind the port (provider.py). Vibe has no command of its own to say who is logged in, to log in or out
(`docs/research/vibe-harnais.md`, Q4): the account is the key `MISTRAL_API_KEY` in `<vibe_dir>/.env`, the instance's folder (`VIBE_HOME`).
Identity, plan and end date are not said: Vibe does not say them. The only file of the module that writes a key.

    vibe = Vibe("vibe", vibe_dir)    the folder is made at the first key written; never `~/.vibe`
    vibe.status()                    the key present or not, its last four characters (`.env` is the source)
    prompt = vibe.login()            the address of the console where a key is made (CONSOLE_URL), waiting for the key
    prompt.answer(key)               the key written (atomically, mode 0600, the other lines kept), then tried by `probe`: a key Vibe
                                     refuses is taken out again, and the answer is a failure
    vibe.logout()                    the key's line taken out of the file, the others kept
    vibe.probe(folder)               the smallest `vibe -p` (one turn, a few tokens, no tool), run in `folder`, empty, under VIBE_HOME and
                                     without the shell's own key; its export goes to a folder that is then removed

The key is in the file and in memory for as long as it takes to write it. It is not in `Status` (its last four characters are), in an
`Answer`, a `Probe` or an error: whatever Vibe says is cleaned of it first. A vibe that cannot start or does not end in time is
NOT_FOUND (`VIBE`)."""

from __future__ import annotations

import contextlib
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Literal

from debussy.account.provider import Answer, Probe, Status
from debussy.kernel.errors import invalid, not_found

CONSOLE_URL = "https://console.mistral.ai/api-keys"
VAR = "MISTRAL_API_KEY"
TIMEOUT = 60.0  # a turn of the model, not a local command
VALID = re.compile(r"[^\s'\"#\\]{1,200}")  # one word a line of a `.env` holds as it is
HINT_FROM = 12  # a key shorter than this is not hinted at: four characters would be a third of it
PROBE = ("-p", "ping", "--max-turns", "1", "--max-tokens", "20", "--enabled-tools", "none", "--output", "json")


class Vibe:
    def __init__(self, vibe: str, folder: Path, *, timeout: float = TIMEOUT):
        self._vibe, self._dir, self._timeout = vibe, folder, timeout

    def status(self) -> Status:
        key = self._key()
        if not key:
            return Status(logged_in=False)
        return Status(logged_in=True, method="api_key", provider="mistral", hint=key[-4:] if len(key) >= HINT_FROM else "", source=".env")

    def login(self) -> KeyPrompt:
        return KeyPrompt(self)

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

    def _key(self) -> str:
        """The key as Vibe reads it from the file: the last line that sets it, quotes and `export` dropped; "" none."""
        key = ""
        for line in self._lines():
            if (m := setting(line)) is not None:
                key = m
        return key

    def _lines(self) -> list[str]:
        try:
            return (self._dir / ".env").read_text().splitlines()
        except OSError, UnicodeDecodeError:
            return []

    def _write(self, key: str | None) -> None:
        """The file replaced whole, in mode 0600, with the key's line set (`key`) or taken out (None) and every other line as it was."""
        lines: list[str] = []
        placed = key is None
        for line in self._lines():
            if setting(line) is None:
                lines.append(line)
            elif not placed:  # the first line that set it keeps its place; a second one, shadowing it, goes
                lines.append(f"{VAR}={key}")
                placed = True
        if not placed:
            lines.append(f"{VAR}={key}")
        text = "".join(f"{line}\n" for line in lines)
        self._dir.mkdir(parents=True, exist_ok=True)
        target = self._dir / ".env"
        if key is None and not target.exists():
            return
        tmp = self._dir / f".env.{os.getpid()}.tmp"
        try:
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, target)
        finally:
            with contextlib.suppress(OSError):
                tmp.unlink()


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


def setting(line: str) -> str | None:
    """The value a line of a `.env` gives to MISTRAL_API_KEY (quotes and `export` dropped); None when it gives it to nothing else."""
    s = line.strip().removeprefix("export ").lstrip()
    name, eq, value = s.partition("=")
    if not eq or name.strip() != VAR:
        return None
    return value.strip().strip("\"'")


def clean(text: str, key: str) -> str:
    """What Vibe said, without the key it was given: a vibe that repeats it does not make Debussy repeat it."""
    return text.replace(key, "…") if key else text
