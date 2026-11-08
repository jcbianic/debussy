"""service.release_flow `refresh()` and `pull(..., diff=)` (GhSync): GitHub read through a FakeGithub, the product's checkout through a fake Git,
the state on a temporary home. No subprocess, no network, no real clock."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))

from guildery.domain.policy import Policy  # noqa: E402
from guildery.repository.git import GitError  # noqa: E402
from guildery.repository.github import GithubError  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.repository.agent_fake import FakeAgent  # noqa: E402
from guildery.service.ledger import Ledger  # noqa: E402
from guildery.service.release_flow import ReleaseFlow  # noqa: E402
from guildery.service.sessions import Sessions  # noqa: E402

V = "1.6.0"
PROOFS = {"version": 1, "axes": {"thème": ["clair", "sombre"]}, "defaults": {"thème": "clair"}, "types": [
    {"id": "tests-verts", "label": "Tests", "for": ["product"], "required": True, "axes": False, "when": "always", "how": "ci"},
    {"id": "planche", "label": "Planche", "for": ["product"], "required": False, "axes": True, "when": "ui", "how": "shots",
     "suggest": {"paths": ["frontend/"], "title_types": ["!test"]}}]}
CLOCK = datetime(2026, 11, 3, 10, 0, 0, tzinfo=timezone.utc)


def node(number, head, base, **extra):
    """An open PR as the GraphQL search answers it."""
    return {"number": number, "title": f"feat: pr {number}", "isDraft": False, "mergeable": "MERGEABLE", "mergeStateStatus": "CLEAN",
            "baseRefName": base, "headRefName": head, "headRefOid": f"sha{number}", "url": f"u/{number}", "additions": 3, "deletions": 1,
            "changedFiles": 1, "updatedAt": "2026-11-03T09:00:00Z", "createdAt": "2026-11-02T09:00:00Z", "body": "TL;DR it works\n\nCloses #7",
            "files": {"nodes": [{"path": "frontend/a.vue"}]}, "milestone": {"title": V}, "labels": {"nodes": [{"name": "pr:ready-for-review"}]},
            "closingIssuesReferences": {"nodes": []},
            "commits": {"nodes": [{"commit": {"committedDate": "2026-11-03T08:00:00Z", "statusCheckRollup": {"contexts": {"nodes": [
                {"name": "ci", "conclusion": "SUCCESS", "status": "COMPLETED"}]}}}}]},
            "comments": {"nodes": []}} | extra


def merged(number, base, head="feat", **extra):
    return {"number": number, "title": f"done {number}", "state": "MERGED", "baseRefName": base, "headRefName": head, "headRefOid": f"m{number}",
            "mergeCommit": {"oid": f"mc{number}"}, "url": f"u/{number}", "additions": 5, "deletions": 2, "mergedAt": "2026-11-02T12:00:00Z",
            "closingIssuesReferences": [], "body": "", "milestone": {"title": V}, "labels": [{"name": "pr:in-progress"}]} | extra


class Gh(FakeGithub):
    """FakeGithub that also answers the GraphQL calls (the open PRs, aliased issues) and counts the whole reads."""
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.open_nodes: list[dict] = []
        self.aliased: dict = {}

    def api(self, path, *, paginate=False, method="GET", fields=None):
        if path == "graphql":
            self._enter("api", path, method)
            if "search(" in fields["query"]:
                return {"data": {"search": {"nodes": self.open_nodes}}}
            return {"data": {"repository": self.aliased}}
        if method == "GET" and path.startswith("repos/o/r/git/matching-refs/") and path not in self.rest:
            return []
        return super().api(path, paginate=paginate, method=method, fields=fields)


class Checkout:
    """A fake Git on the product's checkout: `answers` maps a read's first words to its output; `fetched` the refspecs asked."""
    def __init__(self):
        self.answers: dict[tuple, str] = {}
        self.fetched: list[tuple] = []
        self.missing: set[str] = set()

    def read(self, *args, strip=True):
        if args[:2] == ("cat-file", "-e") and args[2].split("^")[0] in self.missing:
            raise GitError("git cat-file: absent")
        for k in sorted(self.answers, key=len, reverse=True):
            if args[:len(k)] == k:
                out = self.answers[k]
                return out.strip() if strip else out
        if args[0] in ("cat-file", "diff-tree", "show", "rev-parse", "log", "ls-tree", "diff", "worktree"):
            return ""
        raise GitError(f"git {args[0]}: unexpected")

    def fetch(self, *refspecs):
        self.fetched.append(refspecs)
        self.missing.clear()


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        (self.home / "guildery.conf").write_text('PRODUCT_DIR="/work/inklyne"\n')
        self.put("core/etc/proofs.json", PROOFS)
        self.github, self.git, self.woken = Gh("o/r"), Checkout(), []
        settings, store = Settings.load(self.home, {}), StateStore(self.home)
        self.store = store
        policy = Policy.from_docs({"version": 1, "threads": {}, "roles": [], "topic_owners": [], "issue_gestures": {}}, None, PROOFS)
        sessions = Sessions(store, settings, FakeAgent(), Ledger(store, settings, home=self.home, clock=lambda: CLOCK), home=self.home, policy=policy,
                            clock=lambda: CLOCK)
        self.flow = ReleaseFlow(store, settings, self.github, sessions, home=self.home, repo="o/r", policy=policy,
                                departments=lambda: {"product", "design"}, wake=lambda: self.woken.append(1), git=self.git,
                                clock=lambda: CLOCK, monotonic=lambda: 100.0)
        self.github.rest.update({
            "repos/o/r/git/matching-refs/heads/release/": [{"ref": f"refs/heads/release/{V}", "object": {"sha": "head1"}}],
            "repos/o/r/milestones?state=all&per_page=100&sort=due_on&direction=desc": [
                {"title": V, "html_url": "ms/1", "open_issues": 1, "closed_issues": 0, "due_on": None, "created_at": "2026-10-01T00:00:00Z"}],
            f"repos/o/r/compare/main...release/{V}": {"ahead_by": 2, "behind_by": 0, "status": "ahead"}})
        self.github._issues.extend([
            {"number": 7, "title": "feat: thing", "state": "OPEN", "milestone": {"title": V}, "url": "i/7", "labels": [{"name": "dept:product"}],
             "body": "why: users lose work\npreuve: planche · thèmes sombre", "comments": []},
            {"number": 8, "title": "road", "state": "OPEN", "milestone": None, "url": "i/8", "labels": [{"name": "roadmap"}, {"name": "dept:design"}],
             "body": "", "comments": []}])
        self.github._prs.extend([merged(5, f"release/{V}", head="5-fix"), merged(2, f"release/{V}", head="2-old")])
        self.github.open_nodes = [node(9, "9-thing", f"release/{V}")]

    def put(self, rel, doc):
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc) if not isinstance(doc, str) else doc)

    def cache(self):
        return json.loads((self.home / "runtime/console-gh.json").read_text())


class Refresh(Case):
    def test_a_read_writes_the_cache_the_board_reads(self):
        self.assertEqual(self.flow.refresh(), "")
        d = self.cache()
        rel = d["gh"][0]
        self.assertEqual((rel["version"], rel["head"], rel["vs_main"]), (V, "head1", {"ahead": 2, "behind": 0, "status": "ahead"}))
        self.assertEqual(rel["milestone"]["title"], V)
        self.assertEqual([p["number"] for p in rel["prs"]], [9, 5, 2], "the open PR first, then the merged ones, newest first")
        open_pr = rel["prs"][0]
        self.assertEqual((open_pr["state"], open_pr["ci"], open_pr["tldr"], open_pr["issues"]), ("OPEN", "ok", "it works", [7]))
        issue = rel["issues"][0]
        self.assertEqual(issue["reason"], ["why: users lose work"])
        self.assertEqual((issue["proof"]["types"], issue["proof"]["axes"]), (["planche"], {"thème": ["sombre"]}), "the preuve line, read")
        self.assertTrue(open_pr["demo_due"] and open_pr["proof"]["types"] == ["planche"], "the PR inherits its issue's proof")
        self.assertNotIn("body", issue)
        self.assertEqual(d["newrel"]["proposals"]["minor"], "1.7.0")
        self.assertEqual([r["name"] for r in d["deps"]] if d["deps"] else [], [])
        self.assertEqual(d["roadmap"]["depts"]["design"]["todo"][0]["number"], 8)
        self.assertGreater(d["gh_at"], 0)

    def test_the_board_reads_what_the_read_wrote(self):
        self.flow.refresh()
        self.assertEqual([r["id"] for r in self.flow.list()["releases"]], [V])

    def test_a_release_merged_into_main_is_parked_once_and_leaves_the_cache(self):
        self.github.rest[f"repos/o/r/git/matching-refs/heads/release/"] = []
        self.github._prs.append(merged(30, "main", head=f"release/{V}", closingIssuesReferences=[]))
        self.github.open_nodes = []
        self.put("operating/release-summaries.json", {"releases": {V: {"text": "Plus de confort"}}})
        self.put("operating/release-priorities.json", {"releases": {V: {"text": "Confort"}}})
        self.assertEqual(self.flow.refresh(), "")
        rec = json.loads((self.home / f"bridge/archives/{V}.release.json").read_text())
        self.assertEqual((rec["version"], rec["summary"], rec["priority"], rec["gates"]), (V, "Plus de confort", "Confort", {"merged": "2026-11-02T12:00:00Z"}))
        self.assertEqual([p["number"] for p in rec["prs"]], [5, 2])   # its own PRs, read by branch
        self.assertEqual((self.home / f"bridge/archives/{V}.request").read_text(), "\n")
        self.assertEqual((self.woken, self.cache()["gh"]), ([1], []))
        (self.home / f"bridge/archives/{V}.request").unlink()
        self.assertEqual(self.flow.refresh(), "")   # the archive is skipped from then on: no request again, no wake
        self.assertEqual((self.woken, (self.home / f"bridge/archives/{V}.request").exists()), ([1], False))

    def test_a_failed_read_keeps_the_last_cache_and_says_why(self):
        self.flow.refresh()
        before = (self.home / "runtime/console-gh.json").read_bytes()
        self.github.fail = "rate limited"
        error = self.flow.refresh()
        self.assertIn("rate limited", error)
        self.assertEqual((self.home / "runtime/console-gh.json").read_bytes(), before)

    def test_a_failed_roadmap_keeps_the_last_one_not_the_releases(self):
        self.flow.refresh()
        want = self.cache()["roadmap"]
        orig = self.github.issues

        def issues(**kw):
            if kw.get("label") == "roadmap":
                raise GithubError("search down")
            return orig(**kw)
        self.github.issues = issues
        self.github.open_nodes = [node(9, "9-thing", f"release/{V}"), node(10, "10-x", f"release/{V}")]
        self.assertEqual(self.flow.refresh(), "")
        d = self.cache()
        self.assertEqual((d["roadmap"], len(d["gh"][0]["prs"])), (want, 4))

    def test_an_auto_lot_and_a_deps_lot_follow_the_releases(self):
        self.github.rest["repos/o/r/git/matching-refs/heads/auto/"] = [{"ref": "refs/heads/auto/2026-11-03", "object": {"sha": "a1"}}]
        self.github.rest["repos/o/r/git/matching-refs/heads/deps/"] = [{"ref": "refs/heads/deps/2026-11", "object": {"sha": "d1"}}]
        self.github.rest["repos/o/r/compare/main...auto/2026-11-03"] = {"ahead_by": 1, "behind_by": 0, "status": "ahead"}
        self.github.rest["repos/o/r/compare/main...deps/2026-11"] = {"ahead_by": 1, "behind_by": 0, "status": "ahead"}
        self.github._prs.append(merged(40, "auto/2026-11-03", head="40-auto"))
        self.put("runtime/auto-lots/auto-2026-11-04.json", {"direction": "Stabiliser", "routines": ["r1"], "by": "director"})
        self.put("memory/log/routines.jsonl", json.dumps({"date": "2026-11-03T08:00:00+01:00", "routine": "r1", "pr": 40, "issue": 7}) + "\n")
        self.github.open_nodes = [node(50, "deps/2026-11", "main", labels={"nodes": [{"name": "deps"}]}, body="Remplace #51\n## Withdrawn\n- bump x"),
                                  node(51, "dependabot/npm_and_yarn/frontend/x", "main")]
        self.github.aliased = {"n7": {"number": 7, "title": "feat: thing", "state": "OPEN", "url": "i/7", "body": "", "labels": {"nodes": []},
                                      "comments": {"nodes": []}}}
        self.assertEqual(self.flow.refresh(), "")
        rels = {r["version"]: r for r in self.cache()["gh"]}
        self.assertEqual(list(rels), [V, "auto-2026-11-03", "auto-2026-11-04", "deps-2026-11"])
        auto, directed, deps = rels["auto-2026-11-03"], rels["auto-2026-11-04"], rels["deps-2026-11"]
        self.assertEqual((auto["kind"], [p["number"] for p in auto["prs"]], [r["state"] for r in auto["runs"]], [i["number"] for i in auto["issues"]]),
                         ("auto", [40], ["merged"], [7]))
        self.assertEqual((directed["direction"], directed["routines"], directed["prs"]), ("Stabiliser", ["r1"], []))
        self.assertIn("pas encore coupée", directed["vs_main"]["error"])
        self.assertEqual((deps["withdrawn"], [(d["number"], d["named"]) for d in deps["dependabot"]], deps["prs"][0]["demo_due"]),
                         (["bump x"], [(51, True)], False))
        self.assertEqual(sorted(d["number"] for d in self.cache()["deps"]), [50, 51])

    def test_a_busy_read_is_mute_when_the_caller_does_not_wait(self):
        self.flow._sync._busy.acquire()
        try:
            self.assertEqual(self.flow.refresh(wait=False), "")
        finally:
            self.flow._sync._busy.release()
        self.assertFalse((self.home / "runtime/console-gh.json").exists())

    def test_without_a_usable_catalogue_nothing_is_asked_for(self):
        (self.home / "core/etc/proofs.json").write_text("{}")
        self.flow.refresh()
        issue = self.cache()["gh"][0]["issues"][0]
        self.assertEqual(issue["proof"], {"line": "preuve: planche · thèmes sombre", "bad": True}, "an unknown type counts as absent")

    def test_the_ship_facts_read_the_checkout(self):
        self.git.answers = {("diff-tree",): "docs/architecture/metrics-history.md\n", ("rev-parse",): "par1\n",
                            ("show", "--format="): "+| _in preparation_ | x |\n", ("ls-tree",): "frontend/content/release-notes/v1.6.0.md\n",
                            ("log", "-1"): "n1\n", ("log", "--reverse"): "\x1eaaa\x1ffeat: x (#9)\nfrontend/a.vue\n"}
        self.flow.refresh()
        facts = self.cache()["gh"][0]["ship_facts"]
        self.assertEqual((facts["ledger"]["only_ledger"], facts["ledger"]["row"], facts["ledger"]["parent"]), (True, "_in preparation_", "par1"))
        self.assertEqual((facts["notes"]["missing"], facts["notes"]["after"]), (["v1.6.0.en.md"], [{"sha": "aaa", "pr": 9, "subject": "feat: x (#9)"}]))
        self.assertIn("lexicon_error", facts["notes"])


class Diff(Case):
    PATCH = "diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1,2 +1,3 @@\n a\n-b\n+c\n+d\n"

    def setUp(self):
        super().setUp()
        self.flow.refresh()
        self.git.answers = {("diff", "-M", "--no-color", "--no-ext-diff", "--no-textconv", "--numstat"): "2\t1\tx\0",
                            ("diff", "-M", "--no-color", "--no-ext-diff", "--no-textconv", "--name-status"): "M\0x\0",
                            ("diff", "-M", "--no-color", "--no-ext-diff", "--no-textconv", "-U3"): self.PATCH}

    def test_the_patch_is_cut_into_files_and_numbered_hunks(self):
        d = self.flow.pull(V, 9, diff="3")
        self.assertEqual((d["n"], d["sha"], d["base"], d["ctx"]), (9, "sha9", f"origin/release/{V}", "3"))
        f = d["files"][0]
        self.assertEqual((f["path"], f["status"], f["additions"], f["deletions"]), ("x", "M", 2, 1))
        self.assertEqual([(x["t"], x["old"], x["new"]) for x in f["hunks"][0]["lines"]], [(" ", 1, 1), ("-", 2, None), ("+", None, 2), ("+", None, 3)])

    def test_an_object_the_checkout_lacks_is_fetched_once(self):
        self.git.missing = {"sha9"}
        d = self.flow.pull(V, 9, diff="3")
        self.assertEqual((self.git.fetched[-1], "files" in d), (("pull/9/head",), True))

    def test_a_diff_is_kept_by_sha_and_context(self):
        a = self.flow.pull(V, 9, diff="3")
        self.git.answers.clear()
        self.assertIs(self.flow.pull(V, 9, diff="3"), a)

    def test_a_pr_the_release_does_not_hold_is_none_and_a_merged_one_reads_its_merge_commit(self):
        self.assertIsNone(self.flow.pull(V, 99, diff="3"))
        self.assertEqual(self.flow._sync.diff(5, "3")["base"], "mc5^1")
        self.assertIn("absente", self.flow._sync.diff(404, "3")["error"])


if __name__ == "__main__":
    unittest.main()
