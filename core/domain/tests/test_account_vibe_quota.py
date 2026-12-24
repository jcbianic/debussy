"""The Mistral Vibe quota (card 286, ADR 0020 D12 amended): the month's allowance read from `GET billing/budget` with the instance's key,
on the fixtures of the contract (`fixtures/vibe/billing`, observed; `derive-du-code/billing`, built from Vibe's code). Mistral is played
by `FakeMistral` (core/conftest.py), which sends back the `Authorization` header it was given: a key that leaked would be found."""

import hashlib
import json
import logging
from pathlib import Path

import pytest

from debussy.account.vibe import Vibe
from debussy.kernel.errors import DomainError

FIXTURES = Path(__file__).parent / "fixtures" / "vibe"
OBSERVED, BUILT = FIXTURES / "billing", FIXTURES / "derive-du-code" / "billing"
KEY = "sk-good-1234abcd"


def keyed(world, key: str = KEY) -> None:
    _ = world.accounts
    world.vibe_dir.mkdir(parents=True, exist_ok=True)
    (world.vibe_dir / ".env").write_text(f"MISTRAL_API_KEY={key}\n")


def cached(world, plan_type: str, key: str = KEY) -> None:
    """The plan Vibe cached of /whoami for the key (`whoami_cache.json`)."""
    entry = {"format": 3, "stored_at_timestamp": 1, "payload": {"plan_type": plan_type, "plan_name": "X"}}
    (world.vibe_dir / "whoami_cache.json").write_text(json.dumps({hashlib.sha256(key.encode()).hexdigest()[:32]: entry}))


def serve(world, case: Path, *, only: tuple[str, ...] = ("budget", "subscription")) -> None:
    """The played Mistral answers what a fixture folder holds (`<name>.json`, and `<name>.status` when it is not 200)."""
    for name in only:
        body = case / f"{name}.json"
        if body.exists():
            status = case / f"{name}.status"
            world.mistral.serve(f"billing/{name}", json.loads(body.read_text()), int(status.read_text()) if status.exists() else 200)


def month(world):
    """The quota of Vibe as the probe reads it now (the key is in the folder, the plan is not cached unless the test did)."""
    keyed(world)
    return world.accounts.probe(force=True, harness="vibe")


def window(q):
    assert q.reading is not None and len(q.reading.windows) == 1
    return q.reading.windows[0]


def test_a_chat_key_has_a_month_window_with_its_share_used(world):
    serve(world, OBSERVED / "chat")
    q = month(world)
    w = window(q)
    assert (w.kind, w.status, w.level, w.beyond) == ("month", "allowed", "ok", "refused")
    assert w.used == pytest.approx(0.07514228843333333)  # usage_percentage 7.51 on 0 to 100
    assert w.resets_at == "2027-01-01T00:00:00Z" and w.target is None and w.pace == "unknown"
    assert q.reading is not None and q.reading.source == "provider" and q.reading.blank == "" and q.problem == ""


def budget(world, used: float, *, payg: bool | None = False, initial: float = 510.0, reset: str | None = "2027-01-01T00:00:00Z") -> None:
    held = {"usage_percentage": used, "initial_budget": initial, "currency": "EUR", "reset_at": reset, "payg_enabled": payg}
    world.mistral.serve("billing/budget", {"vibe_budget": held})


def test_88_percent_is_to_watch_and_90_is_bad(world):
    budget(world, 88.0)
    w = window(month(world))
    assert (w.used, w.level, w.status) == (0.88, "warn", "allowed")
    budget(world, 90.0)
    assert window(world.accounts.probe(force=True, harness="vibe")).level == "bad"


def test_past_100_percent_with_payg_is_to_watch_and_nothing_is_closed(world):
    serve(world, BUILT / "payg")
    q = month(world)
    w = window(q)
    assert (w.used, w.level, w.status, w.beyond) == (1.12, "warn", "allowed", "billed")
    assert q.closed is None and q.level == "warn"


def test_100_percent_without_payg_is_bad_and_closes_the_quota_until_its_reset(world):
    serve(world, BUILT / "full")
    q = month(world)
    w = window(q)
    assert (w.used, w.level, w.status, w.beyond) == (1.0, "bad", "rejected", "refused")
    assert q.closed is not None and (q.closed.kind, q.closed.until) == ("month", "2027-01-01T00:00:00Z")


def test_payg_not_said_is_read_in_the_subscription(world):
    serve(world, BUILT / "chat-payg-null")  # vibe_payg_enabled: true
    assert window(month(world)).beyond == "billed"
    assert [p for p, _ in world.mistral.calls] == ["billing/budget", "billing/subscription"]


def test_payg_not_said_and_a_subscription_that_fails_is_off(world):
    world.mistral.serve("billing/budget", json.loads((BUILT / "chat-payg-null" / "budget.json").read_text()))
    world.mistral.serve("billing/subscription", {"detail": "boom"}, 500)
    q = month(world)
    assert window(q).beyond == "refused" and q.problem == ""


