"""guildery.domain.policy: model per role (longest key), department per thread, scope per role, proofs per kind."""
import json
import sys
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))
from guildery.domain.policy import Model, Policy  # noqa: E402


def doc(name):
    return json.loads((ROOT / "core/etc" / name).read_text())


MODELS = {"_doc": "x", "build": {"model": "default"}, "release": {"model": "x"},
          "release-review": {"model": "slow", "effort": "max"}, "compact": {"effort": "high"}}
REAL = Policy.from_docs(doc("workflows.json"), doc("model-policy.json"), doc("proofs.json"))


class ModelFor(unittest.TestCase):
    P = Policy.from_docs(doc("workflows.json"), MODELS)

    def test_longest_key_that_equals_the_role_or_prefixes_it(self):
        for role, expected in [
            ("build", Model("default")), ("build-2026", Model("default")), ("build-12-x", Model("default")),
            ("release-review", Model("slow", "max")), ("release-review-1.3.10", Model("slow", "max")),
            ("release-manager-1.3.10", Model("x")),   # `release-` matches, `release-review-` does not
            ("compact-weekly", Model(None, "high")),
        ]:
            with self.subTest(role=role):
                self.assertEqual(self.P.model_for(role), expected)

    def test_a_key_is_a_prefix_only_up_to_a_dash(self):
        self.assertIsNone(self.P.model_for("builder"))
        self.assertIsNone(self.P.model_for("compactor-1"))

    def test_a_role_with_no_key_is_unchanged(self):
        self.assertIsNone(self.P.model_for("governor"))
        self.assertIsNone(self.P.model_for(""))

    def test_underscore_keys_are_documentation(self):
        self.assertIsNone(Policy.from_docs(doc("workflows.json"), {"_doc": {"model": "slow"}}).model_for("_doc"))

    def test_real_model_policy(self):
        for role, expected in [
            ("grill-topic-x", Model("slow", "high")), ("grill-judge", Model("slow", "high")), ("shaper", Model("slow", "high")),
            ("release-review-1.3.10", Model("slow", "max")), ("improve-2026-10-08-d1", Model("default", "high")),
            ("review-34", Model("default", "high")), ("demo-3", Model("default", "low")),
            ("committee", Model("slow")), ("governor-ops", Model("default")), ("compact-weekly", Model(None, "high")),
        ]:
            with self.subTest(role=role):
                self.assertEqual(REAL.model_for(role), expected)
        self.assertIsNone(REAL.model_for("governor"))

    def test_a_malformed_entry_raises(self):
        with self.assertRaises(ValueError):
            Policy.from_docs(doc("workflows.json"), {"build": "default"})

    def test_policy_entries_accept_skill_and_enabled_and_reject_bad_types(self):
        p = Policy.from_docs(doc("workflows.json"), {"review": {"model": "default", "skill": "tdd", "enabled": False},
                                                     "build": {"model": "default"}})
        self.assertEqual(p.model_for("review-3"), Model("default", None, "tdd", False))
        self.assertEqual(p.model_for("build"), Model("default"))
        self.assertEqual((p.model_for("build").skill, p.model_for("build").enabled), (None, None))
        for bad in [{"enabled": "no"}, {"enabled": 0}, {"skill": "../x"}, {"skill": "a/b"}, {"skill": ""}, {"skill": 3}]:
            with self.subTest(entry=bad):
                with self.assertRaises(ValueError):
                    Policy.from_docs(doc("workflows.json"), {"review": bad})

    def test_entries_come_in_file_order_without_the_doc_key(self):
        p = Policy.from_docs(doc("workflows.json"), {"_doc": "x", "grill": {"model": "slow"}, "build": {}})
        self.assertEqual(list(p.entries()), ["grill", "build"])


