"""repository.github: one contract, played on both adapters (FakeGithub, and GhCli driven through a
fake `gh` executable that logs its command line and answers JSON: never the real gh, never the network)."""
import json
import os
import stat
import subprocess
import tempfile
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.repository.github import GhCli, GithubError  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402

PRS = [
    {"number": 1, "state": "OPEN", "baseRefName": "main", "headRefName": "release/1.0.0", "headRefOid": "a1", "body": "b1",
     "labels": [{"name": "auto"}]},
    {"number": 2, "state": "OPEN", "baseRefName": "release/1.0.0", "headRefName": "2-fix", "headRefOid": "b2", "body": "b2", "labels": []},
    {"number": 3, "state": "MERGED", "baseRefName": "release/1.0.0", "headRefName": "3-old", "headRefOid": "c3", "body": "", "labels": [],
     "mergeCommit": {"oid": "m3"}},
]
ISSUES = [{"number": 10, "state": "OPEN", "title": "t", "milestone": {"title": "1.0.0"}},
          {"number": 11, "state": "CLOSED", "title": "u", "milestone": {"title": "1.0.0"}},
          {"number": 12, "state": "OPEN", "title": "v", "milestone": {"title": "2.0.0"}}]
REST = {"repos/o/r/milestones?state=open&per_page=100": [{"title": "v1.0.0", "created_at": "x"}],
        "repos/o/r/pulls/2/files": [{"filename": "a.py"}, {"filename": "b.py"}]}

FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
d = os.environ["GH_DIR"]
stdin = "" if sys.stdin.isatty() else sys.stdin.read() if "-" in a else ""
open(d + "/log", "a").write(json.dumps(a) + "\n")
st = json.load(open(d + "/state.json"))
def opt(k):
    return a[a.index(k) + 1] if k in a else None
def proj(rows, f):
    return [{k: r[k] for k in f.split(",") if k in r} for r in rows]
if os.environ.get("GH_SLEEP"):
    import time; time.sleep(float(os.environ["GH_SLEEP"]))
if os.environ.get("GH_FAIL"):
    sys.exit("HTTP 502")
if a[:2] == ["pr", "list"]:
    rows = [p for p in sorted(st["prs"], key=lambda p: -p["number"])
            if (not opt("--base") or p["baseRefName"] == opt("--base")) and (not opt("--head") or p["headRefName"] == opt("--head"))
            and (opt("--state") == "all" or p["state"].lower() == opt("--state"))
            and (not opt("--label") or opt("--label") in [x["name"] for x in p["labels"]])]
    print(json.dumps(proj(rows[:int(opt("--limit"))], opt("--json"))))
elif a[:2] == ["pr", "view"]:
    rows = [p for p in st["prs"] if a[2] in (str(p["number"]), p["headRefName"])]
    if not rows:
        sys.exit("no pull request found")
    print(json.dumps(proj(rows, opt("--json"))[0]))
elif a[:2] == ["issue", "list"]:
    rows = [i for i in st["issues"] if i["milestone"]["title"] == opt("--milestone")
            and (opt("--state") == "all" or i["state"].lower() == opt("--state"))]
    print(json.dumps(proj(rows[:int(opt("--limit"))], opt("--json"))))
elif a[:2] == ["api", "-X"]:
    print("{}")
elif a[0] == "api":
    if a[1] not in st["rest"]:
        sys.exit("HTTP 404")
    v = st["rest"][a[1]]
    if "--paginate" in a:
        print("\n".join(json.dumps(x) for x in v))
    else:
        print(json.dumps(v))
elif a[:2] == ["pr", "merge"]:
    p = next((p for p in st["prs"] if str(p["number"]) == a[2] and p["state"] == "OPEN"), None)
    if not p or p["headRefOid"] != opt("--match-head-commit"):
        sys.exit("head moved")
    p["state"], p["mergeCommit"] = "MERGED", {"oid": "merge-" + p["headRefOid"]}
    json.dump(st, open(d + "/state.json", "w"))
elif a[:2] == ["pr", "edit"]:
    p = next(p for p in st["prs"] if str(p["number"]) == a[2])
    p["body"] = stdin
    json.dump(st, open(d + "/state.json", "w"))
else:
    sys.exit("unexpected gh " + " ".join(a))
