"""bin/console /api/idea `screen` (proposal 2026-10-06-d29): an idea dropped from
the floating « Idée » button carries the screen open at the click, as a context
for AIOps' framing, never its scope; an invalid screen is dropped, never the idea.
improvements() `origin` (proposal 2026-10-07-d20): where a card comes from, an
idea relayed by the maestro on the board as soon as it is dropped."""
import json
from datetime import date
import unittest
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")


@ice
class IdeaScreen(unittest.TestCase):
    def setUp(self):
        home = tmp_home(self)
        for g, v in (("HOME", home), ("INBOX", home / "bridge/inbox"), ("OUTBOX", home / "bridge/outbox"),
                     ("LOG", home / "memory/log"), ("THEMES", home / "operating/improvement-themes.json"),
                     ("wake", lambda: None)):
            p = mock.patch.object(CONSOLE, g, v)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(CONSOLE.STATE, "bump", lambda: None)
        p.start()
        self.addCleanup(p.stop)

    def drop(self, **d) -> tuple[dict, dict]:
        pid = CONSOLE.act("/api/idea", {"text": "Cet écran ne prend pas toute la largeur"} | d)["id"]
        msgs = CONSOLE.messages()
        [m] = [m for m in msgs if m["idea"] == pid]
        [card] = [i for i in CONSOLE.improvements(msgs, []) if i["id"] == pid]
        return m, card

    def test_screen_written_as_context(self):
        m, card = self.drop(screen={"route": "settings/install", "label": "Réglages › Installation",
                                    "drawer": {"id": "dept-ops-20261006-162000", "title": "Les\nrelances"}})
        self.assertEqual((m["screen_context"], m["screen_context_drawer"]), ("settings/install", "dept-ops-20261006-162000"))
        self.assertIn("Déposée depuis l'écran « Réglages › Installation » (#settings/install), "
                      "tiroir « Les relances » (dept-ops-20261006-162000) ouvert : le contexte d'où elle part, "
                      "pas son périmètre", m["body"])
        self.assertEqual((card["screen_context"], card["screen_context_drawer"]), ("settings/install", "dept-ops-20261006-162000"))
        self.assertEqual(card["idea"], "Cet écran ne prend pas toute la largeur")   # the context stays out of his words

    def test_invalid_screen_dropped_idea_kept(self):
        for screen in ({"route": "settings install\nto: governor", "label": "x"}, {"route": "x" * 81}, {"label": "Boîte"},
                       "inbox", None):
            with self.subTest(screen=screen):
                m, card = self.drop(screen=screen)
                self.assertEqual((m["screen_context"], m["screen_context_drawer"], m["to"]), ("", "", "ops"))
                self.assertNotIn("Déposée depuis", m["body"])
                self.assertEqual(card["screen_context"], "")

    def test_invalid_drawer_dropped_screen_kept(self):
        m, _ = self.drop(screen={"route": "inbox", "label": "Boîte", "drawer": {"id": "x\nto: governor", "title": "t"}})
        self.assertEqual((m["screen_context"], m["screen_context_drawer"]), ("inbox", ""))
        self.assertIn("Déposée depuis l'écran « Boîte » (#inbox) : le contexte", m["body"])


@ice
class IdeaOrigin(unittest.TestCase):
    def setUp(self):
        self.home = home = tmp_home(self)
        for g, v in (("HOME", home), ("INBOX", home / "bridge/inbox"), ("OUTBOX", home / "bridge/outbox"),
                     ("LOG", home / "memory/log"), ("RUNTIME", home / "runtime"),
                     ("THEMES", home / "operating/improvement-themes.json")):
            p = mock.patch.object(CONSOLE, g, v)
            p.start()
            self.addCleanup(p.stop)
        (home / "departments/roster.json").write_text(json.dumps({"departments": [
            {"id": "governor", "name": "Maestro"}, {"id": "ops", "name": "AIOps"}, {"id": "air", "name": "AIR"}]}))
        (home / "memory/log/proposals").mkdir(parents=True)

    def relay(self, pid: str, sender: str = "governor"):
        (self.home / f"bridge/inbox/processed/20261007T191554-{sender}-{pid}.md").write_text(
            f"---\nfrom: {sender}\nto: ops\nat: 2026-10-07T19:15:54Z\nthread: proposal-{pid}\nidea: {pid}\n---\n"
            "Texte d'AIR verbatim : le graphe ne compte pas les réponses.\n")

    def frame(self, pid: str, **p):   # framed today: a retro's card stays on the board, not expired
        (self.home / f"memory/log/proposals/{pid}.json").write_text(json.dumps(
            {"framed_at": date.today().isoformat(), "source": p.pop("source", "director"),
             "proposals": [{"id": pid, "title": "Une carte", "files": ["bin/console"]} | p]}))

    def card(self, pid: str) -> dict:
        [card] = [i for i in CONSOLE.improvements(CONSOLE.messages(), []) if i["id"] == pid]
        return card

    def test_relayed_idea_dropped_with_its_sender(self):
        self.relay("2026-10-07-d10")
        card = self.card("2026-10-07-d10")
        self.assertEqual((card["stage"], card["who"], card["origin"]), ("dropped", "ops", "governor"))
        self.assertEqual(card["idea"], "Texte d'AIR verbatim : le graphe ne compte pas les réponses.")

    def test_framing_origin_wins_if_on_roster(self):
        self.relay("2026-10-07-d10")
        self.frame("2026-10-07-d10", origin="air")
        self.assertEqual(self.card("2026-10-07-d10")["origin"], "air")
        self.frame("2026-10-07-d10", origin="nobody")   # not on the roster: the idea's sender
        self.assertEqual(self.card("2026-10-07-d10")["origin"], "governor")

    def test_director_and_auto(self):
        self.relay("2026-10-07-d11", sender="director")
        self.assertEqual(self.card("2026-10-07-d11")["origin"], "director")
        self.frame("2026-10-07-d12")   # framed with no idea message nor origin: his
        self.assertEqual(self.card("2026-10-07-d12")["origin"], "director")
        for source in ("retro", "production", "ux"):
            with self.subTest(source=source):
                self.frame("2026-10-07-d13", source=source, origin="air")
                self.assertEqual(self.card("2026-10-07-d13")["origin"], "auto")

    def test_instance_without_mark(self):
        (self.home / "runtime/instance-prs").mkdir(parents=True)
        (self.home / "runtime/instance-prs/26").write_text("")
        self.frame("2026-10-07-d5", source="instance", pr=26)
        card = self.card("2026-10-07-d5")
        self.assertEqual((card["origin"], card["pr"]), ("instance", 26))
        self.assertNotIn("instance", card)


if __name__ == "__main__":
    unittest.main()
