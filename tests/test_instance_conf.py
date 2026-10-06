"""guildery.conf § Instance: instance/instance.conf points the engine at another product and brand.

guildery.conf is copied into a throwaway home and sourced there, with the
secrets and the caches pointed into it too; the console's own conf(), C and
prompt fragments are taken from bin/console's source and run against it.
"""
import ast
import os
import shutil
import subprocess
import unittest
from unittest import mock

from tests.support import ROOT, tmp_home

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


def console_bits():
    """bin/console's conf(), its C = conf(…) and the prompt fragments built from C."""
    tree = ast.parse((ROOT / "bin/console").read_text())
    keep = [n for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name == "conf"
            or isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ("C", "OF_PRODUCT", "PRODUCT_PITCH")
                                                 for t in n.targets)]
    return compile(ast.Module(body=keep, type_ignores=[]), "bin/console", "exec")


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

    def console(self) -> dict:
        g = {"HOME": self.home, "subprocess": subprocess}
        exec(console_bits(), g)
        return g

    def test_without_instance_conf_the_values_are_todays(self):
        self.assertEqual(self.sourced(), DEFAULTS)
        g = self.console()
        self.assertEqual({k: g["C"][k] for k in DEFAULTS}, DEFAULTS)
        self.assertEqual(f"le Director {g['OF_PRODUCT']}{g['PRODUCT_PITCH']}",
                         "le Director d'Inklyne (une application d'écriture avec un coach IA)")

    def test_instance_dir_is_the_home_without_instance_and_instance_with_its_conf(self):
        # The Guildery: no instance/, its objectives stay at operating/routines.json of the home.
        self.assertEqual(self.sourced("INSTANCE_DIR")["INSTANCE_DIR"], str(self.home))
        (self.home / "instance/operating").mkdir(parents=True)   # a folder without instance.conf is not the instance's
        self.assertEqual(self.sourced("INSTANCE_DIR")["INSTANCE_DIR"], str(self.home))
        (self.home / "instance/instance.conf").write_text('INSTANCE_NAME="Demo"\n')
        self.assertEqual(self.sourced("INSTANCE_DIR")["INSTANCE_DIR"], str(self.home / "instance"))
        self.assertEqual(self.console()["C"]["INSTANCE_DIR"], str(self.home / "instance"))

    def test_instance_conf_overrides_and_the_console_reads_it(self):
        (self.home / "instance").mkdir()
        (self.home / "instance/instance.conf").write_text(MAURICIO)
        (self.home / "instance.conf").write_text('PRODUCT_NAME="Ignored"\n')   # the root's, once instance/ has one
        want = dict(DEFAULTS, INKLYNE_REPO="acme/mauricio", INKLYNE_DIR="/srv/mauricio", PRODUCT_NAME="Mauricio",
                    PRODUCT_PITCH="", INSTANCE_NAME="Mauricio", INSTANCE_TAGLINE="powered by Debussy")
        self.assertEqual(self.sourced(), want)
        g = self.console()
        self.assertEqual({k: g["C"][k] for k in DEFAULTS}, want)
        self.assertEqual(f"Le Director {g['OF_PRODUCT']}{g['PRODUCT_PITCH']} a validé", "Le Director de Mauricio a validé")

    def test_guildery_instance_conf_names_another_file(self):
        (self.home / "instance").mkdir()
        (self.home / "instance/instance.conf").write_text('PRODUCT_NAME="Ignored"\n')
        other = self.home / "elsewhere.conf"
        other.write_text('PRODUCT_NAME="Orbit"\nINSTANCE_NAME="Orbit"\n')
        os.environ["GUILDERY_INSTANCE_CONF"] = str(other)
        got = self.sourced()
        self.assertEqual((got["PRODUCT_NAME"], got["INSTANCE_NAME"], got["INKLYNE_REPO"]), ("Orbit", "Orbit", "jcbianic/inklyne"))
        self.assertEqual(self.console()["OF_PRODUCT"], "d'Orbit")


if __name__ == "__main__":
    unittest.main()
