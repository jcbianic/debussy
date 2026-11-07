"""Settings: guildery.conf read without bash, instances, workers.json, operating/ JSON."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.settings import Settings  # noqa: E402


class Conf(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def load(self, conf: str, env: dict | None = None) -> Settings:
        (self.home / "guildery.conf").write_text(conf)
        return Settings.load(self.home, {"HOME": "/h", **(env or {})})

    def test_quotes_comments_and_empty_values(self):
        s = self.load('A="x y"   # c\nB=\'$A\'\nC=\nD=""\nE=plain\n# F=no\nG="a#b"\nH=a#b\n')
        self.assertEqual([s.get(k, "?") for k in "ABCDEG"], ["x y", "$A", "", "", "plain", "a#b"])
        self.assertEqual(s.get("F", "?"), "?")
        self.assertEqual(s.get("H"), "a#b")

    def test_defaults_env_wins_and_empty_counts_as_unset(self):
        conf = 'A="${A:-dflt}"\nB="${B-dflt}"\nC="${C:-$HOME/x}"\nD="${D:-${A}-y}"\n'
        s = self.load(conf)
        self.assertEqual([s.get(k) for k in "ABCD"], ["dflt", "dflt", "/h/x", "dflt-y"])
        s = self.load(conf, {"A": "env", "B": ""})
        self.assertEqual([s.get(k) for k in "ABD"], ["env", "", "env-y"])
        s = self.load(conf, {"A": ""})
        self.assertEqual(s.get("A"), "dflt")

    def test_several_assignments_on_a_line_see_each_other(self):
        s = self.load('P="1" Q="2"   # c\nR=$P S="${Q}x"; T=3\n')
        self.assertEqual([s.get(k) for k in "PQRST"], ["1", "2", "1", "2x", "3"])

    def test_multiline_single_quoted_value(self):
        s = self.load("J='{\"a\": 1,\n   \"b\": 2}'\nAFTER=ok\n")
        self.assertEqual(json.loads(s.get("J")), {"a": 1, "b": 2})
        self.assertEqual(s.get("AFTER"), "ok")

    def test_the_files_own_folder_idiom_and_the_env_over_it(self):
        conf = 'GUILDERY_HOME="${GUILDERY_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"\n'
        self.assertEqual(self.load(conf).get("GUILDERY_HOME"), str(self.home))
        self.assertEqual(self.load(conf, {"GUILDERY_HOME": "/else"}).get("GUILDERY_HOME"), "/else")

    def test_compound_statements_and_functions_are_skipped(self):
        s = self.load('A=1\nif [ -n "$A" ]; then\n  B=2\n  if x; then C=3; fi\nfi\nf() {\n  D=4\n}\ncase $A in 1) E=5 ;; esac\nF=6\n'
                      'echo hi && G=7\nH=8 cmd\nI=$(date)\nJ=9\n')
        self.assertEqual([s.get(k, "-") for k in "ABCDEFGHIJ"], ["1", "-", "-", "-", "-", "6", "-", "-", "-", "9"])

    def test_numbers_and_words(self):
        s = self.load('N="3" X="2.5" Y="a" W="a  b\tc"\n')
        self.assertEqual((s.number("N"), s.number("X"), s.number("Y", 7), s.number("Z", 1)), (3, 2.5, 7, 1))
        self.assertEqual(s.words("W"), ["a", "b", "c"])

    def test_the_real_file_matches_what_bash_sources(self):
        for inst in ("", "mauricio"):
            env = {**os.environ, "GUILDERY_INSTANCE": inst}
            s = Settings.load(ROOT, env)
            keys = sorted(k for k in s._values if k.isidentifier())
            script = f'. "{ROOT}/guildery.conf" >/dev/null; for k in {" ".join(keys)}; do printf "%s\\0%s\\0" "$k" "${{!k}}"; done'
            out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=env, cwd=ROOT).stdout.split("\0")
            bash = dict(zip(out[0::2], out[1::2]))
            self.assertEqual({k: s.get(k) for k in keys}, {k: bash[k] for k in keys}, inst)
            self.assertGreater(len(keys), 100)

    def test_the_instances_conf_overrides_the_engines(self):
        s = Settings.load(ROOT, {**os.environ, "GUILDERY_INSTANCE": "mauricio", "GUILDERY_HOME": str(ROOT)})
        self.assertEqual(s.get("INSTANCE_DIR"), str(ROOT / "instance/mauricio"))
        self.assertEqual(s.get("INKLYNE_REPO"), "libon/Libon-Tempo")
        self.assertEqual(s.get("DELIVERY_BASE"), "staging")
        self.assertEqual(s.words("MODULES_OFF")[:2], ["verify", "stacks"])

    def test_instance_resolution(self):
        base = 'GUILDERY_HOME="$PWD0"\nCORE_DIR="$GUILDERY_HOME"\nGUILDERY_INSTANCE="${GUILDERY_INSTANCE:-}"\nROSTER="$INSTANCE_DIR/departments/roster.json"\n'
        base = base.replace("$PWD0", str(self.home))
        with self.assertRaises(ValueError):
            self.load(base, {"GUILDERY_INSTANCE": "Bad_Id"})
        with self.assertRaises(ValueError):
            self.load(base, {"GUILDERY_INSTANCE": "ghost"})
        self.assertEqual(self.load(base).get("INSTANCE_DIR"), str(self.home))
        (self.home / "instance/demo").mkdir(parents=True)
        (self.home / "instance/demo/instance.conf").write_text('X="chosen"\n')
        s = self.load(base + 'SECRETS_FILE="/nowhere"\n', {"GUILDERY_INSTANCE": "demo"})
        self.assertEqual((s.get("INSTANCE_DIR"), s.get("X")), (str(self.home / "instance/demo"), "chosen"))
        self.assertEqual(s.get("ROSTER"), str(self.home / "departments/roster.json"))

    def test_workers_json_over_the_defaults(self):
        shutil.copy(ROOT / "guildery.conf", self.home / "guildery.conf")
        (self.home / "operating").mkdir(); (self.home / "core/etc").mkdir(parents=True, exist_ok=True)
        w = {"pool": 8, "improve": 2, "drive_every_min": "030", "auto": "on", "auto_max": 4,
             "build": {"model": "slow", "effort": "bogus", "alert_usd": 12.5, "hard_usd": None}}   # null: `// "never"`, so no cap
        (self.home / "operating/workers.json").write_text(json.dumps(w))
        s = Settings.load(self.home, {"HOME": "/h", "GUILDERY_HOME": str(self.home)})
        got = {k: s.get(k) for k in ("POOL_MAX", "IMPROVE_MAX", "DRIVE_EVERY_MIN", "AUTO_MODE", "AUTO_MAX",
                                      "BUILD_MODEL", "BUILD_EFFORT", "BUILD_ALERT_USD", "BUILD_HARD_USD", "POOL_SET")}
        self.assertEqual(got, {"POOL_MAX": "8", "IMPROVE_MAX": "2", "DRIVE_EVERY_MIN": "30", "AUTO_MODE": "on",
                               "AUTO_MAX": "4", "BUILD_MODEL": "slow", "BUILD_EFFORT": "high", "BUILD_ALERT_USD": "12.5",
                               "BUILD_HARD_USD": "", "POOL_SET": "8"})
        # the legacy `max_workers` alone: pool = max + 3, improve 3; an improve share not under the pool is cut
        (self.home / "operating/workers.json").write_text(json.dumps({"max_workers": 6, "build": {"hard_usd": "never"}}))
        s = Settings.load(self.home, {"HOME": "/h", "GUILDERY_HOME": str(self.home)})
        self.assertEqual((s.get("POOL_MAX"), s.get("IMPROVE_MAX"), s.get("BUILD_HARD_USD")), ("9", "3", ""))
        (self.home / "operating/workers.json").write_text(json.dumps({"pool": 2, "improve": 5}))
        s = Settings.load(self.home, {"HOME": "/h", "GUILDERY_HOME": str(self.home)})
        self.assertEqual((s.get("POOL_MAX"), s.get("IMPROVE_MAX")), ("2", "1"))

    def _copy_conf(self):
        shutil.copy(ROOT / "guildery.conf", self.home / "guildery.conf")
        (self.home / "operating").mkdir(exist_ok=True); (self.home / "core/etc").mkdir(parents=True, exist_ok=True)
        return {"HOME": "/h", "GUILDERY_HOME": str(self.home)}

    def test_budget_instruction_counts_until_its_own_time(self):
        env = self._copy_conf()
        (self.home / "operating/budget.json").write_text(json.dumps(
            {"week": {"mode": "burn", "until": "2026-11-05T10:00:00.123Z"},
             "five_hour": {"mode": "frugal", "until": "2026-11-01T00:00:00Z", "cap_pct": 20}, "max_workers": 8}))
        now = datetime(2026, 11, 4, tzinfo=timezone.utc).timestamp()
        s = Settings.load(self.home, env, now=now)
        self.assertEqual([s.get(k) for k in ("BUDGET_WEEK", "BUDGET_5H", "WEEKLY_HARD_PCT", "FIVE_HOUR_HOLD_PCT", "BUDGET_EAGER")],
                         ["burn", "", "99", "100", "1"])
        self.assertEqual([s.get(k) for k in ("DRIVE_EVERY_MIN", "POOL_MAX", "AUTO_MAX", "DRIVE_EVERY_SET")], ["10", "8", "3", "15"])
        later = Settings.load(self.home, env, now=now + 3 * 86400)   # the instruction has expired
        self.assertEqual([later.get(k) for k in ("BUDGET_WEEK", "WEEKLY_HARD_PCT", "DRIVE_EVERY_MIN", "POOL_MAX")], ["", "95", "15", "13"])
        (self.home / "operating/budget.json").write_text(json.dumps({"week": {"mode": "frugal", "until": "2027-01-01T00:00:00Z", "cap_pct": 70}}))
        f = Settings.load(self.home, env, now=now)
        self.assertEqual((f.get("WEEKLY_HARD_PCT"), f.get("DRIVE_EVERY_MIN")), ("70", "100000"))

    def test_drive_max_workers_counts_live_improvements_and_ignores_a_left_over_queue(self):
        env = self._copy_conf()
        pool, queue = self.home / "runtime/pool/improve", self.home / "runtime/improve-queue"
        pool.mkdir(parents=True)
        queue.mkdir(parents=True)
        (pool / str(os.getpid())).write_text("")
        (pool / "999999999").write_text("")   # a dead pid
        (queue / "go.json").write_text("{}")   # no reader any more: it changes nothing
        s = Settings.load(self.home, env)
        self.assertEqual((s.get("IMPROVE_RUNNING"), s.get("IMPROVE_QUEUED"), s.get("DRIVE_MAX_WORKERS")), ("1", "", "12"))

    def test_operating_json_raw_and_read_once(self):
        s = self.load("A=1\n")
        self.assertIsNone(s.operating("pipeline"))
        (self.home / "operating").mkdir(); (self.home / "core/etc").mkdir(parents=True, exist_ok=True)
        (self.home / "core/etc/pipeline.json").write_text('{"a": [1]}')
        self.assertIsNone(s.operating("pipeline"))   # cached: read once
        self.assertEqual(self.load("A=1\n").operating("pipeline"), {"a": [1]})

    def test_cache_env_off_when_the_cache_parent_is_missing(self):
        s = self.load(f'GUILDERY_CACHE="{self.home}/nope/cache"\n')
        self.assertEqual(s.cache_env(), {})
        s = self.load(f'GUILDERY_CACHE="{self.home}/cache"\n')
        env = s.cache_env()
        self.assertEqual(env["TMPDIR"], f"{self.home}/cache/tmp")
        self.assertTrue((self.home / "cache/xdg").is_dir())


if __name__ == "__main__":
    unittest.main()
