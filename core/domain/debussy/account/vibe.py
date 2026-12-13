"""vibe: the Mistral Vibe account, behind the port (provider.py). Vibe has no command of its own to say who is logged in, to log in or out
(`docs/research/vibe-harnais.md`, Q4): the account is the key `MISTRAL_API_KEY` in `<vibe_dir>/.env`, the instance's folder (`VIBE_HOME`).
Identity and end date are not said: Vibe does not say them. The plan is read from the file Vibe keeps of its own /whoami
(`whoami_cache.json`, under the key's hash), never asked of Mistral: empty until Vibe has run. The only file of the module that writes a key.

    vibe = Vibe("vibe", vibe_dir)    the folder is made at the first key written; never `~/.vibe` but by `machine` and `adopt` (below)
    vibe.status()                    the key present or not, its last four characters (`.env` is the source), its plan if Vibe cached it
    prompt = vibe.login()            the address of the console where a key is made (CONSOLE_URL), waiting for the key
    prompt.answer(key)               the key written (atomically, mode 0600, the other lines kept), then tried by `probe`: a key Vibe
                                     refuses is taken out again, and the answer is a failure
    vibe.setup()                     `vibe --setup` run in the caller's terminal, waited for, under VIBE_HOME and VIBE_TEST_DISABLE_KEYRING=1 (the
                                     key goes to the file, not the Mac's keychain), without the shell's key nor any other `VIBE_*`; the file
                                     then put back in mode 0600
    vibe.machine()                   what this machine has: the key of `<home>/.vibe/.env`, else the injected `MISTRAL_API_KEY`, as its last four
                                     characters, its source and the plan Vibe cached for it; read each time, kept nowhere, the keychain never
    vibe.adopt()                     that key copied into the instance's `.env` (0600) and tried as a pasted one: a prompt already ended; the machine's
                                     file is never written, a refused key is not kept
    vibe.logout()                    the key's line taken out of the file, the others kept
    vibe.measure()                   the month's allowance, read from Mistral (`GET billing/budget`, and `billing/subscription` when
                                     payg is not said), with the key in the `Authorization` header alone and no process: it spends nothing.
                                     Never asked for a key whose cached plan is `api`: that has no allowance (ADR 0020 D12 amended)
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
import urllib.error
import urllib.request
from collections.abc import Mapping
from hashlib import sha256
from pathlib import Path
from typing import Any, Literal

from debussy.account.model import QuotaWindow
from debussy.account.provider import About, Answer, Measure, Probe, Status
from debussy.kernel import clock, dotenv
from debussy.kernel.errors import invalid, not_found

API = "https://api.mistral.ai/v1"  # `DEBUSSY_MISTRAL_API` replaces it (the tests, the e2e: a played Mistral)
API_TIMEOUT = 5.0
PERCENT = 100.0  # `usage_percentage` is 0 to 100 (observed, card 286 T1): the one place the unit is held
HTTP_FORBIDDEN = 403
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

    def __init__(
        self,
        vibe: str,
        folder: Path,
        *,
        timeout: float = TIMEOUT,
        api: str = API,
        api_timeout: float = API_TIMEOUT,
        home: Path | None = None,
        env: Mapping[str, str] | None = None,
    ):
        """`home`, `env`: this machine's home folder and environment, which `machine` and `adopt` read (none: nothing is found there)."""
        self._vibe, self._dir, self._timeout = vibe, folder, timeout
        self._home, self._env = home, env or {}
        self._api, self._api_timeout = api.rstrip("/"), api_timeout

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

    def machine(self) -> Status:
        key, source = self._found()
        if not key:
            return Status(logged_in=False)
        return Status(
            logged_in=True,
            method="api_key",
            provider="mistral",
            plan=self._plan(key, self._machine_dir()),
            hint=key[-4:] if len(key) >= HINT_FROM else "",
            source=source,
        )

    def adopt(self) -> Done:
        key, _ = self._found()
        if not key:
            raise invalid("NOTHING_FOUND", "aucune clé Mistral n'a été trouvée sur cette machine")
        before = self._key()  # a key of the machine refused does not take away the one the instance already has
        try:
            answer = KeyPrompt(self).answer(key)
        except BaseException:
            self._write(before or None)
            raise
        if answer.code != 0:
            self._write(before or None)
        return Done(answer)

    def _machine_dir(self) -> Path | None:
        return self._home / ".vibe" if self._home is not None else None

    def _found(self) -> tuple[str, str]:
        """The key this machine has and where it is read from: the file first, then the environment. The keychain is never read."""
        folder = self._machine_dir()
        if folder is not None and (key := dotenv.read(folder / ".env", VAR)):
            return key, "~/.vibe/.env"
        return (key, VAR) if (key := self._env.get(VAR, "").strip()) else ("", "")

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

    def measure(self) -> Measure:
        """The month's allowance: one `month` window; none (`blank`) for a key with no allowance (`billed`) or that may not read it
        (`denied`, a 403, read from the status alone as Vibe does). A reading that failed is MISTRAL, said without the key."""
        key = self._key()
        if not key:
            return Measure()
        if self._plan(key) == "api":
            return Measure(blank="billed", source="provider")
        try:
            budget = self._get("billing/budget", key)
            if budget is None:
                return Measure(blank="denied", source="provider")
            held = budget.get("vibe_budget")
            if held is not None and not isinstance(held, dict):
                raise ValueError("vibe_budget")
            if held is None or not _number(held.get("initial_budget"), 0) > 0:
                return Measure(blank="billed", source="provider")
            used = _number(held.get("usage_percentage"), None)
            if used is None:
                raise ValueError("usage_percentage")
            payg = held.get("payg_enabled")
            if payg is None:
                payg = self._payg(key)
            reset = held.get("reset_at")
            resets_at = clock.restamped(reset) if isinstance(reset, str) and reset else ""
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, AttributeError, TypeError) as e:
            raise not_found("MISTRAL", clean(f"le quota Mistral n'a pas pu être lu : {_why(e)}", key)) from None
        used = max(0.0, used) / PERCENT
        window = QuotaWindow(
            kind="month",
            used=used,
            resets_at=resets_at,
            status="rejected" if used >= 1 and not payg else "allowed",
            beyond="billed" if payg else "refused",
        )
        return Measure(windows=(window,), source="provider")

    def _payg(self, key: str) -> bool:
        """Whether payg is on, when the budget does not say: `billing/subscription`; Vibe's own rule: a failure is off."""
        try:
            return bool((self._get("billing/subscription", key) or {}).get("vibe_payg_enabled"))
        except urllib.error.URLError, TimeoutError, OSError, ValueError, AttributeError:
            return False

    def _get(self, path: str, key: str) -> dict[str, Any] | None:
        """`GET <api>/<path>` with the key in the `Authorization` header alone: its JSON object; None for a 403 (the status says all, the
        body is not read); another status or a body that is no object raises."""
        request = urllib.request.Request(f"{self._api}/{path}", headers={"Authorization": f"Bearer {key}"})
        try:
            with urllib.request.urlopen(request, timeout=self._api_timeout) as r:
                body = json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == HTTP_FORBIDDEN:
                return None
            raise
        if not isinstance(body, dict):
            raise ValueError("la réponse n'est pas un objet")
        return body

    # ------------------------------------------------------------------------------------------------------------------ the key

    def _plan(self, key: str, folder: Path | None = None) -> str:
        """The plan Vibe cached for this key, `plan_type` as it wrote it (`chat`: the subscription, `api`, `mistral_code`), or "": a file
        read, no call to Mistral. Its entry is under the key's hash, and its age does not count: the type of a key does not change."""
        try:
            entries = json.loads(((folder or self._dir) / CACHE).read_text(encoding="utf-8"))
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


class Done:
    """The login of a machine's key, already made: what it came to is known when it is handed out."""

    wants: Literal["code", "key"] = "key"
    url = ""

    def __init__(self, answer: Answer):
        self._answer = answer

    def answer(self, secret: str) -> Answer:
        return self._answer

    def ended(self) -> Answer:
        return self._answer

    def cancel(self) -> None:
        return None


def _number(value: object, default: float | None) -> Any:
    """A number the way JSON says it (a bool is not one), else `default`."""
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else default


def _why(e: BaseException) -> str:
    """What went wrong, in a word: the status Mistral answered, or the kind of failure; never its body."""
    if isinstance(e, urllib.error.HTTPError):
        return f"Mistral a répondu {e.code}"
    if isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError):
        return "Mistral n'a pas répondu à temps"
    if isinstance(e, urllib.error.URLError):
        return "Mistral n'est pas joignable"
    return "la réponse de Mistral est illisible"


def clean(text: str, key: str) -> str:
    """What Vibe said, without the key it was given: a vibe that repeats it does not make Debussy repeat it."""
    return text.replace(key, "…") if key else text
