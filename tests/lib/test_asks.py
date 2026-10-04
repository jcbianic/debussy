import json
import unittest

from tests.support import tmp_home
import asks

FIRST = "2026-10-01 Ship 1.3.11 now? — options: A) CI / CD first / B) wait — context: QA is green"
ASKS_MD = f"""# Asks

- [ ] {FIRST}
  except the mobile shots.
Notes:
  not part of any entry
- [ ] 2026-10-02 Plain question
""" + "".join(f"- [x] 2026-09-0{i} closed {i} (answered 2026-09-0{i} A)\n" for i in range(1, 10))


class AskKey(unittest.TestCase):
    def test_ignores_answered(self):
        self.assertEqual(asks.ask_key("2026-10-01 Q? (answered 2026-10-02 B)"), asks.ask_key("2026-10-01 Q?"))
        self.assertNotEqual(asks.ask_key("2026-10-01 Q?"), asks.ask_key("2026-10-01 R?"))

    def test_first_90_chars(self):
        self.assertEqual(asks.ask_key("x" * 90 + "a"), asks.ask_key("x" * 90 + "b"))


class ParseAsks(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)

    def test_missing_file(self):
        self.assertEqual(asks.parse_asks(), {"open": [], "closed": []})

    def test_entries(self):
        asks.ASKS.write_text(ASKS_MD)
        got = asks.parse_asks()
        first, plain = got["open"]
        self.assertEqual(first, {
            "key": asks.ask_key(FIRST), "date": "2026-10-01", "question": "Ship 1.3.11 now?",
            "options": [{"key": "A", "label": "CI / CD first"}, {"key": "B", "label": "wait"}],
            "context": "QA is green except the mobile shots.",
            "raw": FIRST + " except the mobile shots.",
        })
        self.assertEqual((plain["question"], plain["options"], plain["context"]), ("Plain question", [], ""))
        # The last 8 closed, newest first.
        self.assertEqual([c["date"] for c in got["closed"]], [f"2026-09-0{i}" for i in range(9, 1, -1)])


class ReadBrief(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)

    def test_card_or_none(self):
        (asks.BRIEFS / "k1.json").write_text(json.dumps({"key": "k1", "summary": "s"}))
        (asks.BRIEFS / "k2.json").write_text(json.dumps({"key": "other"}))
        (asks.BRIEFS / "k3.json").write_text("{not json")
        (asks.BRIEFS / "k4.json").write_text("[]")
        self.assertEqual(asks.read_brief("k1"), {"key": "k1", "summary": "s"})
        for k in ("k2", "k3", "k4", "missing"):
            with self.subTest(key=k):
                self.assertIsNone(asks.read_brief(k))
