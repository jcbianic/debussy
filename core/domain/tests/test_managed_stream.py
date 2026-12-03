"""managed_stream: what the platform's event stream, as the pump writes it, says of a run, read purely (card 334, T4)."""

from pathlib import Path

import pytest

from debussy.session.managed_stream import parse_managed
from debussy.session.trace import Call, Edit

FIXTURES = Path(__file__).parent / "fixtures" / "managed"


def read(name: str):
    return parse_managed((FIXTURES / f"{name}.jsonl").read_text().splitlines())


@pytest.mark.proves("334:C5")
def test_a_simple_turn_gives_its_say_its_cost_its_tokens_and_its_native_id():
    r = read("simple")
    assert r.native == "sesn_01"
    assert [(s.kind, s.text) for s in r.steps] == [("say", "Bonjour !")]
    assert r.trace.says == ("Bonjour !",)
    assert (r.summary.cost, r.summary.error, r.summary.result, r.summary.per_run) == (0.12, False, "Bonjour !", False)
    assert r.why == ""
    assert (r.trace.usage.used, r.trace.usage.window) == (420, 0)  # input, cache and output of the last request


@pytest.mark.proves("334:C5")
def test_tools_come_in_claude_codes_names_with_their_results_and_the_last_cost_wins():
    r = read("tools")
    assert [c.name for c in r.trace.calls] == ["Bash", "Write", "debussy"]
    assert r.trace.calls[0] == Call("Bash", "ls", "a.py", True)
    assert r.trace.calls[1].ok is False and r.trace.calls[1].output == "boom"
    assert r.trace.calls[2].arg.startswith('{"argv"') and r.trace.calls[2].output == "carte 3"
    assert r.trace.edits == (Edit("/w/x.md", "", "salut"),)
    assert r.trace.order == "sttts"
    assert [s.kind for s in r.steps] == ["say", "tool", "tool", "tool", "say"]
    assert r.summary.cost == 0.40


@pytest.mark.proves("334:C7")
def test_a_budget_reached_is_a_failure_with_its_reason_in_french():
    r = read("budget")
    assert r.summary.error is True and r.summary.cost == 10.0
    assert "budget de session atteint" in r.why and r.summary.result == r.why


@pytest.mark.proves("334:C6")
def test_an_interrupted_run_is_not_a_failure():
    r = read("interrupted")
    assert r.summary.error is False and r.why == "interrompu"


def test_an_event_read_twice_counts_once_and_what_is_unknown_is_left_out():
    r = read("duplicates")
    assert [s.text for s in r.steps if s.kind == "say"] == ["Une seule fois."]
    assert len(r.trace.calls) == 1
    assert r.trace.usage.used == 15


def test_a_session_that_exhausted_its_retries_fails_without_the_pump_saying_so():
    r = read("retries")
    assert r.summary.error is True and "nouvelles tentatives" in r.why


def test_the_pump_s_own_failure_is_read_as_its_message():
    r = read("pump-failed")
    assert r.summary.error is True and r.why == "la plateforme a terminé la session en erreur"


def test_a_stream_that_has_just_begun_has_nothing_yet():
    r = parse_managed([])
    assert (r.native, r.steps, r.why, r.summary.cost, r.summary.error) == ("", (), "", None, False)
