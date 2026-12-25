"""`[routines] live` of `debussy.toml` (card 670, ADR 0015): the most cards a board may have alive for a routine that arms to open one,
read at each ask, never raising: what does not read is no bound, and says why."""

import pytest

from debussy.kernel.instance import routines_live


def read(tmp_path, text):
    (tmp_path / "debussy.toml").write_text(text)
    return routines_live(tmp_path)


def test_the_bound_is_read_from_the_file_at_each_ask(tmp_path):
    assert (read(tmp_path, "[routines]\nlive = 20\n").live, read(tmp_path, "[routines]\nlive = 999\n").live) == (20, 999)
    assert read(tmp_path, "[routines]\nlive = 1\n").problem == ""


@pytest.mark.parametrize(
    "text",
    [
        "",
        "[routines]\n",
        "[routines]\nlive = 0\n",
        "[routines]\nlive = 1000\n",
        "[routines]\nlive = true\n",
        '[routines]\nlive = "20"\n',
        "[routines]\nlive = 20\nmax = 3\n",
        "routines = 3\n",
        "[routines\n",
    ],
)
def test_what_does_not_read_is_no_bound_and_says_which_key(tmp_path, text):
    found = read(tmp_path, text)
    assert found.live == 0 and "[routines] live" in found.problem


def test_an_instance_with_no_file_has_no_bound(tmp_path):
    found = routines_live(tmp_path)
    assert found.live == 0 and "[routines] live" in found.problem


def test_a_file_that_is_not_utf8_is_no_bound(tmp_path):
    (tmp_path / "debussy.toml").write_bytes(b"[routines]\nlive = 20\n# \xe9\n")
    found = routines_live(tmp_path)
    assert found.live == 0 and "[routines] live" in found.problem
