"""`git.history`: the commits of one file of a repository, with the lines each changed (card 677)."""

import pytest

from conftest import git
from debussy import git as module
from debussy.kernel.errors import DomainError


def repo(folder):
    folder.mkdir(exist_ok=True)
    git(folder, "init", "-q", "-b", "main")
    return folder


def commit(folder, message, **files):
    for name, text in files.items():
        (folder / "boards").mkdir(exist_ok=True)
        (folder / "boards" / f"{name}.toml").write_text(text)
    git(folder, "add", "-A"), git(folder, "commit", "-qm", message)


def logged(folder, path):
    return git(folder, "log", "-50", "--format=%h", "--", path).split()


@pytest.mark.proves("677:C1")
def test_the_last_fifty_commits_of_a_file_in_the_order_git_log_gives(tmp_path):
    r = repo(tmp_path / "r")
    commit(r, "born", x="0\n")
    git(r, "checkout", "-qb", "side")
    commit(r, "on a side", x="side\n")
    git(r, "checkout", "-q", "main")
    commit(r, "elsewhere", y="y\n")
    git(r, "merge", "-q", "--no-ff", "-m", "merged", "side")
    for n in range(50):
        commit(r, f"edit {n}", x=f"{n}\n")
    found = module.history(r, "boards/x.toml", 50)
    assert found is not None and [v.commit for v in found] == logged(r, "boards/x.toml") and len(found) == 50


@pytest.mark.proves("677:C2")
def test_a_commit_of_two_files_gives_the_lines_of_the_one_asked(tmp_path):
    r = repo(tmp_path / "r")
    commit(r, "born", x="un\n", y="one\n")
    commit(r, "both\n\nwhy", x="deux\n", y="two\n")
    last, born = module.history(r, "boards/x.toml", 50) or []
    assert last.message == "both\n\nwhy" and not last.created and born.created
    assert last.lines == ["@@ -1 +1 @@", "-un", "+deux"]
    assert last.at == int(git(r, "log", "-1", "--format=%ct"))


@pytest.mark.proves("677:C7")
def test_a_copied_board_s_history_starts_where_it_is_born_whatever_the_machine_follows(tmp_path):
    r = repo(tmp_path / "r")
    commit(r, "born", x="a long file\n" * 20)
    commit(r, "copied", y="a long file\n" * 20)
    git(r, "rm", "-q", "boards/x.toml"), git(r, "commit", "-qm", "gone")
    git(r, "config", "log.follow", "true")
    [only] = module.history(r, "boards/y.toml", 50) or []
    assert only.message == "copied" and only.created


@pytest.mark.proves("677:C8")
def test_no_repository_is_none_and_no_commit_is_an_empty_history(tmp_path):
    (tmp_path / "plain").mkdir()
    assert module.history(tmp_path / "plain", "boards/x.toml", 50) is None
    r = repo(tmp_path / "r")
    assert module.history(r, "boards/x.toml", 50) == []
    commit(r, "born", x="x\n")
    assert module.history(r, "boards/never.toml", 50) == []
    assert len(module.history(r, "boards/x.toml", 50) or []) == 1  # no remote needed


def test_a_history_git_cannot_read_is_refused_with_its_cause(tmp_path):
    r = repo(tmp_path / "r")
    commit(r, "born", x="x\n")
    for held in (r / ".git" / "objects").glob("??/*"):
        held.chmod(0o644), held.write_bytes(b"broken")
    with pytest.raises(DomainError) as said:
        module.history(r, "boards/x.toml", 50)
    assert said.value.code == "HISTORY" and "git " not in said.value.why.split(":", 1)[0]


def test_a_byte_that_is_no_utf_8_is_read_all_the_same(tmp_path):
    r = repo(tmp_path / "r")
    (r / "boards").mkdir()
    (r / "boards" / "x.toml").write_bytes(b"caf\xe9\n")
    git(r, "add", "-A"), git(r, "commit", "-qm", "latin")
    [only] = module.history(r, "boards/x.toml", 50) or []
    assert only.lines[-1] == "+caf�"
