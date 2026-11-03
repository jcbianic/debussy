"""bin/console POST /api/workers: where the builders build (`build.where`,
local|cloud, read by bin/build; proposal 2026-10-26-d2) survives every save
that doesn't name it, and only local or cloud is ever written."""
import json
import unittest
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")

LIVE = {"POOL_SET": "6", "IMPROVE_SET": "2", "DRIVE_EVERY_SET": "15", "AUTO_MODE": "idle", "AUTO_MAX_SET": "1",
        "BUILD_MODEL": "default", "BUILD_EFFORT": "high", "BUILD_ALERT_USD": "20", "BUILD_HARD_USD": ""}
# What Réglages › Routines (autoModeSend) or a page opened before the toggle sends: no `where`.
SAVE = {"pool": "6", "improve": "2", "drive_every_min": "15", "auto": "on", "auto_max": "1",
        "model": "default", "effort": "high", "alert_usd": "20", "hard_usd": ""}


@ice
class WorkersWhere(unittest.TestCase):
    def setUp(self):
        self.file = tmp_home(self) / "operating/workers.json"
        for p in (mock.patch.object(CONSOLE, "WORKERS", self.file),
                  mock.patch.object(CONSOLE, "conf", lambda *names: {n: LIVE[n] for n in names}),
                  mock.patch.object(CONSOLE.STATE, "bump", lambda: None)):
            p.start()
            self.addCleanup(p.stop)

    def stored(self):
        return json.loads(self.file.read_text())["build"]

    def test_save_without_where_keeps_cloud(self):
        self.file.write_text(json.dumps({"pool": 6, "build": {"model": "opus", "where": "cloud"}}))
        res = CONSOLE.act("/api/workers", dict(SAVE))
        self.assertEqual(self.stored()["where"], "cloud")
        self.assertEqual(res["workers"]["build"]["where"], "cloud")
        self.assertEqual(json.loads(self.file.read_text())["auto"], "on")   # the rest of the save did land

    def test_where_is_written_both_ways(self):
        CONSOLE.act("/api/workers", dict(SAVE, where="cloud"))
        self.assertEqual(self.stored()["where"], "cloud")
        CONSOLE.act("/api/workers", dict(SAVE, where="local"))
        self.assertEqual(self.stored()["where"], "local")
        self.assertEqual(CONSOLE.workers_cfg()["build"]["where"], "local")

    def test_unknown_where_is_refused_and_the_file_untouched(self):
        self.file.write_text(json.dumps({"pool": 6, "build": {"model": "opus", "where": "cloud"}}))
        before = self.file.read_text()
        for bad in ("remote", "Cloud", "cloud;rm", 3):
            with self.subTest(where=bad), self.assertRaisesRegex(ValueError, "où construire : local ou cloud"):
                CONSOLE.act("/api/workers", dict(SAVE, where=bad))
        self.assertEqual(self.file.read_text(), before)

    def test_no_file_or_a_stray_value_reads_local(self):
        self.assertEqual(CONSOLE.workers_cfg()["build"]["where"], "local")
        self.file.write_text(json.dumps({"build": {"where": "elsewhere"}}))   # bin/build: another value is local
        self.assertEqual(CONSOLE.workers_cfg()["build"]["where"], "local")
        CONSOLE.act("/api/workers", dict(SAVE))
        self.assertEqual(self.stored()["where"], "local")


if __name__ == "__main__":
    unittest.main()
