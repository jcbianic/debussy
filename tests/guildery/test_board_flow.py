"""guildery.domain.board_flow: the YAML subset reader a board is declared with (stdlib only, no dependency)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.domain import board_flow as B  # noqa: E402


class ReaderTest(unittest.TestCase):
    def test_nested_mappings(self):
        text = "board:\n  name: self\n  limits:\n    wip: 3\n    soft: true\nother: x\n"
        self.assertEqual(
            B.read_yaml(text),
            {"board": {"name": "self", "limits": {"wip": "3", "soft": True}}, "other": "x"},
        )

    def test_block_sequence_of_mappings(self):
        text = (
            "stages:\n"
            "  - id: framing\n"
            "    label: Cadrage\n"
            "    optional: true\n"
            "  - id: build\n"
            "    label: Construction\n"
            "    optional: false\n"
            "after: done\n"
        )
        self.assertEqual(
            B.read_yaml(text),
            {
                "stages": [
                    {"id": "framing", "label": "Cadrage", "optional": True},
                    {"id": "build", "label": "Construction", "optional": False},
                ],
                "after": "done",
            },
        )

    def test_block_sequence_of_scalars_and_sequence_inside_an_item(self):
        text = "a:\n  - x\n  - 'y'\nb:\n  - id: s\n    enter:\n      - one\n      - two\n  - id: t\n"
        self.assertEqual(
            B.read_yaml(text),
            {"a": ["x", "y"], "b": [{"id": "s", "enter": ["one", "two"]}, {"id": "t"}]},
        )

    def test_top_level_sequence(self):
        self.assertEqual(B.read_yaml("- a\n- b: 1\n"), ["a", {"b": "1"}])

    def test_inline_lists(self):
        self.assertEqual(
            B.read_yaml("tags: [a, b,c]\nnone: []\nq: ['x, y', \"z\", true]\n"),
            {"tags": ["a", "b", "c"], "none": [], "q": ["x, y", "z", True]},
        )

    def test_scalars_plain_and_quoted(self):
        text = "p: hello world\ns: 'it''s'\nd: \"a: b\"\ne: \"say \\\"hi\\\"\"\nurl: http://x.y/z\nq: 'a # b'\n"
        self.assertEqual(
            B.read_yaml(text),
            {"p": "hello world", "s": "it's", "d": "a: b", "e": 'say "hi"', "url": "http://x.y/z", "q": "a # b"},
        )

    def test_booleans_null_and_empty_value(self):
        self.assertEqual(
            B.read_yaml("a: true\nb: false\nc: null\nd:\ne: 'true'\nf: True\n"),
            {"a": True, "b": False, "c": None, "d": None, "e": "true", "f": "True"},
        )

    def test_comments_and_blank_lines(self):
        text = "# head\n\nstages:  # trailing\n  - id: a # why\n\n    label: 'b' # x\n   \n# end\n"
        self.assertEqual(B.read_yaml(text), {"stages": [{"id": "a", "label": "b"}]})

    def test_apostrophe_and_hash_without_space_in_a_plain_scalar(self):
        self.assertEqual(B.read_yaml("a: it's#fine # c\n"), {"a": "it's#fine"})

    def test_trailing_newline_or_none_and_crlf(self):
        self.assertEqual(B.read_yaml("a: 1"), {"a": "1"})
        self.assertEqual(B.read_yaml("a: 1\n"), {"a": "1"})
        self.assertEqual(B.read_yaml("a: 1\r\nb: 2\r\n"), {"a": "1", "b": "2"})

    def test_empty_document(self):
        self.assertIsNone(B.read_yaml(""))
        self.assertIsNone(B.read_yaml("# only a comment\n\n"))

    def test_quoted_key(self):
        self.assertEqual(B.read_yaml("'a: b': 1\n\"c\": 2\n"), {"a: b": "1", "c": "2"})

    def assertRefused(self, text, line, *words):
        with self.assertRaises(ValueError) as cm:
            B.read_yaml(text)
        msg = str(cm.exception)
        self.assertIn(f"line {line}", msg, msg)
        for w in words:
            self.assertIn(w, msg, msg)

    def test_refuses_a_tab(self):
        self.assertRefused("a:\n\tb: 1\n", 2, "tab")
        self.assertRefused("a: 1\nb:\t2\n", 2, "tab")

    def test_refuses_anchors_and_aliases(self):
        self.assertRefused("a: &x 1\n", 1, "anchor")
        self.assertRefused("a: 1\nb: *x\n", 2, "alias")
        self.assertRefused("a:\n  - *x\n", 2, "alias")

    def test_refuses_block_scalars(self):
        self.assertRefused("a: |\n  text\n", 1, "block")
        self.assertRefused("a: 1\nb: >-\n  text\n", 2, "block")

    def test_refuses_flow_mappings(self):
        self.assertRefused("a: {b: 1}\n", 1, "{")
        self.assertRefused("a: [x, {b: 1}]\n", 1, "{")
        self.assertRefused("a: [[x], y]\n", 1, "nested")

    def test_refuses_a_duplicate_key(self):
        self.assertRefused("a: 1\nb: 2\na: 3\n", 3, "duplicate", "a")
        self.assertRefused("l:\n  - id: x\n    id: y\n", 3, "duplicate", "id")

    def test_refuses_bad_indentation(self):
        self.assertRefused("a:\n   b: 1\n", 2, "indent")  # 3 spaces
        self.assertRefused("a:\n    b: 1\n", 2, "indent")  # 4 under a 0-indent key
        self.assertRefused("a: 1\n  b: 2\n", 2, "indent")  # deeper with no parent opener
        self.assertRefused("a:\n  b: 1\n c: 2\n", 3, "indent")  # odd dedent
        self.assertRefused("a:\n  b:\n    c: 1\n  d:\n e: 2\n", 5, "indent")

    def test_refuses_a_document_marker(self):
        self.assertRefused("---\na: 1\n", 1, "---")
        self.assertRefused("a: 1\n---\nb: 2\n", 2, "---")

    def test_refuses_other_unsupported_forms(self):
        self.assertRefused("a: [x\n", 1, "]")
        self.assertRefused("a: 'open\n", 1, "quote")
        self.assertRefused("a: b: c\n", 1, ":")
        self.assertRefused("just text\nmore\n", 1)
        self.assertRefused("- - a\n", 1, "nested")


if __name__ == "__main__":
    unittest.main()