def test_a_reset_in_another_zone_is_stamped_in_utc_and_none_is_empty(world):
    budget(world, 10.0, reset="2027-01-01T01:00:00+01:00")
    assert window(month(world)).resets_at == "2027-01-01T00:00:00Z"
    budget(world, 10.0, reset=None)
    assert window(world.accounts.probe(force=True, harness="vibe")).resets_at == ""


def test_a_key_of_the_api_plan_is_billed_and_mistral_is_not_asked(world):
    keyed(world)
    cached(world, "api")
    serve(world, OBSERVED / "chat")
    q = world.accounts.probe(force=True, harness="vibe")
    assert q.reading is not None and (q.reading.windows, q.reading.blank) == ([], "billed")
    assert world.mistral.calls == [] and q.level == "neutral"


def test_no_allowance_is_billed(world):
    serve(world, BUILT / "no-allowance")
    q = month(world)
    assert q.reading is not None and (q.reading.windows, q.reading.blank) == ([], "billed")
    serve(world, BUILT / "api")  # vibe_budget: null
    q = world.accounts.probe(force=True, harness="vibe")
    assert q.reading is not None and q.reading.blank == "billed"


def test_a_403_is_denied_whatever_its_body_says(world):
    serve(world, BUILT / "denied")
    q = month(world)
    assert q.reading is not None and (q.reading.windows, q.reading.blank) == ([], "denied") and q.problem == ""


def test_no_key_is_an_empty_reading_and_asks_nothing(world):
    _ = world.accounts
    q = world.accounts.probe(force=True, harness="vibe")
    assert q.reading is not None and (q.reading.windows, q.reading.blank) == ([], "") and world.mistral.calls == []


def test_a_failure_says_the_problem_and_the_reading_before_stays(world):
    serve(world, OBSERVED / "chat")
    assert window(month(world)).used == pytest.approx(0.0751, abs=1e-4)
    world.mistral.serve("billing/budget", {"detail": "boom"}, 500)
    q = world.accounts.probe(force=True, harness="vibe")
    assert "500" in q.problem and window(q).used == pytest.approx(0.0751, abs=1e-4)


@pytest.mark.parametrize("body", ["not json", "[1]", '{"vibe_budget": {"initial_budget": 5}}', '{"vibe_budget": "x"}'])
def test_an_unreadable_body_is_a_problem(world, body):
    world.mistral.serve("billing/budget", body)
    q = month(world)
    assert q.problem.startswith("le quota Mistral n'a pas pu être lu")


def test_a_slow_mistral_is_a_problem_after_the_timeout(world):
    world.mistral.serve("billing/budget", {"vibe_budget": None})
    world.mistral.delay = 1.0
    keyed(world)
    with pytest.raises(DomainError) as e:
        Vibe("vibe", world.vibe_dir, api=world.mistral.url, api_timeout=0.05).measure()
    assert e.value.code == "MISTRAL" and "à temps" in e.value.why


def test_a_mistral_that_does_not_answer_is_a_problem(world):
    keyed(world)
    with pytest.raises(DomainError) as e:
        Vibe("vibe", world.vibe_dir, api="http://127.0.0.1:9/v1").measure()
    assert e.value.code == "MISTRAL" and KEY not in e.value.why


def test_measuring_runs_no_vibe_and_adds_no_session(world):
    serve(world, OBSERVED / "chat")
    _ = world.accounts
    before = (world.vibe_said(), len(world.sessions.find()))
    month(world)
    assert (world.vibe_said(), len(world.sessions.find())) == before


def test_the_key_is_in_the_header_alone_and_nowhere_else(world, caplog):
    """The played Mistral sends the header back in every body, error ones included: the key must be in none of what comes out."""
    caplog.set_level(logging.DEBUG)
    world.mistral.serve(
        "billing/budget", {"vibe_budget": {"usage_percentage": 5, "initial_budget": 5, "reset_at": None, "payg_enabled": None}}
    )
    world.mistral.serve("billing/subscription", {"vibe_payg_enabled": False})
    q = month(world)
    assert world.mistral.calls == [("billing/budget", f"Bearer {KEY}"), ("billing/subscription", f"Bearer {KEY}")]
    world.mistral.serve("billing/budget", {"detail": "bad"}, 500)
    failed = world.accounts.probe(force=True, harness="vibe")
    row = world.ledger.db.execute("SELECT * FROM quota_probe WHERE harness = 'vibe'").fetchall()
    for seen in (q.model_dump_json(), failed.model_dump_json(), caplog.text, repr(row)):
        assert KEY not in seen


def test_a_failure_reads_the_status_and_never_the_body(world):
    world.mistral.serve("billing/budget", {"detail": "your key is " + KEY}, 500)
    q = month(world)
    assert q.problem and KEY not in q.problem and "your key" not in q.problem


@pytest.mark.proves("463:C3")
def test_a_setup_that_connects_forgets_the_failed_probe(world):
    serve(world, OBSERVED / "chat")
    month(world)
    world.mistral.serve("billing/budget", {"detail": "boom"}, 500)
    assert "500" in world.accounts.probe(force=True, harness="vibe").problem
    world.vibe(setup_key=KEY)
    world.accounts.setup(harness="vibe")
    assert world.accounts.quota(harness="vibe").problem == ""
