"""bin/guildery supervise scan [--json]: one row per live orchestrated card, its class and signals; read-only (SUP-1)."""
import io
import json
import sys

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "src"))
from guildery.api.cli import guildery as cli  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.card_journal import CardJournal  # noqa: E402
from guildery.service.sessions import Sessions  # noqa: E402
from guildery.service.supervision import Supervision  # noqa: E402
from tests.guildery.test_supervision_scan import NOW, Gather, ago, use  # noqa: E402


class Supervise(Gather):
    def cli(self, *args, inject: bool = True):
        out, err = io.StringIO(), io.StringIO()
        sup = Supervision(self.home, StateStore(self.home), Settings.load(self.home, self.env), CardJournal.for_tree(self.home, self.env),
                          Sessions.for_tree(self.home, self.env, supervised=False), clock=lambda: NOW) if inject else None
        code = cli.main(["supervise", *args], home=self.home, environ=self.env, out=out, err=err, supervision=sup)
        return code, out.getvalue(), err.getvalue()

    def busy(self):
        """c1 runs, its main thread quiet 30 min with a Bash call 12 min old in a live sub-agent written 3 min ago."""
        self.card()
        self.put_run()
        self.files(30, use("tA", "Agent", 30))
        self.subagent("a1", 3, finished=False, body=use("b1", "Bash", 12))

    def snapshot(self):
        return {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in self.home.rglob("*")}

    def test_a_row_says_the_class_the_run_and_its_signals(self):
        self.busy()
        code, out, _ = self.cli("scan")
        self.assertEqual(code, 0)
        self.assertEqual(out, "c1  moving  run R1 running · activité 3 min · outil Bash 12 min · sous-agents 1\n")

    def test_a_judgment_class_is_marked_and_a_wait_shown(self):
        self.card()
        self.put_run(status="done")
        self.line("c1", "ask", 41, id="q2", text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                  recommendation={"option": "a", "why": "w"}, validate=False)
        self.write("runtime/presence.json", json.dumps({"span_start": "2026-11-05T13:40:00Z", "last_active_at": "2026-11-05T13:59:00Z"}))
        code, out, _ = self.cli("scan")
        self.assertEqual(out, "c1  director-overdue !  run R1 done · activité 60 min · attente 41 min (q2)\n")

    def test_json_rows(self):
        self.busy()
        code, out, _ = self.cli("scan", "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [{"card": "c1", "class": "moving", "key": "R1", "since": "2026-11-05T13:00:00Z", "judgment": False,
                                            "run": "R1", "status": "running", "activity_age_s": 180, "tool": "Bash", "tool_age_s": 720,
                                            "subagents_live": 1, "awaiting": None, "wait_age_s": None}])

    def test_no_live_card(self):
        self.assertEqual(self.cli("scan"), (0, "aucune carte orchestrée\n", ""))
        self.assertEqual(self.cli("scan", "--json")[:2], (0, "[]\n"))

    def test_usage(self):
        code, _, err = self.cli("bogus")
        self.assertEqual(code, 2)
        self.assertIn("supervise", err)
        self.assertEqual(self.cli("scan", "--yaml")[0], 2)
        self.assertEqual(self.cli()[0], 2)

    def test_scan_writes_nothing_and_lists_the_live_orchestrated_cards_only(self):
        for cid in ("c1", "c2", "c3", "c4"):
            self.card(cid)
        self.line("c4", "answer", 5, "director", verdict="close")
        self.card("c5", mode="classic")
        self.put_run(cid="c1")
        self.files(25, use("t1", "Bash", 25))
        self.put_run(id="R2", cid="c2", status="failed", started=80)
        before = self.snapshot()
        code, out, _ = self.cli("scan", inject=False)
        self.assertEqual(code, 0)
        self.assertEqual([line.split()[0] for line in out.splitlines()], ["c1", "c2", "c3"])
        code, out, _ = self.cli("scan", "--json", inject=False)
        self.assertEqual([r["card"] for r in json.loads(out)], ["c1", "c2", "c3"])
        self.assertEqual(self.snapshot(), before)

    def test_a_landed_card_is_not_listed(self):
        self.card()
        self.line("c1", "build", 60, worktree="w", branch="improve-c1")
        self.line("c1", "ready", 55)
        self.put_run(status="done")
        self.write(f"memory/log/events/{ago(0).date()}.jsonl", json.dumps({"ts": ago(10).isoformat(), "kind": "land.ok", "slug": "improve-c1"}) + "\n")
        self.assertEqual(self.cli("scan"), (0, "aucune carte orchestrée\n", ""))
