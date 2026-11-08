"""guildery.domain.board_flow: the YAML subset reader a board is declared with (stdlib only, no dependency),
and the flow (columns, steps, entry and exit conditions) core/etc/board-self.yaml declares, kept in agreement with stage.py."""
import dataclasses
import re
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))
from guildery.domain import board_flow as B  # noqa: E402
from guildery.domain import stage as S  # noqa: E402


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


GOOD = """\
board: self
mode: orchestrated
columns:
  - id: a
    label: Colonne A
    steps: [one, two]
  - id: b
    label: Colonne B
    steps: [three]
steps:
  - id: one
    label: Un
    column: a
    enters:
      - from: start
        when: la carte est créée
    exits:
      - to: two
        when: le cadrage est écrit
  - id: two
    label: Deux
    column: a
    optional: true
    enters:
      - from: one
        when: le cadrage est écrit
    exits:
      - to: three
        when: le Directeur dit Go
        verdict: go
  - id: three
    label: Trois
    column: b
    enters:
      - from: two
        when: le Directeur dit Go
"""


class FlowTest(unittest.TestCase):
    def assertRefused(self, text: str, *needles: str):
        with self.assertRaises(ValueError) as cm:
            B.flow_of(text)
        for needle in needles:
            self.assertIn(needle, str(cm.exception))

    def edit(self, old: str, new: str) -> str:
        self.assertIn(old, GOOD)
        return GOOD.replace(old, new, 1)

    def test_loads_columns_and_steps_in_order_into_a_frozen_flow(self):
        flow = B.flow_of(GOOD)
        self.assertEqual([c.id for c in flow.columns], ["a", "b"])
        self.assertEqual([c.label for c in flow.columns], ["Colonne A", "Colonne B"])
        self.assertEqual(flow.columns[0].steps, ("one", "two"))
        self.assertEqual([s.id for s in flow.steps], ["one", "two", "three"])
        one, two, three = flow.steps
        self.assertEqual((one.label, one.column, one.optional), ("Un", "a", False))
        self.assertTrue(two.optional)
        self.assertEqual((one.enters[0].source, one.enters[0].when), ("start", "la carte est créée"))
        self.assertEqual((two.exits[0].target, two.exits[0].when, two.exits[0].verdict), ("three", "le Directeur dit Go", "go"))
        self.assertIsNone(one.exits[0].verdict)
        self.assertEqual(three.exits, ())
        with self.assertRaises(dataclasses.FrozenInstanceError):
            flow.steps = ()  # type: ignore[misc]
        with self.assertRaises(dataclasses.FrozenInstanceError):
            one.label = "x"  # type: ignore[misc]

    def test_refuses_a_mode_other_than_orchestrated(self):
        self.assertRefused(self.edit("mode: orchestrated", "mode: classic"), "mode", "orchestrated")
        self.assertRefused(self.edit("mode: orchestrated\n", ""), "mode")

    def test_a_malformed_text_keeps_the_reader_line_number(self):
        self.assertRefused("board: self\n\tmode: x\n", "line 2")

    def test_refuses_an_unknown_step_in_a_column(self):
        self.assertRefused(self.edit("steps: [one, two]", "steps: [one, two, ghost]"), "ghost")

    def test_refuses_a_step_in_no_column(self):
        self.assertRefused(self.edit("steps: [one, two]", "steps: [one]"), "two", "no column")

    def test_refuses_a_step_in_two_columns(self):
        self.assertRefused(self.edit("steps: [three]", "steps: [three, one]"), "one", "two columns")

    def test_refuses_a_step_whose_column_disagrees_with_its_column(self):
        self.assertRefused(self.edit("    column: b\n", "    column: a\n"), "three", "column")

    def test_refuses_a_step_column_that_does_not_exist(self):
        self.assertRefused(self.edit("    column: b\n", "    column: zzz\n"), "three", "zzz")

    def test_refuses_an_exit_to_an_unknown_step(self):
        self.assertRefused(self.edit("      - to: two\n", "      - to: ghost\n"), "one", "ghost")

    def test_refuses_an_exit_without_when(self):
        text = self.edit("      - to: two\n        when: le cadrage est écrit\n", "      - to: two\n")
        self.assertRefused(text, "one", "when")

    def test_refuses_an_enter_without_when(self):
        text = self.edit("      - from: start\n        when: la carte est créée\n", "      - from: start\n")
        self.assertRefused(text, "one", "when")

    def test_refuses_an_exit_without_the_matching_enter(self):
        text = self.edit("    enters:\n      - from: one\n        when: le cadrage est écrit\n", "    enters: []\n")
        self.assertRefused(text, "one", "two", "enter")

    def test_refuses_an_enter_without_the_matching_exit(self):
        text = self.edit("    exits:\n      - to: two\n        when: le cadrage est écrit\n", "    exits: []\n")
        self.assertRefused(text, "one", "two", "exit")

    def test_refuses_an_enter_from_an_unknown_step(self):
        self.assertRefused(self.edit("      - from: one\n", "      - from: ghost\n"), "two", "ghost")

    def test_refuses_a_duplicate_step_id_and_a_missing_label(self):
        self.assertRefused(self.edit("  - id: two\n", "  - id: one\n"), "one", "twice")
        self.assertRefused(self.edit("    label: Deux\n", ""), "two", "label")

    def test_refuses_an_unknown_key(self):
        self.assertRefused(self.edit("    optional: true\n", "    optionnal: true\n"), "two", "optionnal")

    def test_a_step_cannot_be_named_start(self):
        self.assertRefused(self.edit("  - id: one\n", "  - id: start\n"), "start")

    def test_an_optional_that_is_not_a_boolean_is_refused(self):
        self.assertRefused(self.edit("optional: true", "optional: maybe"), "two", "optional")


