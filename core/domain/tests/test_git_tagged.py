"""`debussy.git.tagged`: for each commit a tag brings, the first tag that holds it, read by ranges between tags (one process a tag)."""

import subprocess

from debussy.git import tagged


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def commit(repo, name, day):
    (repo / name).write_text(name)
    git(repo, "add", ".")
    env_date = f"2026-01-{day:02d}T12:00:00"
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-q", "-m", name],
        check=True,
        env={
            "GIT_AUTHOR_DATE": env_date,
            "GIT_COMMITTER_DATE": env_date,
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@t",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@t",
            "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
        },
    )
    return git(repo, "rev-parse", "HEAD")


def tag(repo, name, day):
    env_date = f"2026-02-{day:02d}T12:00:00"
    subprocess.run(
        ["git", "-C", str(repo), "tag", "-a", "-m", name, name],
        check=True,
        env={
            "GIT_COMMITTER_DATE": env_date,
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@t",
            "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
        },
    )


def repo_with_two_tags(tmp_path):
    git(tmp_path, "init", "-q")
    c = []
    for i in range(1, 6):
        c.append(commit(tmp_path, f"c{i}", i))
        if i == 2:
            tag(tmp_path, "v1", 1)
        if i == 4:
            tag(tmp_path, "v2", 2)
    return c


def test_each_commit_has_the_first_tag_that_holds_it_and_the_trunk_after_the_last_tag_has_none(tmp_path):
    c = repo_with_two_tags(tmp_path)
    found = tagged(tmp_path)
    assert [found.get(x) for x in c] == ["v1", "v1", "v2", "v2", None]


def test_a_tag_added_is_read_again(tmp_path):
    c = repo_with_two_tags(tmp_path)
    assert tagged(tmp_path).get(c[4]) is None
    git(tmp_path, "checkout", "-q", "--detach", c[4])
    tag(tmp_path, "v3", 3)
    assert tagged(tmp_path)[c[4]] == "v3"


def test_a_folder_that_is_no_repository_says_nothing(tmp_path):
    assert tagged(tmp_path / "nowhere") == {}
