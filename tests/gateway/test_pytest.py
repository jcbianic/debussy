"""La passerelle de la console v2 (console2/gateway/, Python 3.14, uv) a ses tests en pytest ;
ce test les lance en sous-processus pour que bin/test (unittest, python3 système) les couvre.
Hermétique : l'état de Guildery n'est lu nulle part (le pytest fait son propre état), rien n'est écrit hors de .venv."""
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GATEWAY = ROOT / "console2/gateway"


@unittest.skipUnless(shutil.which("uv"), "uv absent : les tests de la passerelle ne tournent pas")
class GatewayPytest(unittest.TestCase):
    # bin/instance-new --check lance bin/test dans l'instance neuve et exige qu'elle n'en sorte aucun fichier ignoré : le .venv d'uv en est un.
    @unittest.skipIf(os.environ.get("INSTANCE_NEW_CHECK"), "bin/instance-new --check : le .venv d'uv salirait l'instance")
    def test_pytest_passes(self):
        env = {k: v for k, v in os.environ.items() if k not in ("GUILDERY_HOME", "GUILDERY_STATE_HOME", "VIRTUAL_ENV")}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        r = subprocess.run(["uv", "run", "--frozen", "pytest", "-q"], cwd=GATEWAY, env=env,
                           capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_launcher_is_valid_shell(self):
        r = subprocess.run(["bash", "-n", str(ROOT / "bin/gateway")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
