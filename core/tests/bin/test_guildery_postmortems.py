"""bin/guildery postmortems [--kind tm|bm] [--instance X] [--cause C] [--outcome O] [--since DAY] [--json] [<id>]: the task-masters'
post-mortems and the Board Master's roll-ups, listed or one shown (SUP-17); read-only."""
import io
import json
import sys
import unittest

from tests.support import ROOT, tmp_home

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.api.cli import guildery as cli  # noqa: E402

PM = "memory/log/supervision/postmortems"


def report(id: str, day: int, causes=(), outcomes=("landed",), kind="tm", covers=()) -> dict:
    at = f"2026-11-{day:02d}T10:00:00+01:00"
    return {"v": 1, "kind": kind, "id": id, **({"instance": id} if kind == "tm" else {"covers": list(covers)}), "status": "facts-only",
            "facts_at": at, "sealed_at": at, "metrics": {"cards": 5, "landed": 4, "episodes": len(causes)}, "findings": [],
            "judgment": None, "index": {"causes": list(causes), "outcomes": list(outcomes), "period": [at, at]}}


class Postmortems(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / PM).mkdir(parents=True)
        for doc in (report("tm-self-1", 3, ["run-silent"]), report("tm-self-2", 4, ["blocked"], ["landed", "close"]),
                    report("tm-self-3", 5, ["run-silent", "held"]),
                    report("bm-1", 6, ["run-silent"], kind="bm", covers=["tm-self-1", "tm-self-2"])):
            (self.home / PM / f"{doc['id']}.json").write_text(json.dumps(doc))
        (self.home / PM / "tm-self-1.md").write_text("# Post-mortem tm-self-1 · 2026-11-03 → 2026-11-03 · facts-only\n")
        self.env = {"GUILDERY_HOME": str(self.home)}

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(["postmortems", *args], home=self.home, environ=self.env, out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def test_a_cause_as_json_lists_only_the_matching_reports_newest_first(self):
        code, out, err = self.cli("--cause", "run-silent", "--json")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual([d["id"] for d in json.loads(out)], ["bm-1", "tm-self-3", "tm-self-1"])

    def test_the_filters_and_the_rows(self):
        code, out, _ = self.cli("--kind", "tm", "--outcome", "close")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), ["tm-self-2  tm  facts-only  2026-11-04  cards 5 · landed 4 · episodes 1  blocked"])
        self.assertEqual([d["id"] for d in json.loads(self.cli("--instance", "tm-self-1", "--json")[1])], ["bm-1", "tm-self-1"])
        self.assertEqual([d["id"] for d in json.loads(self.cli("--since", "2026-11-05", "--json")[1])], ["bm-1", "tm-self-3"])
        self.assertEqual(self.cli("--kind", "tm", "--cause", "land-stuck")[1], "aucun post-mortem\n")

    def test_one_report_as_markdown_or_json_and_an_unknown_one_is_1(self):
        self.assertEqual(self.cli("tm-self-1")[:2], (0, "# Post-mortem tm-self-1 · 2026-11-03 → 2026-11-03 · facts-only\n"))
        code, out, _ = self.cli("tm-self-2")          # no markdown yet: rendered from its JSON
        self.assertTrue(out.startswith("# Post-mortem tm-self-2 · 2026-11-04 → 2026-11-04 · facts-only"), out)
        self.assertEqual(json.loads(self.cli("bm-1", "--json")[1])["covers"], ["tm-self-1", "tm-self-2"])
        code, out, err = self.cli("tm-self-9")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("tm-self-9", err)

    def test_a_bad_argument_is_2(self):
        for args in (("--kind", "x"), ("--cause", "nope"), ("--since", "yesterday"), ("--bogus",), ("a", "b"), ("--kind",)):
            self.assertEqual(self.cli(*args)[0], 2, args)


if __name__ == "__main__":
    unittest.main()
