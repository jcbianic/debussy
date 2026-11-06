"""guildery.conf § Instance: instance/instance.conf points the engine at another product and brand.

guildery.conf is copied into a throwaway home and sourced there, with the
secrets and the caches pointed into it too; the Python reader of the same file
(guildery.repository.settings, what the package and the gateway read) must agree.
"""
import os
import shutil
import subprocess
import sys
import unittest
from unittest import mock

from tests.support import ROOT, tmp_home

sys.path.insert(0, str(ROOT / "src"))
from guildery.repository.settings import Settings  # noqa: E402

DEFAULTS = {
    "INKLYNE_REPO": "jcbianic/inklyne",
    "INKLYNE_DIR": "/media/jcbianic/FastData/jcbianic/Projets/inklyne",
    "PRODUCT_NAME": "Inklyne",
    "PRODUCT_PITCH": "une application d'écriture avec un coach IA",
    "RELEASE_NOTES_URL": "https://inklyne.app/release-notes",
    "INSTANCE_NAME": "Guildery",
    "INSTANCE_TAGLINE": "powered by Debussy",
}
MAURICIO = """INKLYNE_REPO="acme/mauricio"
INKLYNE_DIR="/srv/mauricio"
PRODUCT_NAME="Mauricio"
PRODUCT_PITCH=""
INSTANCE_NAME="Mauricio"
INSTANCE_TAGLINE="powered by Debussy"
"""


class InstanceConf(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        shutil.copy(ROOT / "guildery.conf", self.home / "guildery.conf")
        env = {k: v for k, v in os.environ.items()
               if k not in ("GUILDERY_HOME", "GUILDERY_INSTANCE_CONF", "INKLYNE_DIR", "INKLYNE_REPO")}
        env.update(SECRETS_FILE=str(self.home / "no-secrets.env"), GUILDERY_CACHE=str(self.home / "cache"))
        p = mock.patch.dict(os.environ, env, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def sourced(self, *more: str) -> dict:
        names = [*DEFAULTS, *more]
        script = f'. "{self.home}/guildery.conf"; ' + "; ".join(f'printf "%s\\0" "${n}"' for n in names)
        out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True).stdout
        return dict(zip(names, out.split("\0")))

    def read(self) -> Settings:
        return Settings.load(self.home, environ=os.environ)

    def test_without_instance_conf_the_values_are_todays(self):
        self.assertEqual(self.sourced(), DEFAULTS)
        self.assertEqual({k: self.read().get(k) for k in DEFAULTS}, DEFAULTS)

    def test_instance_dir_is_the_home_without_instance_and_instance_with_its_conf(self):
        # The Guildery: no instance/, its objectives stay at operating/routines.json of the home.
        self.assertEqual(self.sourced("INSTANCE_DIR")["INSTANCE_DIR"], str(self.home))
        (self.home / "instance/operating").mkdir(parents=True)   # a folder without instance.conf is not the instance's
        self.assertEqual(self.sourced("INSTANCE_DIR")["INSTANCE_DIR"], str(self.home))
        (self.home / "instance/instance.conf").write_text('INSTANCE_NAME="Demo"\n')
        self.assertEqual(self.sourced("INSTANCE_DIR")["INSTANCE_DIR"], str(self.home / "instance"))
        self.assertEqual(self.read().get("INSTANCE_DIR"), str(self.home / "instance"))

    def test_instance_conf_overrides_and_the_console_reads_it(self):
        (self.home / "instance").mkdir()
        (self.home / "instance/instance.conf").write_text(MAURICIO)
        (self.home / "instance.conf").write_text('PRODUCT_NAME="Ignored"\n')   # the root's, once instance/ has one
        want = dict(DEFAULTS, INKLYNE_REPO="acme/mauricio", INKLYNE_DIR="/srv/mauricio", PRODUCT_NAME="Mauricio",
                    PRODUCT_PITCH="", INSTANCE_NAME="Mauricio", INSTANCE_TAGLINE="powered by Debussy")
        self.assertEqual(self.sourced(), want)
        self.assertEqual({k: self.read().get(k) for k in DEFAULTS}, want)

    def test_guildery_instance_conf_names_another_file(self):
        (self.home / "instance").mkdir()
        (self.home / "instance/instance.conf").write_text('PRODUCT_NAME="Ignored"\n')
        other = self.home / "elsewhere.conf"
        other.write_text('PRODUCT_NAME="Orbit"\nINSTANCE_NAME="Orbit"\n')
        os.environ["GUILDERY_INSTANCE_CONF"] = str(other)
        got = self.sourced()
        self.assertEqual((got["PRODUCT_NAME"], got["INSTANCE_NAME"], got["INKLYNE_REPO"]), ("Orbit", "Orbit", "jcbianic/inklyne"))
        self.assertEqual((self.read().get("PRODUCT_NAME"), self.read().get("INSTANCE_NAME")), ("Orbit", "Orbit"))


if __name__ == "__main__":
    unittest.main()
