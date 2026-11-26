"""A branch's diff read into files and numbered rows, through the module Git's `branch_changes` on a real repository, and `locate`."""

import subprocess

import pytest

from debussy.git import Ref, branch_changes

CUT = 400  # the rows of one file a diff keeps
IDENT = ["-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false"]


@pytest.fixture
def changes(tmp_path):
    """`changes(base, work, moves=())`: the files of the branch `card-1` that takes the repository from `base` to `work` (path -> text or
    bytes; None in `work` deletes the file), as `branch_changes` reads them against `origin/HEAD`."""

    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *IDENT, *args], check=True, capture_output=True)

    def lay(files):
        for path, content in files.items():
            if content is None:
                (tmp_path / path).unlink()
            else:
                (tmp_path / path).write_bytes(content if isinstance(content, bytes) else content.encode())

    def run(base, work, moves=()):
        subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
        lay(base)
        git("add", "-A"), git("commit", "-qm", "base")
        git("update-ref", "refs/remotes/origin/main", "HEAD")
        git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        git("checkout", "-q", "-b", "card-1")
        for old, new in moves:
            git("mv", old, new)
        lay(work)
        git("add", "-A"), git("commit", "-qm", "work", "--allow-empty")
        found = branch_changes(tmp_path, Ref("card-1", prefix=True))
        assert found.head.name == "card-1"
        return list(found.files)

    return run


def rows(f):
    return [(r.kind, r.old, r.new, r.text) for r in f.rows]


def test_each_row_of_two_hunks_has_its_numbers_on_each_side(changes):
    ten = "".join(f"l{i}\n" for i in range(1, 21))
    [f] = changes({"a.py": "one\ntwo\nthree\n" + ten}, {"a.py": "one\ndeux\nthree\n" + ten.replace("l10\n", "l10\nl10b\n")})
    assert (f.path, f.kind, f.added, f.removed, f.truncated) == ("a.py", "edit", 2, 1, False)
    kinds = [(r.kind, r.old, r.new, r.text) for r in f.rows if r.kind != "ctx"]
    assert kinds[:3] == [("hunk", None, None, kinds[0][3]), ("del", 2, None, "two"), ("add", None, 2, "deux")]
    assert ("add", None, 14, "l10b") in kinds and [k for k, *_ in kinds].count("hunk") == 2
    assert ("ctx", 1, 1, "one") in rows(f) and ("ctx", 3, 3, "three") in rows(f)


def test_a_new_file_a_removed_one_and_a_rename_are_read(changes):
    base = {"g": "x\n", "old.py": "a\nb\nc\nd\np\ne\nf\n"}
    work = {"n": "a\nb\n", "g": None, "new.py": "a\nb\nc\nd\nq\ne\nf\n"}
    by_path = {f.path: f for f in changes(base, work, moves=[("old.py", "new.py")])}
    new, gone, moved = by_path["n"], by_path["g"], by_path["new.py"]
    assert (new.kind, new.added, rows(new)[1:]) == ("write", 2, [("add", None, 1, "a"), ("add", None, 2, "b")])
    assert (gone.kind, gone.removed, rows(gone)[1:]) == ("edit", 1, [("del", 1, None, "x")])
    assert ("del", 5, None, "p") in rows(moved) and ("add", None, 5, "q") in rows(moved)


def test_a_binary_file_is_listed_without_rows_and_a_removed_dashes_line_is_a_row(changes):
    by_path = {f.path: f for f in changes({"d.sql": "-- a comment\nkeep\n"}, {"i.png": b"\x89PNG\x00\x01\x02", "d.sql": "keep\n"})}
    b, d = by_path["i.png"], by_path["d.sql"]
    assert (b.kind, b.rows) == ("write", [])
    assert rows(d)[1:] == [("del", 1, None, "-- a comment"), ("ctx", 2, 1, "keep")]


def test_a_file_longer_than_the_cut_keeps_its_first_rows_counts_them_all_and_says_so(changes):
    [f] = changes({"x": "x\n"}, {"x": "x\n", "big": "".join(f"l{i}\n" for i in range(CUT + 50))})
    assert (len(f.rows), f.added, f.truncated) == (CUT, CUT + 50, True)


def test_a_branch_that_changed_nothing_has_no_files(changes):
    assert changes({"a": "a\n"}, {"a": "a\n"}) == []
