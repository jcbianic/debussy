"""vibe_stream: what Vibe's `--output streaming` and `export.json` say of a run, read purely.

The fixtures of `derive-du-code/` were written by hand from the installed code (3.1.4), not observed; those beside it were."""

import json
from pathlib import Path

from debussy.session.trace import Call, Edit
from debussy.session.vibe_stream import parse_vibe

FIXTURES = Path(__file__).parent / "fixtures" / "vibe"
DERIVED = FIXTURES / "derive-du-code"


def read(folder: Path, *, export: bool = True):
    lines = (folder / "stdout.jsonl").read_text().splitlines()
    given = json.loads((folder / "export.json").read_text()) if export else None
    return parse_vibe(lines, given)


def test_a_new_run_is_summed_up_with_its_cost_and_its_native_id():
    r = read(DERIVED / "new-run")
    assert r.native == "5b0f6d0e-7f0a-4c61-9a52-0d3c1f6e2a11"
    assert (r.summary.cost, r.summary.turns, r.summary.error, r.summary.result) == (0.0123, 2, False, "Bonjour !")
    assert r.summary.per_run is True
    assert r.summary.models == ()  # Vibe does not split a run's usage by model
    assert [(s.kind, s.text) for s in r.steps] == [("say", "Bonjour !")]
    assert r.trace.says == ("Bonjour !",)


def test_a_resumed_run_costs_what_it_cost_alone():
    r = read(DERIVED / "resume")
    assert r.native == read(DERIVED / "new-run").native  # the same session
    assert r.summary.cost == 0.0041 and r.summary.per_run is True


def test_a_run_that_is_still_going_has_no_cost_yet_but_its_id():
    r = read(DERIVED / "new-run", export=False)
    assert r.native == "5b0f6d0e-7f0a-4c61-9a52-0d3c1f6e2a11"
    assert r.summary.cost is None and r.summary.per_run is True and r.summary.error is False
    assert r.steps[0].text == "Bonjour !"


def test_a_run_ended_by_sigterm_is_not_an_error():
    r = read(DERIVED / "sigterm")
    assert r.summary.error is False and r.summary.cost == 0.0007


def test_a_refused_key_is_an_error_with_its_message_and_still_gives_the_id():
    r = read(FIXTURES / "refused-key")  # observed, not derived
    assert r.summary.error is True
    assert "Invalid API key" in r.summary.result
    assert r.native == "eee9c594-2e06-21b5-9529-3b5d3e08cc22"
    assert r.steps == ()  # the user's turn is not something the run said


def test_a_run_with_no_key_has_no_id():
    r = parse_vibe([], json.loads((FIXTURES / "no-key" / "export.json").read_text()))
    assert r.native == "" and r.summary.error is True


def test_tools_are_read_in_claude_names_with_their_outputs_and_edits():
    r = read(DERIVED / "tools")
    assert [c.name for c in r.trace.calls] == ["Bash", "Write", "Edit", "Read", "Skill", "Bash"]
    assert r.trace.calls[0] == Call("Bash", "ls -1", "a.txt\nb.txt\n", True)
    assert r.trace.calls[4].skill == "tdd"
    assert r.trace.calls[5].ok is False
    assert r.trace.edits == (Edit("/work/notes.md", "", "# Notes\n"), Edit("/work/a.txt", "foo", "bar"))
    assert r.trace.order == "s" + "t" * 6 + "s"
    assert [s.kind for s in r.steps] == ["say", *["tool"] * 6, "say"]
    assert r.steps[1].text.startswith("Bash ")


def test_vibe_says_nothing_of_its_tools_context_or_models_so_nothing_is_judged():
    t = read(DERIVED / "tools").trace
    assert t.init.seen is False
    assert (t.usage.used, t.usage.window) == (0, 0)


def test_the_last_version_of_an_entry_wins():
    first = {
        "type": "message",
        "id": "m",
        "sessionId": "S",
        "role": "assistant",
        "generationStatus": "in_progress",
        "content": [{"type": "text", "text": "Bon"}],
    }
    last = {**first, "generationStatus": "completed", "content": [{"type": "text", "text": "Bonjour"}]}
    r = parse_vibe([json.dumps(first), "pas du json", json.dumps(last)], None)
    assert r.trace.says == ("Bonjour",)