'''


class Contract:
    """What any Github does; subclasses build `self.gh` seeded with PRS, ISSUES, REST."""

    def test_prs_filter_by_base_head_state_label(self):
        f = "number,headRefName"
        self.assertEqual([p["number"] for p in self.gh.prs(base="release/1.0.0", fields=f)], [2])
        self.assertEqual([p["number"] for p in self.gh.prs(base="release/1.0.0", state="all", fields=f)], [3, 2])
        self.assertEqual([p["number"] for p in self.gh.prs(state="merged", fields=f)], [3])
        self.assertEqual([p["number"] for p in self.gh.prs(label="auto", fields=f)], [1])
        self.assertEqual([p["number"] for p in self.gh.prs(head="2-fix", fields=f)], [2])
        self.assertEqual([p["number"] for p in self.gh.prs(state="all", limit=2, fields=f)], [3, 2])

    def test_prs_return_the_asked_fields_only(self):
        self.assertEqual(self.gh.prs(base="main", fields="number,headRefOid"), [{"number": 1, "headRefOid": "a1"}])

    def test_pr_by_number_or_branch(self):
        self.assertEqual(self.gh.pr(2, "number,body"), {"number": 2, "body": "b2"})
        self.assertEqual(self.gh.pr("2-fix", "number")["number"], 2)
        with self.assertRaises(GithubError):
            self.gh.pr(99, "number")

    def test_issues_of_a_milestone(self):
        self.assertEqual([i["number"] for i in self.gh.issues(milestone="1.0.0", fields="number")], [10])
        self.assertEqual([i["number"] for i in self.gh.issues(milestone="1.0.0", state="all", fields="number")], [10, 11])

    def test_api_reads(self):
        self.assertEqual(self.gh.api("repos/o/r/milestones?state=open&per_page=100")[0]["title"], "v1.0.0")
        self.assertEqual([f["filename"] for f in self.gh.api("repos/o/r/pulls/2/files", paginate=True)], ["a.py", "b.py"])
        with self.assertRaises(GithubError):
            self.gh.api("repos/o/r/nothing")

    def test_merge_needs_the_head_it_was_told(self):
        with self.assertRaises(GithubError):
            self.gh.merge(2, sha="stale")
        self.gh.merge(2, sha="b2")
        self.assertEqual(self.gh.pr(2, "state,mergeCommit"), {"state": "MERGED", "mergeCommit": {"oid": "merge-b2"}})
        with self.assertRaises(GithubError):   # no longer open
            self.gh.merge(2, sha="b2")

    def test_a_write_is_seen_by_the_next_read(self):
        self.assertEqual(self.gh.pr(2, "state")["state"], "OPEN")   # read first: a cache must not hide the write
        self.gh.merge(2, sha="b2")
        self.assertEqual(self.gh.prs(base="release/1.0.0", fields="number"), [])

    def test_a_rest_write_goes_with_its_method_and_fields(self):
        self.gh.api("repos/o/r/milestones/4", method="PATCH", fields={"title": "1.0.1"})
        self.assertEqual(self.written(), [("PATCH", "repos/o/r/milestones/4", {"title": "1.0.1"})])

    def test_edit_body(self):
        self.gh.edit_body(2, "new\nbody")
        self.assertEqual(self.gh.pr(2, "body")["body"], "new\nbody")


class FakeContract(Contract, unittest.TestCase):
    def written(self):
        return self.gh.writes

    def setUp(self):
        self.gh = FakeGithub(prs=json.loads(json.dumps(PRS)), issues=ISSUES, rest=REST)

    def test_every_call_is_recorded_and_a_failure_raises(self):
        self.gh.prs(fields="number")
        self.assertEqual(self.gh.calls[0][0], "prs")
        self.gh.fail = "boom"
        with self.assertRaises(GithubError):
            self.gh.pr(1, "number")


class GhCliContract(Contract, unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="guildery-ghcli-"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, True))
        (self.tmp / "state.json").write_text(json.dumps({"prs": PRS, "issues": ISSUES, "rest": REST}))
        self.exe = self.tmp / "gh"
        self.exe.write_text(FAKE_GH)
        self.exe.chmod(self.exe.stat().st_mode | stat.S_IEXEC)
        os.environ["GH_DIR"] = str(self.tmp)
        self.addCleanup(lambda: [os.environ.pop(k, None) for k in ("GH_DIR", "GH_FAIL", "GH_SLEEP")])
        self.clock = [0.0]
        self.gh = GhCli("o/r", exe=str(self.exe), clock=lambda: self.clock[0])

    def written(self):
        return [(a[2], a[3], dict(f.split("=", 1) for f in a[5::2]).copy()) for a in self.calls() if a[0] == "api" and "-X" in a]

    def calls(self):
        log = self.tmp / "log"
        return [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []

    def test_a_boolean_rest_field_goes_typed_and_a_string_stays_a_string(self):
        self.gh.api("repos/o/r/pulls", method="POST", fields={"draft": True, "head": "b", "n": 3})
        self.assertEqual(self.calls(), [["api", "-X", "POST", "repos/o/r/pulls", "-F", "draft=true", "-f", "head=b", "-f", "n=3"]])

    def test_the_command_line(self):
        self.gh.prs(base="main", label="auto", fields="number", limit=7)
        self.assertEqual(self.calls(), [["pr", "list", "-R", "o/r", "--base", "main", "--label", "auto", "--state", "open",
                                         "--limit", "7", "--json", "number"]])

    def test_reads_are_cached_for_ttl_seconds_and_writes_empty_the_cache(self):
        self.gh.pr(2, "number")
        self.gh.pr(2, "number")
        self.assertEqual(len(self.calls()), 1)
        self.clock[0] = 6
        self.gh.pr(2, "number")
        self.assertEqual(len(self.calls()), 2)
        self.gh.merge(2, sha="b2")
        self.gh.pr(2, "number")
        self.assertEqual(len(self.calls()), 4)

    def test_a_failing_gh_is_a_github_error_naming_the_cause(self):
        os.environ["GH_FAIL"] = "1"
        with self.assertRaisesRegex(GithubError, "HTTP 502"):
            self.gh.prs(fields="number")

    def test_a_slow_gh_times_out(self):
        os.environ["GH_SLEEP"] = "5"
        with self.assertRaisesRegex(GithubError, "timed out"):
            GhCli("o/r", exe=str(self.exe), timeout=0.3).prs(fields="number")

    def test_a_missing_gh_is_a_github_error(self):
        with self.assertRaises(GithubError):
            GhCli("o/r", exe=str(self.tmp / "nope")).prs(fields="number")

    def test_gh_is_found_in_path_by_default(self):
        old = os.environ["PATH"]
        os.environ["PATH"] = f"{self.tmp}:{old}"
        self.addCleanup(os.environ.__setitem__, "PATH", old)
        self.assertEqual(GhCli("o/r").pr(1, "number")["number"], 1)


if __name__ == "__main__":
    unittest.main()
