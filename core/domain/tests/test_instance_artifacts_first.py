"""Card 556 (T2): the instance's `[artifacts] first` in `debussy.toml`, read at each ask and never a reason to stop Debussy."""

import pytest

from debussy.kernel.instance import artifacts_first, read

HEAD = '[instance]\nid = "a"\nname = "A"\nversion = "0.1.0"\n'


def folder_of(tmp_path, tail=""):
    (tmp_path / "debussy.toml").write_text(HEAD + tail)
    return tmp_path


def test_no_table_gives_an_empty_list_without_problem(tmp_path):
    x = artifacts_first(folder_of(tmp_path))
    assert (x.first, x.problem) == ([], "")


def test_a_list_is_read_as_written_a_duplicate_once(tmp_path):
    x = artifacts_first(folder_of(tmp_path, '[artifacts]\nfirst = ["walkthrough", "review", "walkthrough"]'))
    assert (x.first, x.problem) == (["walkthrough", "review"], "")


@pytest.mark.parametrize(
    "tail",
    ["[[artifacts]]\nfirst = 1", '[artifacts]\nfirst = "review"', "[artifacts]\nfirst = [1]", '[artifacts]\nlast = ["a"]', "[artifacts\n"],
)
def test_an_unreadable_list_gives_nothing_and_says_why(tmp_path, tail):
    x = artifacts_first(folder_of(tmp_path, tail))
    assert x.first == [] and "artifacts" in x.problem


def test_a_missing_file_gives_nothing(tmp_path):
    assert artifacts_first(tmp_path).first == []


def test_a_broken_artifacts_table_does_not_stop_the_instance_from_reading(tmp_path):
    assert read(folder_of(tmp_path, '[artifacts]\nlast = ["a"]')).id == "a"
