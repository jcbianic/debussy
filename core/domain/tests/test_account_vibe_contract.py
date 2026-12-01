"""Contract with the real Mistral Vibe the account's `--setup` relies on, skipped when it is not installed: under `VIBE_HOME` and
`VIBE_TEST_DISABLE_KEYRING=1`, the key Vibe persists goes to `<VIBE_HOME>/.env` (mode 0600), as the one reader of the kernel reads it, and
not to the Mac's keychain. The version is the pinned one: a Vibe that moved is a contract to read again, not a test to silence."""

import hashlib
import json
import re
import shutil
import stat
import subprocess
from pathlib import Path
from typing import Any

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


# --- billing/budget (card 286, ticket 1): the fixtures against Vibe's own models ---

BILLING = Path(__file__).parent / "fixtures" / "vibe" / "billing"
BILLING_DERIVED = Path(__file__).parent / "fixtures" / "vibe" / "derive-du-code" / "billing"

PARSE_BILLING = """
import json, sys
from vibe.app_server._billing import BudgetResult, SubscriptionResult
kind, path = sys.argv[1:3]
text = open(path).read()
model = BudgetResult if kind == "budget" else SubscriptionResult
print(model.model_validate_json(text).model_dump_json())
"""


def parse_billing(kind: str, path: Path) -> dict[str, Any]:
    r = subprocess.run([interpreter(), "-I", "-c", PARSE_BILLING, kind, str(path)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    parsed: dict[str, Any] = json.loads(r.stdout)
    return parsed


def test_the_observed_budget_is_a_percentage_from_0_to_100_with_a_utc_reset():
    detail = parse_billing("budget", BILLING / "chat" / "budget.json")["vibe_budget"]
    assert detail["initial_budget"] > 0
    assert 0 <= detail["usage_percentage"] <= 100, "read as 0-100: a 0-1 reading would not exceed 1"
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", detail["reset_at"])
    assert detail["payg_enabled"] in (True, False, None)


def test_the_observed_subscription_validates_against_vibe():
    assert parse_billing("subscription", BILLING / "chat" / "subscription.json")["plan_name"] == "TEAM"


@pytest.mark.parametrize("name", sorted(p.name for p in BILLING_DERIVED.iterdir()) if BILLING_DERIVED.is_dir() else [])
def test_every_derived_budget_validates_against_vibe(name):
    folder = BILLING_DERIVED / name
    if name == "denied":  # a 403 is read by its status alone: the body is never parsed
        assert (folder / "budget.status").read_text().strip() == "403"
        return
    parse_billing("budget", folder / "budget.json")
    if (folder / "subscription.json").exists():
        parse_billing("subscription", folder / "subscription.json")


def test_payg_null_budget_falls_back_on_the_subscription():
    assert parse_billing("budget", BILLING_DERIVED / "chat-payg-null" / "budget.json")["vibe_budget"]["payg_enabled"] is None
    assert parse_billing("subscription", BILLING_DERIVED / "chat-payg-null" / "subscription.json")["vibe_payg_enabled"] is True


def test_no_allowance_is_a_null_budget_or_a_zero_initial_budget():
    assert parse_billing("budget", BILLING_DERIVED / "api" / "budget.json")["vibe_budget"] is None
    assert parse_billing("budget", BILLING_DERIVED / "no-allowance" / "budget.json")["vibe_budget"]["initial_budget"] <= 0
