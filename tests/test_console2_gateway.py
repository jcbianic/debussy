"""La passerelle de la console v2 (console2/gateway/, FastAPI) a ses tests en pytest ; ce test les lance pour que bin/test, donc bin/land, les juge.
Hermétique : l'environnement uv (venv) est mis en cache hors de l'arbre (~/.cache/guildery-test/gateway-venv-<hash de uv.lock>, voir _depcache.py),
jamais de .venv dans l'arbre ; conftest.py fabrique son propre état factice (GUILDERY_STATE_HOME) et on retire GUILDERY_HOME ; aucun bytecode ni cache
écrit dans l'arbre. pytest tourne en shards de fichiers en parallèle (pytest-xdist est inutilisable : des ids de test contiennent un tmpdir aléatoire,
les workers ne collectent pas la même chose). Se saute si uv est absent ou si l'environnement ne peut pas être installé (Python 3.14 ou paquets
indisponibles, hors ligne) ; un échec de pytest, lui, fait échouer le test."""
import os
import shutil
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATEWAY = ROOT / "console2" / "gateway"
SHARDS = 4

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _depcache  # noqa: E402


@unittest.skipUnless(shutil.which("uv") and (GATEWAY / "uv.lock").is_file(), "uv absent : les tests de la passerelle console v2 ne tournent pas")
@unittest.skipIf(os.environ.get("INSTANCE_NEW_CHECK"), "bin/instance-new --check : un venv salirait l'instance")
class Console2Gateway(unittest.TestCase):
    def test_pytest_passes(self):
        env = {k: v for k, v in os.environ.items() if k not in ("GUILDERY_HOME", "GUILDERY_STATE_HOME", "CONSOLE_CORE_URL", "VIRTUAL_ENV")}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        key = _depcache.digest(GATEWAY / "uv.lock", GATEWAY / "pyproject.toml", extra="py3.14")

        def build(path):
            e = dict(env, UV_PROJECT_ENVIRONMENT=str(path / "venv"))
            r = subprocess.run(["uv", "sync", "--frozen", "--python", "3.14", "--no-install-project"], cwd=GATEWAY, env=e, capture_output=True, text=True, timeout=600)
            if r.returncode == 0:
                r = subprocess.run([str(path / "venv" / "bin" / "python"), "-c", "import fastapi, httpx, pytest"], capture_output=True, text=True, timeout=60)
            if r.returncode != 0:
                raise RuntimeError(r.stderr[-500:])
        try:
            venv = _depcache.ensure("gateway-venv", key, build) / "venv"
        except (OSError, RuntimeError, subprocess.SubprocessError) as e:
            self.skipTest("environnement uv non installable (Python 3.14 / paquets / réseau) : %s" % e)
        files = sorted(p.relative_to(GATEWAY).as_posix() for p in (GATEWAY / "tests").glob("test_*.py"))
        # round-robin sur la liste triée : les fichiers lents (test_loops_g2, test_release_cmd_*) se répartissent
        shards = [files[i::SHARDS] for i in range(SHARDS) if files[i::SHARDS]]

        def run(shard):
            return shard, subprocess.run([str(venv / "bin" / "python"), "-m", "pytest", "-q"] + shard, cwd=GATEWAY, env=env, capture_output=True, text=True, timeout=900)
        with ThreadPoolExecutor(len(shards)) as ex:
            for shard, r in ex.map(run, shards):
                self.assertEqual(r.returncode, 0, "pytest (console2/gateway) %s\n" % " ".join(shard) + r.stdout[-4000:] + r.stderr[-2000:])

if __name__ == "__main__":
    unittest.main()