class DeptFor(unittest.TestCase):
    def test_the_lead_of_a_thread(self):   # tests/test_workflows.py THREADS, "no `to`" column
        for thread, lead in [
            ("scope-1.3.10", "product"), ("grill-1.3.10", "product"), ("grill-topic-x", "governor"),
            ("proposal-x", "ops"), ("dept-tech", "tech"), ("committee-2026-10-05", "committee"), ("issue-12", "governor"),
        ]:
            with self.subTest(thread=thread):
                self.assertEqual(REAL.dept_for(thread), lead)

    def test_longest_prefix_wins(self):   # grill-topic- before grill-
        self.assertEqual(REAL.dept_for("grill-topic-y"), "governor")
        self.assertEqual(REAL.dept_for("grill-1.3.10"), "product")

    def test_a_second_conversation_on_the_same_subject_has_the_same_lead(self):
        self.assertEqual(REAL.dept_for("dept-qa-20261102-101500"), "qa")
        self.assertEqual(REAL.dept_for("scope-1.3.10-20261102-101500"), "product")

    def test_no_thread_the_governor(self):
        self.assertEqual(REAL.dept_for(""), "governor")
        self.assertEqual(REAL.dept_for("scope"), "governor")   # the bare prefix is no thread: `<prefix>-` is needed

    def test_voices(self):
        self.assertEqual(REAL.voices_for("scope-1.3.10"), ("product", "tech", "qa", "marketing"))
        self.assertEqual(REAL.voices_for("dept-tech"), ())
        self.assertEqual(REAL.voices_for("nothing-1"), ())

    def test_own_documents(self):
        w = {"version": 1, "threads": {"a": {"lead": "x", "voices": []}, "a-b": {"lead": "owner", "voices": ["y"]}},
             "roles": [], "topic_owners": ["x"], "issue_gestures": {}}
        p = Policy.from_docs(w)
        self.assertEqual(p.dept_for("a-1"), "x")
        self.assertEqual(p.dept_for("a-b-1"), "1")   # owner: what the prefix leaves
        self.assertEqual(p.voices_for("a-b-1"), ("y",))

    def test_topic_owners_and_gestures_are_the_files(self):
        self.assertEqual(REAL.topic_owners, ("product", "tech"))
        self.assertEqual(REAL.issue_gestures["go"], "governor")
        self.assertEqual(set(REAL.issue_gestures), {"go", "reframe", "capture", "mockup"})

    def test_malformed_workflows_raise(self):
        for bad in [{}, {"version": 2}, {"version": 1, "threads": []},
                    {"version": 1, "threads": {"a": {"lead": ""}}, "roles": [], "topic_owners": [], "issue_gestures": {}},
                    {"version": 1, "threads": {}, "roles": [["(", "x", None]], "topic_owners": [], "issue_gestures": {}},
                    {"version": 1, "threads": {}, "roles": [["a", None, "{3}"]], "topic_owners": [], "issue_gestures": {}},
                    {"version": 1, "threads": {}, "roles": [], "topic_owners": "x", "issue_gestures": {}}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Policy.from_docs(bad)


class HolderFor(unittest.TestCase):
    def test_a_cadrage_and_a_grill_are_held_by_their_lead_whoever_spoke_first(self):
        self.assertEqual(REAL.holder_for("scope-1.3.10"), "product")
        self.assertEqual(REAL.holder_for("grill-1.3.10-20261102-101500"), "product")

    def test_a_conversation_that_holds_nothing_has_no_holder(self):
        self.assertEqual(REAL.holder_for("dept-qa"), "")
        self.assertEqual(REAL.holder_for("issue-12"), "")
        self.assertEqual(REAL.holder_for(""), "")


class RoleScope(unittest.TestCase):
    def test_the_roles_of_tests_test_workflows(self):   # role: (item, dept) for a record without scope nor thread
        for role, (items, dept) in {
            "build-12": (["issue-12"], "tech"), "review-34": (["pr-34"], "qa"), "improve-x": (["proposal-x"], "ops"),
            "grill-1.3.10": (["grill-1.3.10"], "product"), "grill-topic-x": (["grill-topic-x"], "product"),
            "release-review-1.3.10": (["review-1.3.10"], "qa"), "demo-3": (["issue-3"], None),
            "straighten-1.3.10": (["straighten-1.3.10"], "devops"), "postmortem-1.3.10": (["postmortem-1.3.10"], "ops"),
            "brief-ab12": (["ask-ab12"], "governor"), "compact-x": ([], "ops"), "governor": ([], "governor"),
            "dept-tech": ([], "tech"), "build-foo": ([], "tech"), "improve-": ([], "ops"),
        }.items():
            with self.subTest(role=role):
                self.assertEqual(REAL.role_scope(role), (dept, items[0] if items else None))

    def test_a_row_is_matched_from_the_start_of_the_role(self):
        self.assertEqual(REAL.role_scope("rebuild-12"), (None, None))
        self.assertEqual(REAL.role_scope("fix-7"), ("tech", "issue-7"))


class ProofsFor(unittest.TestCase):
    def ids(self, kind):
        return [p.id for p in REAL.proofs_for(kind)]

    def test_a_context_lists_its_proofs(self):
        inklyne = self.ids("product")
        self.assertEqual(inklyne[0], "tests-verts")
        self.assertIn("video-avant-apres", inklyne)
        self.assertEqual(self.ids("release"), ["make-ci", "video-release", "capture-notes"])
        self.assertEqual(self.ids("notes"), ["capture-notes"])
        self.assertEqual(self.ids("amélioration"), ["tests-guildery", "smoke", "capture-console", "video-console"])

    def test_required_proofs(self):
        self.assertEqual([p.id for p in REAL.proofs_for("product") if p.required], ["tests-verts"])
        self.assertEqual([p.id for p in REAL.proofs_for("amélioration") if p.required], ["tests-guildery"])

    def test_a_card_kind_owes_the_proofs_that_name_it(self):
        self.assertEqual(self.ids("ux"), ["capture-console"])
        self.assertEqual(self.ids("fix"), [])
        self.assertEqual(self.ids(""), [])

    def test_proofs_json_is_the_source(self):
        by_id = {p.id: p for p in REAL.proofs_for("product")}
        self.assertTrue(by_id["tests-verts"].when.startswith("Toujours, sauf PR empilée"))   # not the console's built-in line
        self.assertIn("avant-apres.mp4", by_id["video-avant-apres"].how)
        self.assertTrue(by_id["planche"].axes)
        self.assertFalse(by_id["aucune"].axes)

    def test_malformed_proofs_raise(self):
        for bad in [{}, {"version": 1}, {"version": 1, "types": [{}]}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Policy.from_docs(doc("workflows.json"), None, bad)


if __name__ == "__main__":
    unittest.main()
