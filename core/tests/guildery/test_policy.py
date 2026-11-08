"""guildery.domain.policy: model per role (longest key), item per role, proofs per kind."""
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
            ("shaper", Model("slow", "high")), ("improve-2026-10-08-d1", Model("default", "high")),
            ("review-34", Model("default", "high")), ("demo-3", Model("default", "low")),
            ("governor-ops", Model("default")), ("compact-weekly", Model(None, "high")),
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


class ItemFor(unittest.TestCase):
    def test_the_items_of_the_real_workflows(self):   # role: the item of a session record without scope nor thread
        for role, item in {
            "build-12": "issue-12", "fix-7": "issue-7", "review-34": "pr-34", "improve-x": "proposal-x",
            "demo-3": "issue-3", "postmortem-1.3.10": "postmortem-1.3.10", "brief-ab12": "ask-ab12",
            "compact-x": None, "governor": None, "build-foo": None, "improve-": None,
        }.items():
            with self.subTest(role=role):
                self.assertEqual(REAL.item_for(role), item)

    def test_a_row_is_matched_from_the_start_of_the_role(self):
        self.assertIsNone(REAL.item_for("rebuild-12"))
        self.assertEqual(REAL.item_for("fix-7"), "issue-7")

    def test_the_first_matching_row_wins(self):
        p = Policy.from_docs({"version": 1, "roles": [["a-(\\d+)", "x-{0}"], ["a-", "y"]]})
        self.assertEqual((p.item_for("a-1"), p.item_for("a-z")), ("x-1", "y"))

    def test_malformed_workflows_raise(self):
        for bad in [{}, {"version": 2, "roles": []}, {"version": 1}, {"version": 1, "roles": {}},
                    {"version": 1, "roles": [["(", "x"]]}, {"version": 1, "roles": [["a", ""]]},
                    {"version": 1, "roles": [["a", "x-{3}"]]}, {"version": 1, "roles": [["a", "b", "c"]]}]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    Policy.from_docs(bad)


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
