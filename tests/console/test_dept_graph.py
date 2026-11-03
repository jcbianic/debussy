"""bin/console dept_graph() (Pupitres › Interactions, proposal 2026-10-07-d10): a department's answer in the
thread where another one asked it counts as an edge back to the asker, once per question; an answer with no
question, from outside the roster, or in another thread counts nothing."""
import json
import unittest
from datetime import datetime, timedelta
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")
ROSTER = ("governor", "product", "qa", "tech", "data", "design")


@ice
class DeptGraph(unittest.TestCase):
    def setUp(self):
        home = tmp_home(self)
        (home / "departments/roster.json").write_text(json.dumps({"departments": [{"id": i} for i in ROSTER]}))
        for name, value in (("HOME", home), ("LOG", home / "memory/log"), ("_DEPT_EV", {})):
            p = mock.patch.object(CONSOLE, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.events = home / "memory/log/events"

    def write(self, *evs):
        t = datetime.now(CONSOLE.PARIS) - timedelta(hours=1)
        for i, e in enumerate(evs):
            ts = t + timedelta(minutes=i)
            with (self.events / f"{ts.date().isoformat()}.jsonl").open("a") as f:
                f.write(json.dumps({"ts": ts.isoformat(timespec="seconds")} | e) + "\n")

    def test_answers_paired_with_their_question(self):
        ask = lambda src, dst, th: {"kind": "message.director", "from": src, "to": dst, "thread": th}
        say = lambda src, th: {"kind": "message.guildery", "from": src, "thread": th}
        self.write(
            ask("product", "qa", "t1"), say("qa", "t1"),                         # question then answer
            ask("product", "tech", "t2"), say("tech", "t2"), say("tech", "t2"),  # two answers to one question
            say("design", "t3"),                                                 # an answer with no question
            ask("product", "outsider", "t4"), say("outsider", "t4"),             # outside the roster
            ask("product", "data", "t5"), say("data", "t6"),                     # the answer in another thread
        )
        g = CONSOLE.dept_graph(7)
        self.assertEqual(sorted((e["from"], e["to"], e["kind"], e["n"]) for e in g["edges"]), [
            ("product", "data", "thread", 1), ("product", "qa", "thread", 1), ("product", "tech", "thread", 1),
            ("qa", "product", "thread", 1), ("tech", "product", "thread", 1)])
        counts = {n["id"]: (n["sent"], n["received"]) for n in g["nodes"]}
        self.assertEqual(counts, {"governor": (0, 0), "product": (3, 2), "qa": (1, 1), "tech": (1, 1),
                                  "data": (0, 1), "design": (0, 0)})


if __name__ == "__main__":
    unittest.main()
