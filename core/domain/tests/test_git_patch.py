"""A diff read into files and numbered rows (pure): the module Git's `parse_diff` and `locate`."""

from debussy.git import parse_diff

CUT = 400  # the rows of one file a diff keeps

TWO_HUNKS = """diff --git a/a.py b/a.py
index 1..2 100644
--- a/a.py
+++ b/a.py
@@ -1,3 +1,3 @@ def f():
 one
-two
+deux
 three
@@ -10,2 +10,3 @@
 ten
+eleven
 twelve
\\ No newline at end of file
"""


def rows(f):
    return [(r.kind, r.old, r.new, r.text) for r in f.rows]


def test_each_row_of_two_hunks_has_its_numbers_on_each_side():
    [f] = parse_diff(TWO_HUNKS)
    assert (f.path, f.kind, f.added, f.removed, f.truncated) == ("a.py", "edit", 2, 1, False)
    assert rows(f) == [
        ("hunk", None, None, "@@ -1,3 +1,3 @@ def f():"),
        ("ctx", 1, 1, "one"),
        ("del", 2, None, "two"),
        ("add", None, 2, "deux"),
        ("ctx", 3, 3, "three"),
        ("hunk", None, None, "@@ -10,2 +10,3 @@"),
        ("ctx", 10, 10, "ten"),
        ("add", None, 11, "eleven"),
        ("ctx", 11, 12, "twelve"),
    ]


def test_a_new_file_a_removed_one_and_a_rename_are_read():
    [new, gone, moved] = parse_diff(
        "diff --git a/n b/n\nnew file mode 100644\n--- /dev/null\n+++ b/n\n@@ -0,0 +1,2 @@\n+a\n+b\n"
        "diff --git a/g b/g\ndeleted file mode 100644\n--- a/g\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n"
        "diff --git a/old.py b/new.py\nsimilarity index 90%\nrename from old.py\nrename to new.py\n"
        "--- a/old.py\n+++ b/new.py\n@@ -4 +4 @@\n-p\n+q\n"
    )
    assert (new.kind, new.added, rows(new)[1:]) == ("write", 2, [("add", None, 1, "a"), ("add", None, 2, "b")])
    assert (gone.kind, gone.removed, rows(gone)[1:]) == ("edit", 1, [("del", 1, None, "x")])
    assert (moved.path, rows(moved)[1:]) == ("new.py", [("del", 4, None, "p"), ("add", None, 4, "q")])


def test_a_binary_file_is_listed_without_rows_and_a_removed_dashes_line_is_a_row():
    [b, d] = parse_diff(
        "diff --git a/i.png b/i.png\nnew file mode 100644\nBinary files /dev/null and b/i.png differ\n"
        "diff --git a/d.sql b/d.sql\n--- a/d.sql\n+++ b/d.sql\n@@ -1,2 +1 @@\n--- a comment\n keep\n"
    )
    assert (b.path, b.kind, b.rows) == ("i.png", "write", [])
    assert rows(d)[1:] == [("del", 1, None, "-- a comment"), ("ctx", 2, 1, "keep")]


def test_an_empty_context_line_stripped_of_its_space_is_context():
    [f] = parse_diff("diff --git a/a b/a\n--- a/a\n+++ b/a\n@@ -1,3 +1,3 @@\n a\n\n-b\n+c\n")
    assert rows(f)[1:3] == [("ctx", 1, 1, "a"), ("ctx", 2, 2, "")]


def test_a_file_longer_than_the_cut_keeps_its_first_rows_counts_them_all_and_says_so():
    body = "".join(f"+l{i}\n" for i in range(CUT + 50))
    [f] = parse_diff(f"diff --git a/big b/big\n--- /dev/null\n+++ b/big\n@@ -0,0 +1,{CUT + 50} @@\n{body}")
    assert (len(f.rows), f.added, f.truncated) == (CUT, CUT + 50, True)


def test_no_diff_has_no_files():
    assert parse_diff("") == []
