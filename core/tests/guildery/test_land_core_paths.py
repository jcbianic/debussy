"""bin/land judges a change by its paths; the code lives under core/ and the rules still name bin/ and core/console2/."""
import sys
import unittest

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.service import _land_checks as checks, _land_deploy as deploy  # noqa: E402


class CorePaths(unittest.TestCase):
    def test_a_console2_change_under_core_is_built(self):
        self.assertTrue(deploy.needs_build(["core/console2/app/pages/index.vue"]))
        self.assertFalse(deploy.needs_build(["core/console2/gateway/guildery_gateway/app.py", "core/console2/README.md"]))
        self.assertTrue(deploy.needs_build(["core/console2/app/pages/index.vue"]))   # the old spelling still counts

    def test_the_units_follow_the_changed_code_under_core(self):
        self.assertEqual(deploy.units_for(["core/bin/responder"], False), ["guildery-responder"])
        self.assertEqual(deploy.units_for(["core/bin/lib/roster.py"], False), ["guildery-gateway", "guildery-console2"])
        self.assertEqual(deploy.units_for(["core/bin/console2"], False), ["guildery-console2"])
        self.assertEqual(deploy.units_for(["core/src/guildery/service/land.py"], False), [])

    def test_a_node_lib_under_core_is_checked_with_node(self):
        self.assertEqual(checks.tool_of("core/bin/lib/video.mjs", ""), "node")
        self.assertEqual(checks.tool_of("core/bin/grill", "#!/usr/bin/env python3"), "python")


if __name__ == "__main__":
    unittest.main()
