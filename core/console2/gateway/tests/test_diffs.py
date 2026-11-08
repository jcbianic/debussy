"""Lot 2 de la parité : le diff d'une carte livrée vient de git (les commits de `land.ok`), en lecture seule et borné."""
import json
import shutil
import subprocess

import pytest
from conftest import DAY, HOME, message, proposal, put, session, stamp

from guildery_gateway import delivery, diffs

L1, L2, L3 = (f"{DAY}-l{i}" for i in "123")
EVENTS = HOME / "memory/log/events/diffs-test.jsonl"


def git(*args):
    return subprocess.run(["git", "-C", str(HOME), "-c", "user.name=t", "-c", "user.email=t@t", *args], capture_output=True, text=True, check=True).stdout.strip()


def commit(files: dict[str, str | None], msg: str) -> str:
    for rel, text in files.items():
        if text is None:
            git("rm", "-q", "-f", rel)
        else:
            put(rel, text)
            git("add", rel)
    git("commit", "-q", "-m", msg)
    return git("rev-parse", "--short", "HEAD")


@pytest.fixture(scope="module", autouse=True)
def repo():
    git("init", "-q")
    c0 = commit({"code/a.txt": "un\ndeux\ntrois\n", "code/old.txt": "x\n"}, "base")
    c1 = commit({"code/a.txt": "un\nDEUX\ntrois\n", "code/new.txt": "neuf\n"}, "premier")
    commit({"code/other.txt": "hors carte\n"}, "d'un autre")
    c2 = commit({"code/a.txt": "un\nDEUX\ntrois\nquatre\n", "code/old.txt": None}, "second")
    c3 = commit({"code/b.txt": "b\n"}, "troisième")
    for pid, minutes in ((L1, 300), (L2, 200), (L3, 100)):
        proposal(pid, f"Carte {pid[-2:]}")
        message(f"{pid}-go", {"from": "director", "proposal": pid, "answer": "go", "at": stamp(minutes + 10)}, "Go.")
        session(f"s-{pid}", f"improve-{pid}", "done", minutes + 5, minutes)
    EVENTS.write_text("\n".join(json.dumps(e) for e in [
        {"ts": stamp(290), "kind": "land.ok", "slug": f"improve-{L1}", "commits": [c1, c2], "landed": True, "checks": []},   # non contigus : un commit d'un autre entre les deux
        {"ts": stamp(190), "kind": "land.ok", "slug": f"improve-{L2}", "commits": [c3, "not-a-hash; rm -rf /"], "landed": True, "checks": []},
        {"ts": stamp(90), "kind": "land.ok", "slug": f"improve-{L3}", "commits": [], "landed": True, "checks": []},
    ]) + "\n")
    delivery.forget()
    diffs._CACHE.clear()
    yield {"c0": c0, "c1": c1, "c2": c2, "c3": c3}
    shutil.rmtree(HOME / ".git", ignore_errors=True)
    shutil.rmtree(HOME / "code", ignore_errors=True)
    EVENTS.unlink(missing_ok=True)
    for pid in (L1, L2, L3):
        (HOME / f"bridge/inbox/processed/{pid}-go.md").unlink(missing_ok=True)
        (HOME / f"runtime/sessions/s-{pid}.json").unlink(missing_ok=True)
        (HOME / f"memory/log/proposals/{pid}.json").unlink(missing_ok=True)
    delivery.forget()
    diffs._CACHE.clear()


def diff_of(client, pid):
    return client.get(f"/api/card/{pid}").json().get("diff")


def test_the_diff_is_the_landed_commits_merged_by_file(client, repo):
    d = diff_of(client, L1)
    assert d["source"] == "delivered" and d["ref"] == f"{repo['c1']}, {repo['c2']}"
    by = {f["path"]: f for f in d["files"]}
    assert set(by) == {"code/a.txt", "code/new.txt", "code/old.txt"}   # « d'un autre » n'y est pas
    a = by["code/a.txt"]
    assert (a["status"], a["added"], a["removed"]) == ("modified", 2, 1) and len(a["hunks"]) == 2   # un hunk par commit
    assert by["code/new.txt"]["status"] == "added" and by["code/old.txt"]["status"] == "deleted"
    lines = [(l["t"], l["text"]) for l in a["hunks"][0]["lines"]]
    assert ("del", "deux") in lines and ("add", "DEUX") in lines and ("ctx", "un") in lines
    assert "truncated" not in d


def test_a_value_that_is_not_a_hash_never_reaches_git(client, repo):
    assert diffs.commits_of(L2) == [repo["c3"]]
    d = diff_of(client, L2)
    assert [f["path"] for f in d["files"]] == ["code/b.txt"]


def test_a_card_without_commits_has_no_diff(client):
    assert diff_of(client, L3) is None


def test_an_unlanded_card_has_no_diff(client):
    first = next(c["task"] for c in client.get("/api/state").json()["cards"] if c["step"] == "awaiting-verdict")
    assert diff_of(client, first) is None


def test_the_feature_is_served(client):
    assert "card-diff" not in client.get("/api/state").json()["unavailable"]


def test_bounds_say_truncated(client, monkeypatch):
    diffs._CACHE.clear()
    monkeypatch.setattr(diffs, "MAX_LINES", 3)
    d = diff_of(client, L1)
    assert d["truncated"] is True
    assert all(sum(len(h["lines"]) for h in f["hunks"]) <= 3 for f in d["files"])
    diffs._CACHE.clear()
    monkeypatch.setattr(diffs, "MAX_LINES", 2000)
    monkeypatch.setattr(diffs, "MAX_FILES", 2)
    d = diff_of(client, L1)
    assert d["truncated"] is True and len(d["files"]) == 2


def test_parse_rename_binary_and_no_newline():
    text = ("diff --git a/x/a.txt b/x/b.txt\nsimilarity index 90%\nrename from x/a.txt\nrename to x/b.txt\nindex 1..2 100644\n--- a/x/a.txt\n+++ b/x/b.txt\n"
            "@@ -1,2 +1,2 @@ def f():\n un\n-deux\n+DEUX\n\\ No newline at end of file\n"
            "diff --git a/img.png b/img.png\nindex 1..2 100644\nBinary files a/img.png and b/img.png differ\n")
    files = diffs.parse(text)
    assert [(f.path, f.status, f.added, f.removed) for f in files] == [("x/b.txt", "renamed", 1, 1), ("img.png", "modified", 0, 0)]
    assert files[0].hunks[0].header.startswith("@@ -1,2 +1,2 @@") and files[1].hunks == []
    assert [(l.t, l.text) for l in files[0].hunks[0].lines] == [("ctx", "un"), ("del", "deux"), ("add", "DEUX")]


def test_reading_a_diff_writes_nothing(client):
    before = git("status", "--porcelain", "--", "code")
    diff_of(client, L1)
    assert git("status", "--porcelain", "--", "code") == before
