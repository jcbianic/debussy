"""Contract with the real Mistral Vibe the account's `--setup` relies on, skipped when it is not installed: under `VIBE_HOME` and
`VIBE_TEST_DISABLE_KEYRING=1`, the key Vibe persists goes to `<VIBE_HOME>/.env` (mode 0600), as the one reader of the kernel reads it, and
not to the Mac's keychain. The version is the pinned one: a Vibe that moved is a contract to read again, not a test to silence."""

import hashlib
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

from debussy.kernel import dotenv

PINNED = "3.1.4"  # docs/research/vibe-harnais.md
VIBE = shutil.which("vibe")
pytestmark = pytest.mark.skipif(VIBE is None, reason="Mistral Vibe is not installed")

PERSIST = """
from vibe.core.config import ProviderConfig
from vibe.setup.auth.api_key_persistence import persist_api_key
p = ProviderConfig(name="mistral", api_base="https://api.mistral.ai/v1", api_key_env_var="MISTRAL_API_KEY")
print(persist_api_key(p, "sk-contract-1234"))
"""


def interpreter() -> str:
    """The Python Vibe runs on: the shebang of its launcher."""
    assert VIBE is not None
    first = Path(VIBE).read_text().splitlines()[0]
    return first.removeprefix("#!").strip()


def test_the_pinned_version_is_the_installed_one():
    out = subprocess.run([str(VIBE), "--version"], capture_output=True, text=True, timeout=60).stdout
    assert re.search(rf"\b{re.escape(PINNED)}\b", out), f"vibe says {out.strip()!r}, pinned {PINNED}"


def test_with_the_keyring_switch_the_key_goes_to_the_file_of_vibe_home(tmp_path):
    env = {"VIBE_HOME": str(tmp_path), "VIBE_TEST_DISABLE_KEYRING": "1", "PATH": "/usr/bin:/bin"}
    r = subprocess.run([interpreter(), "-I", "-c", PERSIST], capture_output=True, text=True, env=env, timeout=60)
    assert r.returncode == 0 and r.stdout.strip() == "completed", r.stderr
    f = tmp_path / ".env"
    assert dotenv.read(f, "MISTRAL_API_KEY") == "sk-contract-1234"
    assert stat.S_IMODE(f.stat().st_mode) == 0o600


def test_the_plan_is_read_under_the_key_hashed_as_vibe_hashes_it():
    code = "from vibe.core.platform_auth._api_key import api_key_principal as p; print(p('sk-contract-1234'))"
    r = subprocess.run([interpreter(), "-I", "-c", code], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == hashlib.sha256(b"sk-contract-1234").hexdigest()[:32]
