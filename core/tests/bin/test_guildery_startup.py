"""bin/guildery starts light: the supervision services are imported only by `supervise` and `incidents`, not by every `ps`,
`spawn` or `_finish` (review 2 Q6: they cost ~50 ms on each call)."""
import os
import subprocess
import sys
import unittest

from tests.support import ROOT

HEAVY = ("guildery.service.supervision", "guildery.service.supervise_verbs")


class Startup(unittest.TestCase):
    def loaded(self, code: str) -> list[str]:
        env = {**os.environ, "PYTHONPATH": str(ROOT / "core/src")}
        probe = f"import sys\n{code}\nprint(' '.join(m for m in {HEAVY!r} if m in sys.modules))"
        r = subprocess.run([sys.executable, "-c", probe], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()

    def test_importing_the_cli_loads_no_supervision_service(self):
        self.assertEqual(self.loaded("import guildery.api.cli.guildery"), [])

    def test_the_help_still_lists_supervise_and_incidents(self):
        self.assertEqual(self.loaded("import io\nfrom guildery.api.cli import guildery as g\nout = io.StringIO()\n"
                                     "g.main(['help'], home='.', out=out)\nassert 'supervise scan' in out.getvalue()\n"
                                     "assert 'guildery incidents' in out.getvalue()"), [])


if __name__ == "__main__":
    unittest.main()
