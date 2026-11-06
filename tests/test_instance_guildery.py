"""instances/guildery: Inklyne's second home, as guildery.conf reads it (Roots)."""
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from tests.support import ROOT, tmp_home

sys.path.insert(0, str(ROOT / "src"))
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.proposal_flow import ProposalFlow  # noqa: E402

SRC = ROOT / "instances/guildery"


class GuilderyInstance(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        shutil.copy(ROOT / "guildery.conf", self.home / "guildery.conf")
        shutil.copytree(SRC, self.home / "instances/guildery")
        env = {k: v for k, v in os.environ.items()
               if k not in ("GUILDERY_HOME", "GUILDERY_INSTANCE", "GUILDERY_INSTANCE_CONF", "MODULES_OFF")}
        env.update(SECRETS_FILE=str(self.home / "no-secrets.env"), GUILDERY_CACHE=str(self.home / "cache"),
                   GUILDERY_INSTANCE="guildery")
        p = mock.patch.dict(os.environ, env, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def conf(self, *names):
        script = f'. "{self.home}/guildery.conf" || exit $?; ' + "; ".join(f'printf "%s\\0" "${n}"' for n in names)
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split("\0")[:-1]

    def test_name_product_and_own_ports(self):
        name, product, repo, inst, roster, c2, gw = self.conf(
            "INSTANCE_NAME", "PRODUCT_NAME", "INKLYNE_REPO", "INSTANCE_DIR", "ROSTER", "CONSOLE2_PORT", "GATEWAY_PORT")
        self.assertEqual((name, product, repo), ("Guildery", "Inklyne", "jcbianic/inklyne"))
        self.assertEqual(inst, f"{self.home}/instances/guildery")
        # no department of its own: the engine's roster applies
        self.assertEqual(roster, f"{self.home}/departments/roster.json")
        self.assertFalse((SRC / "departments").exists())
        # apart from the live Guildery's defaults (console2 3150, gateway 8910)
        self.assertNotIn(c2, ("3150",))
        self.assertNotIn(gw, ("8910",))

    def test_inklyne_context_and_sidebar(self):
        # disabled by the Director (eeffce66): kept as inklyne.json.disabled, so the instance does not load it
        self.assertFalse((SRC / "contexts/inklyne.json").exists())
        ctx = json.loads((SRC / "contexts/inklyne.json.disabled").read_text())
        self.assertEqual((ctx["id"], ctx["repo"]["github"]), ("inklyne", "jcbianic/inklyne"))
        ids = [s["id"] for s in ctx["workflow"]["steps"]]
        self.assertIn("framing", ids)
        self.assertIn("delivered", ids)
        links = json.loads((SRC / "operating/sidebar.json").read_text())["links"]
        self.assertEqual([lk["context"] for lk in links], ["inklyne"])
        self.assertEqual(json.loads((SRC / "operating/routines.json").read_text()), {"routines": []})

    def test_inklyne_board_is_empty_and_has_an_intake(self):
        """Nothing reaches the board unless the Director armed it: no issue, no PR, only the « Entrées » intake (no project) to Go from."""
        said = []
        settings = Settings.load(self.home, {**os.environ, "GUILDERY_HOME": str(self.home)})   # guildery.conf resolves INSTANCE_DIR
        flow = ProposalFlow.for_tree(self.home, StateStore(self.home), settings, warn=lambda what, **f: said.append(what))
        (ctx,) = flow.contexts()
        self.assertEqual(said, [])
        self.assertEqual((ctx.id, ctx.issues, ctx.prs), ("inklyne", False, False))
        self.assertEqual((ctx.intake.project, ctx.intake.assignee, [g.id for g in ctx.intake.groups]), ("", None, ["a-cadrer"]))
        self.assertEqual(ctx.intake.groups[0].go, "Cadrer")
        raw = json.loads((SRC / "contexts/inklyne.json").read_text())
        self.assertNotIn("board.issues true", raw["_doc"])

    def test_inklyne_is_wired_for_orchestrated_cards_but_the_board_stays_classic(self):
        """The chain is complete: the context is wired, its `never` is enforced, its branches carry the tag, and the Director alone switches the board."""
        settings = Settings.load(self.home, {**os.environ, "GUILDERY_HOME": str(self.home)})
        flow = ProposalFlow.for_tree(self.home, StateStore(self.home), settings, warn=lambda what, **f: None)
        (ctx,) = flow.contexts()
        self.assertTrue(ctx.wired)
        self.assertEqual(ctx.tag, "g2")
        self.assertEqual(set(ctx.never), {"git push", "gh pr merge", "gh pr merge --admin"})
        self.assertEqual((ctx.issues, ctx.prs), (False, False))
        raw = json.loads((SRC / "contexts/inklyne.json").read_text())
        self.assertEqual(raw["status"], "wired")
        self.assertEqual(raw["branches"]["pr_target"], "release/1.3.10")
        self.assertNotIn("cards", raw["board"])   # the card mode is the Director's switch, never the file's
        self.assertEqual(flow.modes.get("inklyne").cards, "classic")
        self.assertNotIn("declared-not-wired", raw["_doc"])
        self.assertIn("origin/<pr_target>", raw["_doc"])   # the doc no longer says main for the product branches
        self.assertEqual(raw["branches"]["from"], raw["branches"]["pr_target"])   # no more « from main » beside a PR to the release

    def test_systemd_units_run_this_home_as_the_instance(self):
        sd = SRC / "systemd"
        for u in ("gateway", "console2"):
            text = (sd / f"guildery-{u}.service").read_text()
            self.assertIn("Restart=always", text)
            self.assertIn("StartLimitIntervalSec=0", text)
            self.assertIn(f"/Projets/guildery-2/bin/{u}", text)
        self.assertIn("8920", (sd / "guildery-gateway.service").read_text())
        self.assertIn("Persistent=true", (sd / "guildery-tick.timer").read_text())
        self.assertIn("GUILDERY_INSTANCE=guildery", (sd / "guildery-.service.d/instance.conf").read_text())
        self.assertEqual(subprocess.run(["bash", "-n", str(sd / "install")]).returncode, 0)

    def _watch(self, state):
        """Runs tick-watch with a fake `systemctl` whose is-active says `state`; returns (rc, calls, event lines)."""
        import os, tempfile
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "bin").mkdir()
            fake = d / "bin/systemctl"
            fake.write_text(f'#!/bin/sh\necho "$@" >> {d}/calls\n[ "$2" = is-active ] && {{ echo {state}; [ {state} = active ]; exit; }}\nexit 0\n')
            fake.chmod(0o755)
            env = {**os.environ, "PATH": f"{d}/bin:{os.environ['PATH']}", "GUILDERY_HOME": str(d)}
            rc = subprocess.run([str(SRC / "systemd/tick-watch")], env=env).returncode
            calls = (d / "calls").read_text().splitlines()
            events = [json.loads(l) for f in (d / "memory/log/events").glob("*.jsonl") for l in f.read_text().splitlines()] \
                if (d / "memory/log").exists() else []
            return rc, calls, events

    def test_tick_watch_leaves_an_active_timer_alone(self):
        rc, calls, events = self._watch("active")
        self.assertEqual((rc, events), (0, []))
        self.assertFalse(any(" start " in f" {c} " for c in calls))

    def test_tick_watch_restarts_a_stopped_timer_and_logs_it(self):
        rc, calls, events = self._watch("inactive")
        self.assertEqual(rc, 0)
        self.assertIn("--user start guildery-tick.timer", calls)
        self.assertEqual([(e["kind"], e["state"], e["action"]) for e in events], [("tick.timer_down", "inactive", "restarted")])

    def test_tick_watch_units_are_installed(self):
        text = (SRC / "systemd/install").read_text()
        self.assertIn("guildery-tick-watch.timer", text)
        self.assertIn("guildery-tick-watch.service", text)
        self.assertIn("OnCalendar", (SRC / "systemd/guildery-tick-watch.timer").read_text())


if __name__ == "__main__":
    unittest.main()
