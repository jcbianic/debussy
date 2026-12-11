"""`debussy update notes` (card 455, T1): what the versions between two ask of the instance, read from the notes the package ships. The text is
for an agent; `--json` is the view. The world's Debussy runs 0.0.0 and ships the real `notes.toml`."""

import json

from debussy_cli import checkout

FROM, TO = "0.2.0", "0.3.0-nightly.1"


def test_it_says_the_range_and_gives_each_note_a_title_and_its_text(cli):
    r = cli("update", "notes", "--from", FROM, "--to", TO)
    assert r.exit_code == 0, r.output
    lines = r.stdout.splitlines()
    assert lines[0] == f"debussy {FROM} → {TO} : 2 notes"
    assert any(x.startswith(f"## {TO} · ") and "(carte 318)" in x for x in lines)
    assert "personas/<mot>.toml" in r.stdout and "cast.toml" in r.stdout


def test_between_two_versions_without_a_note_it_says_there_is_nothing_to_put_right(cli):
    r = cli("update", "notes", "--from", "0.0.1", "--to", "0.0.2")
    assert r.exit_code == 0 and "nothing to put right between 0.0.1 and 0.0.2" in r.stdout


def test_json_is_the_view(cli):
    j = json.loads(cli("update", "notes", "--from", FROM, "--to", TO, "--json").stdout)
    assert (j["since"], j["until"]) == (FROM, TO) and {n["version"] for n in j["notes"]} == {TO} and j["partial"]


def test_a_target_above_the_running_version_says_on_stderr_that_its_notes_are_not_readable_yet(cli):
    r = cli("update", "notes", "--from", FROM, "--to", TO)
    assert "0.0.0" in r.stderr and TO in r.stderr
    assert not cli("update", "notes", "--from", "0.0.0", "--to", "0.0.0").stderr


def test_a_bound_that_is_no_version_is_refused_naming_it(cli):
    r = cli("update", "notes", "--from", "demain")
    assert r.exit_code == 2 and "BAD_VERSION" in r.output


def test_the_help_of_update_lists_notes(cli):
    assert "notes" in cli("update", "--help").output
    assert checkout.update_app.info.help and "notes" in checkout.update_app.info.help


def test_an_update_that_wrote_nothing_has_no_hint_to_read_the_notes():
    from debussy.instance import Waiting
    from debussy_cli.checkout import moved

    assert not moved(Waiting(armed=True)) and moved(Waiting(armed=True, subjects=["Pin Debussy 0.2.0"])) and moved(Waiting(armed=False))
