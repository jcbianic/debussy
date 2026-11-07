"""La passerelle de la console v2 (core/console2/gateway/) : le lanceur bin/gateway. Son pytest est lancé par tests/test_console2_gateway.py
(venv temporaire, hermétique) : l'avoir ici aussi le faisait tourner deux fois, 50 s chaque."""
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])


@unittest.skipUnless(shutil.which("uv"), "uv absent : les tests de la passerelle ne tournent pas")
class GatewayPytest(unittest.TestCase):
    def test_launcher_is_valid_shell(self):
        r = subprocess.run(["bash", "-n", str(ROOT / "bin/gateway")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
