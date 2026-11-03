"""The instance rules (domain.instance), InstanceNew's refusals and InstanceLink (the issue an instance files, the PRs the mother reads),
at the service tier: fakes for git and gh, a throwaway home, no process."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from guildery.domain import instance as rules  # noqa: E402
from guildery.repository.command import Answer  # noqa: E402
from guildery.repository.git import GitError  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.instance_link import InstanceLink  # noqa: E402
from guildery.service.instance_new import InstanceNew, Spec  # noqa: E402
from guildery.service.ledger import Ledger  # noqa: E402

NOW = datetime(2026, 11, 3, 12, 0, 0, tzinfo=timezone.utc)
ROSTER = {"models": {"a": 1}, "departments": [{"id": "governor"}, {"id": "ops"}, {"id": "product"}, {"id": "tech"}]}
WORKFLOWS = {
    "version": 1,
    "threads": {"scope": {"lead": "product", "voices": ["tech", "product", "owner"]}, "committee": {"lead": "committee", "voices": ["ops"]},
                "dept-tech": {"lead": "tech", "voices": []}},
    "roles": [["a", None, None], ["b", "ops", None], ["c", "tech", "pr"], ["d", "tech", None]],
    "topic_owners": ["tech", "ops"],
    "issue_gestures": {"1": "tech", "2": "ops"},
}


class Rules(unittest.TestCase):
    def test_values_that_cannot_go_between_double_quotes_are_refused(self):
        for bad in ('De"mo', "a$b", "a`b", "a\\b", "a\nb"):
            with self.assertRaisesRegex(rules.Invalid, "^--name: no quote"):
                rules.plain("--name", bad)
        self.assertEqual(rules.plain("--name", "Démo 1"), "Démo 1")

    def test_repo_is_owner_slash_name(self):
        self.assertEqual(rules.check_repo("acme/demo.x-1"), "acme/demo.x-1")
        self.assertEqual(rules.check_repo(""), "")
        for bad in ("demo", "a/b/c", "a b/c"):
            with self.assertRaises(rules.Invalid):
                rules.check_repo(bad)

    def test_departments_are_sorted_once_known_and_the_governor_is_among_them(self):
        self.assertEqual(rules.keep_departments(" product, governor ,ops,ops,", ROSTER), ["governor", "ops", "product"])
        self.assertEqual(rules.keep_departments("", ROSTER), [])
        with self.assertRaisesRegex(rules.Invalid, "not in departments/roster.json: nope"):
            rules.keep_departments("governor,nope", ROSTER)
        with self.assertRaisesRegex(rules.Invalid, "governor is required"):
            rules.keep_departments("ops", ROSTER)

    def test_the_conf_says_what_the_instance_has_and_nothing_of_the_guilderys_product(self):
        text = rules.instance_conf("Demo", "acme/demo", "/srv/demo")
        self.assertIn('INSTANCE_NAME="Demo"\nPRODUCT_NAME="Demo"\nPRODUCT_PITCH=""\nRELEASE_NOTES_URL=""\n', text)
        self.assertIn('INKLYNE_REPO="acme/demo"\nINKLYNE_DIR="/srv/demo"\n', text)
        self.assertIn('MODULES_OFF="verify stacks release-watch discord"', text)
        for bind in ("STACK", "CONSOLE", "REVIEW"):
            self.assertIn(f'{bind}_BIND="127.0.0.1"\n', text)
        none = rules.instance_conf("Demo")
        self.assertIn('INKLYNE_REPO=""   # the product\'s GitHub owner/name: none yet\n', none)
        self.assertIn('INKLYNE_DIR=""    # the product\'s checkout: none yet\n', none)

    def test_the_cut_keeps_what_the_departments_kept_name(self):
        keep = ["governor", "ops", "product"]
        self.assertEqual([d["id"] for d in rules.cut_roster(ROSTER, keep)["departments"]], ["governor", "ops", "product"])
        self.assertEqual(rules.cut_roster(ROSTER, keep)["models"], {"a": 1})
        w = rules.cut_workflows(WORKFLOWS, keep)
        self.assertEqual(w["threads"], {"scope": {"lead": "product", "voices": ["product"]}, "committee": {"lead": "committee", "voices": ["ops"]}})
        self.assertEqual(w["roles"], [["a", None, None], ["b", "ops", None], ["c", None, "pr"]])   # tech's item kept without it, its plain row dropped
        self.assertEqual((w["topic_owners"], w["issue_gestures"], w["version"]), (["ops"], {"2": "ops"}, 1))

    def test_the_layout_is_one_line_per_key_and_per_entry(self):
        self.assertEqual(rules.layout({"_doc": "é\"", "steps": [], "gates": ["a", "b"], "threads": {"x": {"k": [1, 2]}}, "n": 1}),
                         '{\n  "_doc": "é\\"",\n  "steps": [],\n  "gates": [\n    "a",\n    "b"\n  ],\n  "threads": {\n    "x": {"k":[1,2]}\n  },\n  "n": 1\n}\n')


class New(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name).resolve()
        (self.src / "departments").mkdir()
        (self.src / "departments/roster.json").write_text(json.dumps(ROSTER))
        self.calls = []

    def new(self):
        return InstanceNew(self.src, run=lambda argv, **kw: self.calls.append(argv) or Answer(0), environ={})

    def test_refusals_run_nothing_and_leave_nothing(self):
        for spec, why in ((Spec("De\"mo"), "no quote"), (Spec("Demo", repo="demo"), "owner/name"), (Spec("Demo", depts="ops"), "governor is required"),
                          (Spec("Demo", depts="governor,nope"), "not in departments")):
            r = self.new().create(str(self.src / "x"), spec)
            self.assertEqual(r.code, 2, why)
            self.assertIn(why, r.err)
        (self.src / "full").mkdir()
        (self.src / "full/x").write_text("")
        r = self.new().create(str(self.src / "full"), Spec("Demo"))
        self.assertEqual((r.code, r.err), (2, f"instance-new: {self.src}/full exists and is not empty\n"))
        self.assertEqual(self.calls, [])

    def test_an_installed_home_is_never_configured_twice(self):
        events = self.src / "memory/log/events"
        events.mkdir(parents=True)
        (events / "2026-10-06.jsonl").write_text('{"ts": "t", "kind": "install.doctor", "ok": true}\n')
        (self.src / "instance").mkdir()
        (self.src / "instance/instance.conf").write_text("")
        r = self.new().adopt(Spec("Demo"))
        self.assertEqual(r.code, 1)
        self.assertIn("is already installed", r.err)
        self.assertEqual(self.calls, [])

    def test_the_pages_own_install_events_do_not_make_a_home_installed_but_any_other_event_does(self):
        self.assertFalse(InstanceNew._installed(self.src))
        events = self.src / "memory/log/events"
        events.mkdir(parents=True)
        (events / "a.jsonl").write_text('{"kind": "install.doctor"}\n{"kind": "install.configure"}\n')
        self.assertFalse(InstanceNew._installed(self.src))
        (events / "b.jsonl").write_text('{"kind": "tick.ran"}\n')
        self.assertTrue(InstanceNew._installed(self.src))

    def test_check_of_something_that_is_not_an_instance_says_so(self):
        self.assertEqual(self.new().check(str(self.src / "nope")).code, 2)
        r = self.new().check(str(self.src))
        self.assertEqual((r.code, r.err), (2, f"instance-new: {self.src}: not an instance (no bin/tick, guildery.conf)\n"))


class FakeGit:
    def __init__(self, upstream=True):
        self.upstream, self.calls = upstream, []

    def read(self, *args):
        self.calls.append(args)
        if args[:3] == ("remote", "get-url", "upstream"):
            if not self.upstream:
                raise GitError("no such remote", 2, "")
            return "/engine.git"
        if args[0] == "merge-base":
            return "e" * 40
        raise AssertionError(args)


class Gh:
    """`gh(argv)`: records every call; `fail` is the first two words that exit 1; `pr list` answers `prs`."""

    def __init__(self):
        self.calls, self.fail, self.prs = [], set(), []

    def __call__(self, argv):
        self.calls.append(list(argv))
        if " ".join(argv[:2]) in self.fail:
            return Answer(1, "", "gh: boom\n")
        if argv[:2] == ["pr", "list"]:
            return Answer(0, json.dumps(self.prs))
        if argv[:2] == ["issue", "create"]:
            return Answer(0, "Creating issue\n\nhttps://github.com/owner/engine/issues/42\n")
        return Answer(0)

    def shapes(self):
        return [c[:2] + [a for a in c[2:3] if a.isdigit()] for c in self.calls]


class Link(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.store = StateStore(self.home, clock=lambda: NOW)
        self.gh, self.git = Gh(), FakeGit()
        (self.home / "operating").mkdir()
        (self.home / "operating/modules.json").write_text(json.dumps({"modules": [{"id": "gestion-horaires"}]}))

    def link(self, **kw):
        ledger = Ledger(self.store, Settings.load(self.home, {}), home=self.home, clock=lambda: NOW)
        args = dict(git=self.git, gh=self.gh, store=self.store, ledger=ledger, engine_repo="owner/engine", instance_name="Mauricio",
                    inbox=self.home / "bridge/inbox", runtime=self.home / "runtime", clock=lambda: NOW)
        return InstanceLink(self.home, **{**args, **kw})

    def events(self):
        return [json.loads(l) for f in sorted((self.home / "memory/log/events").glob("*.jsonl")) for l in f.read_text().splitlines()]


class Request(Link):
    def test_one_labelled_issue_with_its_card_scope_and_engine_commit_and_one_event(self):
        body = self.home / "body.md"
        body.write_text("Pointer les heures.\n\n")
        r = self.link().request("Badgeuse", body_file=str(body), scope="module:gestion-horaires", card="c12")
        self.assertEqual((r.code, r.out), (0, "https://github.com/owner/engine/issues/42\n"))
        self.assertEqual([c[:3] for c in self.gh.calls[:2]], [["label", "create", "demande-instance"], ["label", "create", "instance:mauricio"]])
        issue = self.gh.calls[2]
        self.assertEqual(issue[issue.index("--title") + 1], "[Mauricio] Badgeuse")
        self.assertEqual([issue[i + 1] for i, a in enumerate(issue) if a == "--label"], ["demande-instance", "instance:mauricio"])
        self.assertEqual(issue[issue.index("--body") + 1],
                         f"Pointer les heures.\n\n---\nDemande de l'instance Mauricio (bin/instance-request).\n- Portée : module:gestion-horaires\n"
                         f"- Carte d'origine : c12\n- Moteur de l'instance : {'e' * 40}")
        [e] = self.events()
        self.assertEqual({k: e[k] for k in ("kind", "instance", "repo", "number", "scope")},
                         {"kind": "instance.request", "instance": "Mauricio", "repo": "owner/engine", "number": 42, "scope": "module:gestion-horaires"})

    def test_refused_in_the_mother_without_a_name_or_repo_or_with_an_unknown_scope_and_nothing_is_called(self):
        cases = ((dict(git=FakeGit(upstream=False)), {}, "no `upstream` remote"), (dict(instance_name=""), {}, "INSTANCE_NAME is empty"),
                 (dict(engine_repo=""), {}, "ENGINE_REPO is empty"), ({}, dict(scope="module:absent"), "not a module of operating/modules.json"),
                 ({}, dict(scope="engine"), "core or module:<id> expected"), ({}, dict(body_file="/nope/x"), "is not readable"))
        for init, kw, why in cases:
            r = self.link(**init).request("T", **kw)
            self.assertEqual(r.code, 2, why)
            self.assertIn(why, r.err)
        self.assertEqual((self.gh.calls, self.events()), ([], []))

    def test_a_gh_failure_is_one_after_gh_says_why_and_logs_nothing(self):
        self.gh.fail = {"issue create"}
        r = self.link().request("T")
        self.assertEqual((r.code, r.err), (1, "gh: boom\ninstance-request: gh issue create -R owner/engine failed (can this gh write issues there?)\n"))
        self.assertEqual(self.events(), [])


PR = {"number": 25, "title": "fix:\twake", "headRefName": "demo/fixes", "url": "https://github.com/owner/engine/pull/25", "createdAt": "2026-10-07T09:28:00Z"}
CARD = "2026-10-07-pr25"


class Review(Link):
    def setUp(self):
        super().setUp()
        self.git.upstream = False   # the mother
        self.gh.prs = [PR]

    def frame(self, landed=None, answer="", from_="director", mtime=None):
        (self.home / "memory/log/proposals").mkdir(parents=True, exist_ok=True)
        (self.home / f"memory/log/proposals/{CARD}.json").write_text(json.dumps({"proposals": [{"id": CARD}]}))
        ev = self.home / "memory/log/events"
        ev.mkdir(parents=True, exist_ok=True)
        lines = [{"kind": "land.ok", "slug": f"improve-{CARD}", "commits": landed}] if landed else []
        (ev / "2026-10-07.jsonl").write_text("".join(json.dumps(e) + "\n" for e in lines))
        if answer:
            box = self.home / "bridge/inbox/processed"
            box.mkdir(parents=True, exist_ok=True)
            (box / f"2026-{answer}.md").write_text(f"---\nfrom: {from_}\nproposal: {CARD}\nanswer: {answer}\n---\nnote privée\n")

    def test_a_new_pr_is_one_message_to_ops_one_mark_one_event_and_only_once(self):
        r = self.link().review_prs()
        self.assertEqual((r.code, r.err), (0, ""))
        [msg] = (self.home / "bridge/inbox").glob("*.md")
        head, body = msg.read_text().split("\n---\n", 1)
        self.assertEqual(head.splitlines()[1:6], ["from: instance-prs", "to: ops", "thread: proposal-2026-11-03-pr25", "pr: 25", "channel: console"])
        self.assertIn("« fix: wake » (branche `demo/fixes`, ouverte le 2026-10-07T09:28:00Z)", body)
        self.assertEqual((self.home / "runtime/instance-prs/25").read_text(), "demo/fixes\n")
        self.assertEqual([e["kind"] for e in self.events()], ["instance.pr.seen"])
        self.link().review_prs()
        self.assertEqual((len(list((self.home / "bridge/inbox").glob("*.md"))), len(self.events())), (1, 1))

    def test_a_landed_card_comments_once_then_closes_and_a_failed_close_is_retried_without_a_second_comment(self):
        self.frame(landed=["1a2b3c4", "5d6e7f8"], answer="go")
        self.gh.fail = {"pr close"}
        r = self.link().review_prs()
        self.assertEqual(self.gh.shapes(), [["pr", "list"], ["pr", "comment", "25"], ["pr", "close", "25"]])
        self.assertIn("gh pr close 25 failed (commented)", r.err)
        self.assertIn("1a2b3c4, 5d6e7f8", self.gh.calls[1][self.gh.calls[1].index("--body") + 1])
        self.gh.calls.clear()
        self.gh.fail = set()
        self.link().review_prs()
        self.assertEqual(self.gh.shapes(), [["pr", "list"], ["pr", "close", "25"]])
        e = self.events()[-1]
        self.assertEqual({k: e[k] for k in ("kind", "pr", "card", "reason", "commits")},
                         {"kind": "instance.pr.closed", "pr": 25, "card": CARD, "reason": "landed", "commits": ["1a2b3c4", "5d6e7f8"]})
        self.assertFalse((self.home / "runtime/instance-prs/25.commented").exists())

    def test_a_card_he_closed_closes_the_pr_with_a_fixed_text_a_card_waiting_for_its_go_leaves_it(self):
        self.frame(answer="later")
        self.link().review_prs()
        self.assertEqual(self.gh.shapes(), [["pr", "list"]])
        for f in (self.home / "bridge/inbox/processed").glob("*.md"):
            f.unlink()
        self.frame(answer="close")
        self.gh.calls.clear()
        self.link().review_prs()
        close = self.gh.calls[1]
        self.assertEqual(close[:3], ["pr", "close", "25"])
        self.assertIn(CARD, close[close.index("--comment") + 1])
        self.assertNotIn("note privée", close[close.index("--comment") + 1])

    def test_nothing_in_an_instance_or_without_engine_repo_and_a_failed_listing_is_a_line_on_stderr(self):
        self.git.upstream = True
        self.assertEqual(self.link().review_prs(), self.link().review_prs().__class__())
        self.git.upstream = False
        self.link(engine_repo="").review_prs()
        self.assertEqual(self.gh.calls, [])
        self.gh.fail = {"pr list"}
        r = self.link().review_prs()
        self.assertRegex(r.err, r"^\d{4}-\d\d-\d\dT[\d:]+[+-]\d\d:\d\d instance-prs: gh pr list -R owner/engine failed\n$")
        self.assertFalse((self.home / "runtime/instance-prs").exists())


if __name__ == "__main__":
    unittest.main()
