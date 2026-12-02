"""The kernel's one reader of a `.env` file: the account and the session both ask it whether Mistral's key is there."""

import stat

from debussy.kernel import dotenv

VAR = "MISTRAL_API_KEY"


def test_the_last_line_that_sets_the_variable_wins_and_an_empty_one_is_logged_out(tmp_path):
    f = tmp_path / ".env"
    f.write_text(f"{VAR}=a\nOTHER=1\n{VAR}='b'\n")
    assert dotenv.read(f, VAR) == "b"
    f.write_text(f"{VAR}=a\n{VAR}=\n")
    assert dotenv.read(f, VAR) == ""


def test_export_and_quotes_are_dropped_and_a_missing_file_says_nothing(tmp_path):
    f = tmp_path / ".env"
    assert dotenv.read(f, VAR) == ""
    f.write_text(f'export {VAR}="k"\n')
    assert dotenv.read(f, VAR) == "k"


def test_a_value_is_set_in_place_in_mode_0600_and_taken_out_keeping_the_other_lines(tmp_path):
    f = tmp_path / "vibe" / ".env"
    dotenv.write(f, VAR, "k")
    assert f.read_text() == f"{VAR}=k\n" and stat.S_IMODE(f.stat().st_mode) == 0o600
    f.write_text(f"A=1\n{VAR}=old\nB=2\n{VAR}=shadow\n")
    dotenv.write(f, VAR, "new")
    assert f.read_text() == f"A=1\n{VAR}=new\nB=2\n"
    dotenv.write(f, VAR, None)
    assert f.read_text() == "A=1\nB=2\n"
    assert not list(f.parent.glob(".env.*"))


def test_taking_a_value_out_of_no_file_makes_none(tmp_path):
    dotenv.write(tmp_path / "x" / ".env", VAR, None)
    assert not (tmp_path / "x" / ".env").exists()


def test_a_file_is_put_back_in_mode_0600(tmp_path):
    f = tmp_path / ".env"
    f.write_text(f"{VAR}=k\n")
    f.chmod(0o644)
    dotenv.secure(f)
    assert stat.S_IMODE(f.stat().st_mode) == 0o600
    dotenv.secure(tmp_path / "none")  # no file: nothing to do


def test_present_names_the_variables_that_have_a_value_and_never_a_value(tmp_path):
    f = tmp_path / ".env.local"
    f.write_text("A=1\nexport B='two'\nC=\nD=old\nD=\nE=\"\"\nF=x\nF=last\n#G=1\n")
    got = dotenv.present(f, ["A", "B", "C", "D", "E", "F", "G", "H"])
    assert got == {"A", "B", "F"} and all(isinstance(n, str) for n in got)
    assert dotenv.present(tmp_path / "none", ["A"]) == set()
