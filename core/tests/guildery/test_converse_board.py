"""A board's discussion board-self-<stamp> (proposal 2026-11-04-d24): AIOps' turn says it is about the Auto-amélioration board as a whole,
and gets the board's state frozen at its first turn (columns, cards in progress and their session, cards to decide, mode), dated, kept with
the thread and served as is at every later turn; at most 40 lines. A thread of another subject gets no board."""
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.service import _converse as c  # noqa: E402
from guildery.service.proposal_flow import BoardMode, Card  # noqa: E402
from tests.guildery.test_converse import Case  # noqa: E402

THREAD = "board-self-20261104-153000"


def card(cid, step, title="Une carte", run=None):
    return Card({"id": cid, "title": title, "run": run}, step, frozenset())


class FakeFlow:
    def __init__(self, cards, mode=BoardMode("self", "both", "cloud")):
        self.cards, self.reads = cards, 0
        self.modes = SimpleNamespace(get=lambda kind: mode if kind == "self" else None)

    def board(self, kind):
        self.reads += 1
        assert kind == "self", kind
        return list(self.cards)


class BoardThread(Case):
    def setUp(self):
        super().setUp()
        self.put("departments/ops/charter.md", "# AIOps\n## The board (what the console shows)\nIts own words.\n")   # the real charter's heading
        self.flow = FakeFlow([
            card("2026-11-04-d1", "framing"),
            card("2026-11-04-d2", "awaiting-verdict", "Un cadrage à trancher"),
            card("2026-11-04-d3", "validation", "Une paire à valider"),
            card("2026-11-04-d4", "building", "En construction", {"id": "886ac343-aae9", "status": "running", "started_at": "2026-11-04T21:42:17+01:00"}),
            card("2026-11-04-d5", "go-sent", "Go sans session"),
            card("2026-11-04-d6", "delivered", "Livrée", {"id": "a4786a02", "status": "done", "started_at": "2026-11-04T20:09:03+01:00"}),
        ])
        self.cv._flow = self.flow

    def prompt(self, body="où en est le board ?", n=0):
        self.msg(f"bridge/inbox/to-ops/2026110311000{n}-director.md", {"from": "director", "thread": THREAD}, body, self.now)
        p = Path(self.cv.turn("ops", THREAD).prompt).read_text()
        for f in (self.home / "bridge/inbox/to-ops").glob("*.md"):   # handled: the next turn gets only its own message
            f.unlink()
        return p

    @staticmethod
    def board(prompt):
        return prompt.split("\n## This board's state (", 1)[1].split("\n## New messages", 1)[0]

    def test_the_turn_is_about_the_board_and_gets_its_state_columns_progress_verdicts_and_mode(self):
        p = self.prompt()
        self.assertIn(f"Thread `{THREAD}`, about the Auto-amélioration board", p)
        self.assertIn("as a whole, not one card", p)
        b = self.board(p)
        self.assertTrue(b.startswith("frozen when this discussion opened, Tue 2026-11-03 "), b)
        self.assertIn("Check the live sources again before any answer", b)
        self.assertIn("- Execution mode (where a Go starts its session): both, a plain Go goes cloud", b)
        self.assertIn("- Columns: Cadrage 1 · Attente du verdict 1 · Go transmis 1 · Construction 1 · À valider 1 · Livrée 1 · Fermée 0", b)
        self.assertIn("- In progress (2):\n  - `2026-11-04-d4` « En construction » (Construction, session `886ac343` running since 21:42)\n"
                      "  - `2026-11-04-d5` « Go sans session » (Go transmis, no session)", b)
        self.assertIn("- Awaiting the Director's verdict (2):\n  - `2026-11-04-d2` « Un cadrage à trancher » (Attente du verdict, no session)\n"
                      "  - `2026-11-04-d3` « Une paire à valider » (À valider, no session)", b)
        self.assertNotIn("2026-11-04-d6", b)
        self.assertEqual(p.count("\n## This board's state ("), 1)   # one section, never mistaken for the charter's « The board »
        self.assertTrue((self.home / f"bridge/conversations/{THREAD}.board.md").is_file())

    def test_the_state_is_frozen_at_the_first_turn_and_served_as_is_afterwards(self):
        first = self.board(self.prompt())
        self.flow.cards = [card("2026-11-05-d9", "awaiting-verdict", "Arrivée après l'ouverture")]
        self.now = self.now.replace(hour=self.now.hour + 1)
        second = self.board(self.prompt("et maintenant ?", n=1))
        self.assertEqual(first, second)
        self.assertNotIn("2026-11-05-d9", second)
        self.assertEqual(self.flow.reads, 1)

    def test_at_most_forty_lines_the_rest_said_cut(self):
        self.flow.cards = [card(f"2026-11-04-d{i}", "awaiting-verdict", f"Carte {i}") for i in range(80)]
        b = self.board(self.prompt())
        lines = ("## This board's state (" + b).rstrip("\n").split("\n")
        self.assertEqual(len(lines), c.BOARD_LINES)
        self.assertRegex(lines[-1], r"^- \(… \d+ more lines cut: read the board yourself\)$")

    def test_an_unreadable_board_is_said_and_not_frozen(self):
        def boom(kind):
            raise OSError("no state")
        self.flow.board = boom
        p = self.prompt()
        self.assertIn("## This board's state (unreadable, ", p)
        self.assertIn("- Not read (OSError: no state): read it yourself", p)
        self.assertFalse((self.home / f"bridge/conversations/{THREAD}.board.md").exists())

    def test_another_thread_of_ops_gets_no_board(self):
        self.msg("bridge/inbox/to-ops/20261103110000-director.md", {"from": "director", "thread": "dept-ops"}, "bonjour", self.now)
        p = Path(self.cv.turn("ops", "dept-ops").prompt).read_text()
        self.assertNotIn("## This board's state", p)
        self.assertEqual(self.flow.reads, 0)

    def test_board_of_knows_only_the_self_board(self):
        self.assertEqual(c.board_of("board-self"), "self")
        self.assertIsNone(c.board_of("board-production"))
        self.assertIsNone(c.board_of("dept-ops"))
