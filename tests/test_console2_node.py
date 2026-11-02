"""La console v2 (console2/, Nuxt 4, Node 24, pnpm) a ses tests en node --test (`pnpm test`) ;
ce test les lance, avec `pnpm typecheck`, dans une copie temporaire de console2/ (comme `bin/console2 build`) pour que bin/test, donc bin/land, les juge.
Hermétique : rien n'est écrit dans l'arbre (copie des fichiers suivis dans un dossier temporaire). Le store pnpm est mis en cache hors de l'arbre
(~/.cache/guildery-test/pnpm-store-<hash du lockfile>, voir _depcache.py) : le premier run le remplit (réseau), les suivants installent hors ligne.
`pnpm test` et `pnpm typecheck` tournent en parallèle."""
import os
import shutil
import subprocess
import tempfile
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _depcache  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def _node_major():
    try:
        out = subprocess.run(["node", "-v"], capture_output=True, text=True, timeout=20).stdout.strip()
        return int(out.lstrip("v").split(".")[0])
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0


@unittest.skipUnless(shutil.which("pnpm") and shutil.which("git") and shutil.which("tar"), "pnpm absent : les tests de la console v2 ne tournent pas")
@unittest.skipIf(os.environ.get("INSTANCE_NEW_CHECK"), "bin/instance-new --check : node_modules salirait l'instance")
class Console2Node(unittest.TestCase):
    def test_pnpm_test_passes(self):
        if _node_major() < 24:
            self.skipTest("Node 24 requis")
        env = {k: v for k, v in os.environ.items() if k not in ("GUILDERY_HOME", "GUILDERY_STATE_HOME", "CONSOLE_CORE_URL", "NUXT_CORE_URL", "CONSOLE_BUILD_DIR")}
        env["CI"] = "true"
        with tempfile.TemporaryDirectory(prefix="console2-test.") as tmp:
            files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "console2"],
                                   capture_output=True, check=True).stdout
            subprocess.run(["tar", "-C", str(ROOT), "--null", "-T", "-", "-cf", os.path.join(tmp, "c2.tar")], input=files, check=True)
            subprocess.run(["tar", "-C", tmp, "-xf", os.path.join(tmp, "c2.tar")], check=True)
            cwd = os.path.join(tmp, "console2")
            key = _depcache.digest(os.path.join(cwd, "pnpm-lock.yaml"), os.path.join(cwd, "pnpm-workspace.yaml"), extra=subprocess.run(["pnpm", "-v"], capture_output=True, text=True).stdout)
            store = _depcache.cache_root() / ("pnpm-store-" + key)
            install = ["pnpm", "install", "--frozen-lockfile", "--store-dir", str(store)]
            with _depcache.locked("pnpm-store-" + key):  # deux runs concurrents ne remplissent pas le même store en même temps
                r = subprocess.run(install + (["--prefer-offline"] if (store / ".ready").exists() else []), cwd=cwd, env=env, capture_output=True, text=True, timeout=600)
                if r.returncode == 0:
                    (store / ".ready").write_text("ok\n")
            self.assertEqual(r.returncode, 0, " ".join(install) + "\n" + r.stdout[-4000:] + r.stderr[-2000:])

            def run(cmd):
                return cmd, subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=600)
            with ThreadPoolExecutor(2) as ex:
                for cmd, r in ex.map(run, (["pnpm", "test"], ["pnpm", "typecheck"])):
                    self.assertEqual(r.returncode, 0, " ".join(cmd) + "\n" + r.stdout[-4000:] + r.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
