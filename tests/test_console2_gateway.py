"""La passerelle de la console v2 (console2/gateway/, FastAPI) a ses tests en pytest ; ce test les lance pour que bin/test, donc bin/land, les juge.
Hermétique : l'environnement uv (venv) vit dans un dossier temporaire hors du dépôt, jamais de .venv ; conftest.py fabrique son propre état factice
(GUILDERY_STATE_HOME) et on retire GUILDERY_HOME ; aucun bytecode ni cache écrit dans l'arbre. Se saute si uv est absent ou si l'environnement
ne peut pas être installé (Python 3.14 ou paquets indisponibles, hors ligne) ; un échec de pytest, lui, fait échouer le test."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATEWAY = ROOT / "console2" / "gateway"


@unittest.skipUnless(shutil.which("uv") and (GATEWAY / "uv.lock").is_file(), "uv absent : les tests de la passerelle console v2 ne tournent pas")
@unittest.skipIf(os.environ.get("INSTANCE_NEW_CHECK"), "bin/instance-new --check : un venv salirait l'instance")
class Console2Gateway(unittest.TestCase):
    def test_pytest_passes(self):
        env = {k: v for k, v in os.environ.items() if k not in ("GUILDERY_HOME", "GUILDERY_STATE_HOME", "CONSOLE_CORE_URL", "VIRTUAL_ENV")}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        with tempfile.TemporaryDirectory(prefix="gateway-test.") as tmp:
            env["UV_PROJECT_ENVIRONMENT"] = os.path.join(tmp, "venv")
            base = ["uv", "run", "--frozen", "--python", "3.14"]
            try:
                setup = subprocess.run(base + ["python", "-c", "import fastapi, httpx, pytest"], cwd=GATEWAY, env=env,
                                       capture_output=True, text=True, timeout=600)
            except (OSError, subprocess.TimeoutExpired) as e:
                self.skipTest("environnement uv indisponible : %s" % e)
            if setup.returncode != 0:
                self.skipTest("environnement uv non installable (Python 3.14 / paquets / réseau) : " + setup.stderr[-500:])
            r = subprocess.run(base + ["pytest", "-q"], cwd=GATEWAY, env=env, capture_output=True, text=True, timeout=900)
            self.assertEqual(r.returncode, 0, "pytest (console2/gateway)\n" + r.stdout[-4000:] + r.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
