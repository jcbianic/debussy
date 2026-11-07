"""bin/auto-merge's path rule (Director 2026-10-05, ask 1908e8d7a7 B): a file
is allowed under AUTO_PATHS or under the scope of the objective the PR serves,
found through memory/log/routines.jsonl; never a protected path."""
import json
import sys
import unittest

from tests.support import ROOT, tmp_home

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.domain import verdict as VD  # noqa: E402
from guildery.repository.git import Git  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.pull_requests import Config, PullRequests  # noqa: E402


def blockers(body):   # the review's blocker lines (guildery.domain.verdict, which bin/auto-merge reads them with)
    return VD.read_verdict([{"body": "## Guildery review\n" + body}]).blockers

PR, ISSUE, SHA = 2101, 2100, "0123456789abcdef0123456789abcdef01234567"
AUTO = ["frontend/tests/", "backend/tests/", "backend/pytest.ini"]
CATALOGUE = {"routines": [
    {"id": "build-time", "title": "t", "goal": "g", "enabled": True, "priority": "normale",
     "paths": ["backend/pyproject.toml", "backend/app/core/"]},
    {"id": "flake", "title": "t", "goal": "g", "enabled": True, "priority": "normale"},
]}


class PathRule(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "core/etc/routines.json").write_text(json.dumps(CATALOGUE))
        (self.home / f"runtime/verify/results/1-pr{PR}-{SHA[:8]}.json").write_text(
            json.dumps({"pr": PR, "sha": SHA, "mode": "fast", "status": "green"}))

    def runs(self, *lines):
        (self.home / "memory/log/routines.jsonl").write_text("".join(json.dumps(r) + "\n" for r in lines))

    def decide(self, *paths, body=f"Closes #{ISSUE}"):
        """The reasons `merge(into="auto")` refuses the PR for (--check), [] when every rule holds."""
        h = self.home
        view = {"number": PR, "baseRefName": "auto/2026-10-10", "state": "OPEN", "isDraft": False, "headRefOid": SHA,
                "headRefName": "auto-build-time", "body": body, "changedFiles": len(paths),
                "commits": [{"committedDate": "2026-10-05T10:00:00Z"}],
                "comments": [{"createdAt": "2026-10-05T11:00:00Z",
                              "body": "## Guildery review\nVerdict: ready for Director\n0 blockers"}]}
        gh = FakeGithub("o/inklyne", prs=[view], rest={f"repos/o/inklyne/pulls/{PR}/files": [{"filename": p, "additions": 3} for p in paths]})
        cfg = Config(home=h, state=h, inklyne=h / "inklyne", repo="o/inklyne", release_branch="release/1.3.14",
                     runtime=h / "runtime", logs=h / "runtime/logs", inbox=h / "bridge/inbox", outbox=h / "bridge/outbox",
                     auto_paths=tuple(AUTO), max_app_loc=0, max_total_loc=400, max_files=15,
                     catalogue=h / "core/etc/routines.json", routine_runs=h / "memory/log/routines.jsonl")
        r = PullRequests(cfg, github=gh, git=Git, store=StateStore(h)).merge(PR, into="auto", check=True)
        return list(r.reasons)

    def test_in_scope_by_issue_merges(self):
        self.runs({"date": "2026-10-05T09:00:00Z", "routine": "build-time", "issue": ISSUE, "pr": None})
        self.assertEqual(self.decide("backend/app/core/config.py", "backend/pyproject.toml", "backend/tests/test_a.py"), [])

    def test_out_of_scope_names_the_scope(self):
        self.runs({"date": "2026-10-05T09:00:00Z", "routine": "build-time", "issue": ISSUE, "pr": PR})
        self.assertEqual(self.decide("backend/app/api/notes.py", "backend/pyproject.toml.bak"), [
            "2 file(s) outside AUTO_PATHS + the scope of objective `build-time` (backend/pyproject.toml backend/app/core/): "
            "backend/app/api/notes.py, backend/pyproject.toml.bak"])

    def test_protected_inside_scope_refused(self):
        self.runs({"date": "2026-10-05T09:00:00Z", "routine": "build-time", "issue": ISSUE, "pr": PR})
        self.assertEqual(self.decide("backend/app/core/auth_tokens.py"), ["protected path (L5): backend/app/core/auth_tokens.py"])

    def test_no_routine_line_is_auto_paths_only(self):
        self.runs({"date": "2026-10-05T09:00:00Z", "routine": "build-time", "issue": 1999, "pr": 1998})
        self.assertEqual(self.decide("backend/app/core/config.py", "backend/tests/test_a.py"), [
            f"1 file(s) outside AUTO_PATHS (no routines.jsonl line for #{PR} or its issues): backend/app/core/config.py"])

    def test_objective_without_scope_or_unknown(self):
        for routine, words in (("flake", "objective `flake` has no file scope"),
                               ("gone", "objective `gone` unknown to core/etc/routines.json")):
            with self.subTest(routine=routine):
                self.runs({"date": "2026-10-05T09:00:00Z", "routine": routine, "issue": ISSUE, "pr": PR})
                self.assertEqual(self.decide("backend/pyproject.toml"),
                                 [f"1 file(s) outside AUTO_PATHS ({words}): backend/pyproject.toml"])

    def test_the_prs_own_line_wins_over_its_issue(self):
        self.runs({"date": "2026-10-05T09:00:00Z", "routine": "flake", "issue": ISSUE, "pr": PR},
                  {"date": "2026-10-05T10:00:00Z", "routine": "build-time", "issue": ISSUE, "pr": None})
        self.assertEqual(self.decide("backend/pyproject.toml"),
                         ["1 file(s) outside AUTO_PATHS (objective `flake` has no file scope): backend/pyproject.toml"])

    def test_hand_edited_protected_entry_is_no_scope(self):
        (self.home / "core/etc/routines.json").write_text(json.dumps({"routines": [
            {"id": "build-time", "paths": ["infra/ci/"]}]}))
        self.runs({"date": "2026-10-05T09:00:00Z", "routine": "build-time", "issue": ISSUE, "pr": PR})
        self.assertEqual(self.decide("infra/ci/build.sh"), [
            "1 file(s) outside AUTO_PATHS (objective `build-time` has no file scope): infra/ci/build.sh",
            "protected path (L5): infra/ci/build.sh"])


class Blockers(unittest.TestCase):
    def test_denials_and_zero_counts_are_not_blockers(self):
        body = ("1. `nit` — developer wording; the first sentence is sufficient, so not a blocker.\n"
                "No blockers, no protected path touched.\n"
                "Blockers: none\n")
        self.assertEqual(blockers(body), 0)

    def test_a_named_blocker_counts(self):
        body = ("1. **blocker** `app/x.py:3` — the guard is missing.\n"
                "2. not fixed since the last round, still a blocker.\n")
        self.assertEqual(blockers(body), 2)
