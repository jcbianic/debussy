"""instances/guildery: Inklyne's second home, as guildery.conf reads it (Roots)."""
import json
import os
import shutil
import subprocess
import unittest
from unittest import mock

from tests.support import ROOT, tmp_home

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
        ctx = json.loads((SRC / "contexts/inklyne.json").read_text())
        self.assertEqual((ctx["id"], ctx["repo"]["github"]), ("inklyne", "jcbianic/inklyne"))
        ids = [s["id"] for s in ctx["workflow"]["steps"]]
        self.assertIn("framing", ids)
        self.assertIn("delivered", ids)
        links = json.loads((SRC / "operating/sidebar.json").read_text())["links"]
        self.assertEqual([lk["context"] for lk in links], ["inklyne"])
        self.assertEqual(json.loads((SRC / "operating/routines.json").read_text()), {"routines": []})


if __name__ == "__main__":
    unittest.main()
