"""`debussy account quota --harness vibe` (card 286), on a played Mistral (`world.mistral`, core/conftest.py): the month's allowance, read
at no cost; the key in no output."""

import json

KEY = "sk-good-1234abcd"
BUDGET = {"vibe_budget": {"usage_percentage": 42.0, "initial_budget": 510.0, "reset_at": "2027-01-01T00:00:00Z", "payg_enabled": False}}


def keyed(world) -> None:
    _ = world.accounts
    world.vibe_dir.mkdir(parents=True, exist_ok=True)
    (world.vibe_dir / ".env").write_text(f"MISTRAL_API_KEY={KEY}\n")


def test_the_month_is_said_with_its_share_its_level_and_its_reset(world, cli):
    keyed(world)
    world.mistral.serve("billing/budget", BUDGET)
    r = cli("account", "quota", "--harness", "vibe")
    assert r.exit_code == 0, r.output
    assert r.output.splitlines() == [
        "month 42% ok (allowed) resets 2027-01-01T00:00:00Z",
        "level ok",
        f"read {json.loads(cli('account', 'quota', '--harness', 'vibe', '--json').output)['reading']['seen_at']} by Mistral",
    ]
    assert KEY not in r.output


def test_fresh_reads_again_and_says_it_is_free(world, cli):
    keyed(world)
    world.mistral.serve("billing/budget", BUDGET)
    cli("account", "quota", "--harness", "vibe")
    before = len(world.mistral.calls)
    r = cli("account", "quota", "--harness", "vibe", "--fresh")
    assert r.exit_code == 0 and len(world.mistral.calls) == before + 1
    assert "Mistral Vibe: free" in cli("account", "quota", "--help").output


def test_a_key_without_allowance_and_a_403_are_said_in_words(world, cli):
    keyed(world)
    world.mistral.serve("billing/budget", {"vibe_budget": None})
    assert "billed by use: no allowance" in cli("account", "quota", "--harness", "vibe", "--fresh").output
    world.mistral.serve("billing/budget", {"detail": "Forbidden"}, 403)
    assert "usage not readable" in cli("account", "quota", "--harness", "vibe", "--fresh").output


def test_a_failed_reading_says_why_without_the_key_and_claude_is_unchanged(world, cli):
    keyed(world)
    world.mistral.serve("billing/budget", {"detail": KEY}, 500)
    r = cli("account", "quota", "--harness", "vibe", "--fresh")
    assert "failed" in r.output and "500" in r.output and KEY not in r.output and "pacing" not in r.output
    assert cli("account", "quota", "--harness", "x").exit_code != 0
