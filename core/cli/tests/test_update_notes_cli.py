"""`debussy update notes` (card 455, T1): what the versions between two ask of the instance, read from the notes the package ships. The text is
for an agent; `--json` is the view. The world's Debussy runs 0.0.0 and ships the real `notes.toml`."""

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


def test_the_help_of_update_lists_notes(cli):
    assert "notes" in cli("update", "--help").output
    assert checkout.update_app.info.help and "notes" in checkout.update_app.info.help
