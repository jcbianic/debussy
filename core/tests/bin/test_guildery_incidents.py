"""bin/guildery incidents [--days N] [--json] [--list] [--cause C] [--card ID] [--board B]: the event log's incidents of the last
days, aggregated per cause (n, p50/p90, share with a remedy, outcomes) or listed; read-only (SUP-2)."""
import io
import json
import sys

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.api.cli import guildery as cli  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.card_journal import CardJournal  # noqa: E402
from guildery.service.sessions import Sessions  # noqa: E402
from guildery.service.supervision import Supervision  # noqa: E402
from tests.guildery.test_supervision_scan import NOW, Gather, iso  # noqa: E402


def v2(episode, cause="run-silent", card="c1", duration_s=600, outcome="cleared", minutes=30, remedies=()):
    return {"ts": iso(minutes), "kind": "incident.card", "v": 2, "episode": episode, "board": "self", "card": card, "cause": cause,
            "detail": "", "step": "building", "since": iso(minutes + duration_s / 60), "until": iso(minutes), "duration_s": duration_s,
            "detected_by": "tick", "remedies": list(remedies), "outcome": outcome}


class Incidents(Gather):
    def setUp(self):
        super().setUp()
        resume = [{"at": iso(40), "by": "tick", "act": "resume", "run": "R2"}]
        for e in (v2("c1:run-silent:a", duration_s=300), v2("c1:run-silent:a", duration_s=300),
                  v2("c2:run-silent:b", card="c2", duration_s=1800, outcome="moved", remedies=resume),
                  v2("c2:held:c", cause="held", card="c2", duration_s=3600),
                  v2("c3:run-silent:old", card="c3", minutes=60 * 24 * 10)):   # ten days ago
            p = self.home / f"memory/log/events/{e['ts'][:10]}.jsonl"
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "a") as fh:
                fh.write(json.dumps(e) + "\n")

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        sup = Supervision(self.home, StateStore(self.home), Settings.load(self.home, self.env), CardJournal.for_tree(self.home, self.env),
                          Sessions.for_tree(self.home, self.env, supervised=False), clock=lambda: NOW)
        code = cli.main(["incidents", *args], home=self.home, environ=self.env, out=out, err=err, supervision=sup)
        return code, out.getvalue(), err.getvalue()

    def snapshot(self):
        return {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in self.home.rglob("*")}

    def test_the_table_is_one_row_per_cause(self):
        code, out, _ = self.cli()
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), [
            "incidents, 7 derniers jours : 3",
            "cause            n      p50      p90   remède  issues",
            "held             1   60 min   60 min      0 %  cleared 1",
            "run-silent       2    5 min   30 min     50 %  cleared 1 · moved 1",
        ])

    def test_json_is_the_aggregate(self):
        code, out, _ = self.cli("--json", "--days", "30")
        a = json.loads(out)
        self.assertEqual((code, a["n"], a["by_cause"]["run-silent"]["n"], a["by_cause"]["run-silent"]["p90_s"]), (0, 4, 3, 1800))

    def test_list_filters_by_cause_and_card(self):
        code, out, _ = self.cli("--list", "--cause", "run-silent")
        self.assertEqual([l.split()[1:3] for l in out.splitlines()], [["c1", "run-silent"], ["c2", "run-silent"]])
        code, out, _ = self.cli("--list", "--json", "--card", "c2", "--cause", "held")
        [i] = json.loads(out)
        self.assertEqual((i["episode"], i["duration_s"], i["until"]), ("c2:held:c", 3600, "2026-11-05T13:30:00Z"))

    def test_a_bad_flag_is_2_and_nothing_is_written(self):
        before = self.snapshot()
        for args in (("--days",), ("--days", "x"), ("--nope",), ("--cause", "weather")):
            with self.subTest(args=args):
                code, out, err = self.cli(*args)
                self.assertEqual(code, 2)
                self.assertTrue(err)
        self.cli()
        self.cli("--list", "--json")
        self.assertEqual(self.snapshot(), before)

    def test_none_is_said(self):
        code, out, _ = self.cli("--card", "c9")
        self.assertEqual(out, "incidents, 7 derniers jours : 0\n")
