"""guildery.conf § Instance: the four roots (CORE_DIR, GUILDERY_INSTANCE, INSTANCE_DIR, STATE_DIR).

Without GUILDERY_INSTANCE the resolution is what it was before the roots.
"""
import os
import shutil
import subprocess
import unittest
from unittest import mock

from tests.support import ROOT, tmp_home

NAMES = ["CORE_DIR", "GUILDERY_INSTANCE", "INSTANCE_DIR", "STATE_DIR", "RUNTIME", "ROSTER"]


class Roots(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        shutil.copy(ROOT / "guildery.conf", self.home / "guildery.conf")
        env = {k: v for k, v in os.environ.items()
               if k not in ("GUILDERY_HOME", "GUILDERY_INSTANCE", "GUILDERY_INSTANCE_CONF")}
        env.update(SECRETS_FILE=str(self.home / "no-secrets.env"), GUILDERY_CACHE=str(self.home / "cache"))
        p = mock.patch.dict(os.environ, env, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def run_conf(self, instance=None):
        env = dict(os.environ)
        if instance is not None:
            env["GUILDERY_INSTANCE"] = instance
        script = f'. "{self.home}/guildery.conf" || exit $?; ' + "; ".join(
            f'printf "%s\\0" "${n}"' for n in NAMES) + '; bash -c \'printf "%s\\0" "$CORE_DIR" "$STATE_DIR"\''
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=env)
        return r, dict(zip(NAMES, r.stdout.split("\0")))

    def make_instance(self, iid, conf=True):
        d = self.home / "instances" / iid
        d.mkdir(parents=True)
        if conf:
            (d / "instance.conf").write_text('INSTANCE_NAME="Demo"\n')
        return d

    def test_legacy_unchanged(self):
        r, v = self.run_conf()
        self.assertEqual(r.returncode, 0, r.stderr)
        h = str(self.home)
        self.assertEqual((v["CORE_DIR"], v["GUILDERY_INSTANCE"]), (h, ""))
        self.assertEqual((v["INSTANCE_DIR"], v["STATE_DIR"], v["RUNTIME"]), (h, h, f"{h}/runtime"))
        self.assertEqual(v["ROSTER"], f"{h}/departments/roster.json")
        self.assertFalse((self.home / "state").exists())

    def test_legacy_instance_folder_unchanged(self):
        (self.home / "instance").mkdir()
        (self.home / "instance" / "instance.conf").write_text('INSTANCE_NAME="Fork"\n')
        _, v = self.run_conf()
        self.assertEqual(v["INSTANCE_DIR"], f"{self.home}/instance")
        self.assertEqual((v["STATE_DIR"], v["RUNTIME"]), (str(self.home), f"{self.home}/runtime"))

    def test_legacy_ignores_instances_folder_without_id(self):
        self.make_instance("demo")
        _, v = self.run_conf()
        self.assertEqual((v["INSTANCE_DIR"], v["STATE_DIR"]), (str(self.home), str(self.home)))

    def test_instances_mode(self):
        d = self.make_instance("demo-2")
        r, v = self.run_conf("demo-2")
        self.assertEqual(r.returncode, 0, r.stderr)
        h = str(self.home)
        self.assertEqual(v["INSTANCE_DIR"], str(d))
        self.assertEqual(v["STATE_DIR"], h)
        self.assertEqual(v["RUNTIME"], f"{h}/runtime")
        self.assertEqual(v["GUILDERY_INSTANCE"], "demo-2")
        self.assertFalse((self.home / "state").exists())
        self.assertEqual(r.stdout.split("\0")[-3:-1], [h, h])  # exported to children

    def test_state_dir_override(self):
        self.make_instance("demo")
        other = self.home / "elsewhere"
        os.environ["GUILDERY_STATE_DIR"] = str(other)
        r, v = self.run_conf("demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((v["STATE_DIR"], v["RUNTIME"]), (str(other), f"{other}/runtime"))

    def test_instances_mode_sources_instance_conf(self):
        self.make_instance("demo")
        out = subprocess.run(["bash", "-c", f'. "{self.home}/guildery.conf"; printf %s "$INSTANCE_NAME"'],
                             capture_output=True, text=True, env={**os.environ, "GUILDERY_INSTANCE": "demo"}).stdout
        self.assertEqual(out, "Demo")

    def test_invalid_id_refused(self):
        for bad in ("Demo", "-x", "a_b", "a/b", "../x", "a b"):
            with self.subTest(bad=bad):
                r, _ = self.run_conf(bad)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("GUILDERY_INSTANCE", r.stderr)
        self.assertFalse((self.home / "state").exists())

    def test_instance_folder_without_conf_falls_back_to_legacy_instance(self):
        self.make_instance("demo", conf=False)
        (self.home / "instance").mkdir()
        (self.home / "instance" / "instance.conf").write_text('INSTANCE_NAME="Fork"\n')
        r, v = self.run_conf("demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        h = str(self.home)
        self.assertEqual((v["INSTANCE_DIR"], v["STATE_DIR"], v["RUNTIME"]), (f"{h}/instance", h, f"{h}/runtime"))
        self.assertFalse((self.home / "state").exists())

    def test_unknown_instance_without_legacy_is_an_error(self):
        for conf in (None, False):
            with self.subTest(folder=conf):
                if conf is False:
                    self.make_instance("demo", conf=False)
                r, _ = self.run_conf("demo")
                self.assertEqual(r.returncode, 1)
                self.assertIn("GUILDERY_INSTANCE 'demo'", r.stderr)
                self.assertIn("instances/demo/instance.conf", r.stderr)
        self.assertFalse((self.home / "state").exists())


if __name__ == "__main__":
    unittest.main()
