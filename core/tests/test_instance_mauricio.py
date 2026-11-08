"""instance/mauricio (lot S3): the minimal instance, as guildery.conf reads it."""
import json
import os
import shutil
import subprocess
import unittest
from unittest import mock

from tests.support import ROOT, tmp_home

SRC = ROOT / "instance/mauricio"


class Mauricio(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        shutil.copy(ROOT / "guildery.conf", self.home / "guildery.conf")
        shutil.copytree(SRC, self.home / "instance/mauricio")
        env = {k: v for k, v in os.environ.items()
               if k not in ("GUILDERY_HOME", "GUILDERY_INSTANCE", "GUILDERY_INSTANCE_CONF", "MODULES_OFF")}
        env.update(SECRETS_FILE=str(self.home / "no-secrets.env"), GUILDERY_CACHE=str(self.home / "cache"),
                   GUILDERY_INSTANCE="mauricio")
        p = mock.patch.dict(os.environ, env, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def conf(self, *names):
        script = f'. "{self.home}/guildery.conf" || exit $?; ' + "; ".join(f'printf "%s\\0" "${n}"' for n in names)
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split("\0")[:-1]

    def test_name_roster_modules(self):
        name, product, inst, roster, off, repo, pdir, base = self.conf(
            "INSTANCE_NAME", "PRODUCT_NAME", "INSTANCE_DIR", "ROSTER", "MODULES_OFF", "PRODUCT_REPO",
            "PRODUCT_DIR", "DELIVERY_BASE")
        self.assertEqual((name, product, repo), ("Mauricio", "Libon Tempo", "libon/Libon-Tempo"))
        # Delivery is direct onto staging, and the checkout is the instance's own product's, never the
        # engine's default one (guildery.conf sets that default before instance.conf is read).
        self.assertEqual(base, "staging")
        self.assertTrue(pdir.endswith("/Projects/Libon/libon-tempo"), pdir)
        self.assertNotIn("/media/", pdir)
        self.assertEqual(inst, f"{self.home}/instance/mauricio")
        self.assertEqual(roster, f"{self.home}/instance/mauricio/departments/roster.json")
        self.assertTrue(off.split())
        self.assertEqual([d["id"] for d in json.load(open(roster))["departments"]], ["governor", "ops"])   # ops: AIOps frames the ideas of the board
        self.assertTrue((self.home / "instance/mauricio/departments/governor/charter.md").is_file())
        self.assertTrue((self.home / "instance/mauricio/departments/ops/charter.md").is_file())   # its own: the engine's is the product's

    def test_no_product_name_in_the_instance(self):
        for p in SRC.rglob("*"):
            if p.is_file() and p.name != "instance.conf":
                # bytes, not text: the instance ships a binary logo (imagery/logo.png), still checked
                self.assertNotIn(b"inklyne", p.read_bytes().lower(), p)

    def test_production_contexts_and_sidebar(self):
        # The Director retired the Data delivery context (the Data department stays): only Tempo is left.
        self.assertFalse((SRC / "contexts/data.json").exists())
        links = json.loads((SRC / "operating/sidebar.json").read_text())["links"]
        self.assertEqual([lk["context"] for lk in links if "context" in lk], ["tempo"])
        for lk in links:
            if "context" in lk:
                with self.subTest(context=lk["context"]):
                    self.assertTrue((SRC / f"contexts/{lk['context']}.json").is_file())

    def test_tempo_context_is_wired(self):
        # The Director wired Tempo (2026-11-06): an idea or a Go arms an orchestrated card, PR to staging.
        ctx = json.loads((SRC / "contexts/tempo.json").read_text())
        self.assertEqual(ctx["status"], "wired")
        self.assertEqual(ctx["branches"]["tag"], "t1")
        self.assertEqual(ctx["branches"]["pr_target"], "staging")

    def test_json_valid(self):
        files = list(SRC.rglob("*.json"))
        self.assertTrue(files)
        for f in files:
            with self.subTest(f=f.name):
                if shutil.which("jq"):
                    r = subprocess.run(["jq", "empty", str(f)], capture_output=True, text=True)
                    self.assertEqual(r.returncode, 0, r.stderr)
                json.loads(f.read_text())


if __name__ == "__main__":
    unittest.main()