def _self_stacks() -> list[list[str]]:
    """SELF_STACKS of the console's boardModel.ts, read as text (the Python side never imports TypeScript)."""
    text = (ROOT / "core/console2/app/utils/boardModel.ts").read_text(encoding="utf-8")
    m = re.search(r"SELF_STACKS\s*:\s*Stack\[\]\s*=\s*\[(.*?)\];", text, re.S)
    if not m:
        raise AssertionError("SELF_STACKS not found in core/console2/app/utils/boardModel.ts")
    stacks = [re.findall(r"""["']([^"']+)["']""", inner) for inner in re.findall(r"\[([^\[\]]*)\]", m.group(1))]
    if not stacks or not all(stacks):
        raise AssertionError("SELF_STACKS not found: no column read in core/console2/app/utils/boardModel.ts")
    return stacks


# What the gateway adds to the domain's step_of (core/console2/gateway/guildery_gateway/steps.py): an orchestrated card the Director asked
# to adjust is back in `framing` (adjusting), and one validated or declared ready is in `landing`. A two-entry table, not a
# re-implementation: every other exit target is what stage.step_of(stage.next(...)) says.
GATEWAY_OVERLAYS = {("awaiting-verdict", "reframe"): "framing", ("validation", "go"): "delivering"}

_NOW = datetime(2026, 11, 5, 12, 0, tzinfo=timezone.utc)
_RUNNING = S.RunFacts(status="running", started_at=_NOW)


def _facts(step: str) -> S.CardFacts:
    """An orchestrated CardFacts that stands at `step` (`landing`: the domain's go-sent, the gateway's overlay)."""
    base = dict(id="2026-11-05-x", now=_NOW, mode="orchestrated", framed=True)
    return S.CardFacts(**base | {
        "framing": dict(framed=False),
        "awaiting-verdict": dict(),
        "go-sent": dict(answer="go"),
        "building": dict(answer="go", orchestrator=_RUNNING),
        "validation": dict(answer="go", awaiting="director", validating=True),
        "delivering": dict(answer="go", ready=True),
        "delivered": dict(answer="go", landed=True),
        "closed": dict(answer="close"),
    }[step])


class AgreementTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.flow = B.flow_of((ROOT / "core/etc/board-self.yaml").read_text(encoding="utf-8"))

    def test_steps_and_labels_are_self_workflow_with_landing_after_validation(self):
        got = [(s.id, s.label) for s in self.flow.steps]
        self.assertEqual(len(got), 8)
        at = [sid for sid, _ in got].index("delivering")
        self.assertEqual(got[at - 1][0], "validation")
        self.assertEqual(got[:at] + got[at + 1:], [(s.id, s.label) for s in S.SELF_WORKFLOW])

    def test_columns_are_the_console_self_stacks_filtered_to_the_self_steps(self):
        ids = {s.id for s in self.flow.steps}
        want = [[i for i in stack if i in ids] for stack in _self_stacks()]
        self.assertEqual([list(c.steps) for c in self.flow.columns], [w for w in want if w])

    def test_self_stacks_reader_is_loud_when_the_constant_is_gone(self):
        # the regex must not pass vacuously: it finds the real constant, with real ids
        stacks = _self_stacks()
        self.assertIn("validation", [i for stack in stacks for i in stack])

    def test_the_facts_stand_at_their_step(self):
        for step in self.flow.steps:
            if step.id == "delivering":
                continue   # the domain calls it go-sent: the gateway's overlay
            with self.subTest(step=step.id):
                self.assertEqual(S.step_of(S.stage_of(_facts(step.id))).id, step.id)

    def test_verdict_exits_are_the_verdicts_the_domain_allows_and_lead_where_it_leads(self):
        for step in self.flow.steps:
            with self.subTest(step=step.id):
                f = _facts(step.id)
                declared = {e.verdict: e.target for e in step.exits if e.verdict}
                self.assertEqual(len([e for e in step.exits if e.verdict]), len(declared), "a verdict declared twice")
                allowed = {v.value for v in S.allowed_verdicts(f)} - {S.Verdict.LATER.value}
                self.assertEqual(set(declared), allowed)
                for verdict, target in declared.items():
                    want = GATEWAY_OVERLAYS.get((step.id, verdict)) or S.step_of(S.next(f, S.Verdict(verdict), "x")).id
                    self.assertEqual(target, want, f"{step.id} --{verdict}-->")

    def test_the_optional_steps_are_go_sent_and_validation(self):
        self.assertEqual({s.id for s in self.flow.steps if s.optional}, {"go-sent", "validation"})

    def test_every_step_states_how_to_enter_and_leave_it(self):
        for step in self.flow.steps:
            with self.subTest(step=step.id):
                self.assertTrue(step.enters)
                self.assertEqual(bool(step.exits), step.id not in ("delivered", "closed"))


if __name__ == "__main__":
    unittest.main()
