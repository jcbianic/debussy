"""extension: the common contract of an extension (domain, pure): six verbs, the ways a verb is done, the faults of a contract."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import extension as rules  # noqa: E402

FULL = {"install": "command:bin/voice setup", "uninstall": None, "turn": "flag:VOICE_OFF",
        "configure": "conf:A B", "diagnose": None, "status": "file:runtime/x.json"}


class ContractFaults(unittest.TestCase):
    def test_a_full_contract_has_no_fault(self):
        self.assertEqual(rules.faults({"id": "x", "contract": FULL}), [])

    def test_an_absent_contract_is_a_fault(self):
        out = rules.faults({"id": "x"})
        self.assertEqual(len(out), 1)
        self.assertIn("contract", out[0])

    def test_a_missing_verb_an_unknown_verb_a_bad_how_an_empty_what_are_faults(self):
        def one(contract):
            return rules.faults({"id": "x", "contract": contract})
        self.assertEqual(one({k: v for k, v in FULL.items() if k != "turn"}), ["contract: verb turn is missing"])
        self.assertEqual(one({**FULL, "fly": None}), ["contract: verb fly is unknown"])
        self.assertEqual(one({**FULL, "install": "magic:x"}), ["contract: install has an unknown way magic"])
        self.assertEqual(one({**FULL, "install": "command:"}), ["contract: install says how but not what"])


NONE = {v: None for v in rules.VERBS}


class State(unittest.TestCase):
    def test_the_conf_word_cuts_before_the_flag(self):
        m = {"id": "discord", "switch": "discord", "contract": {**NONE, "turn": "flag:DISCORD_OFF"}}
        got = rules.state(m, off={"discord"}, flags={"DISCORD_OFF"})
        self.assertEqual((got["cut"], got["on"]), ("conf", False))

    def test_the_flag_alone_cuts(self):
        m = {"id": "voix", "files": ["bin/voice"], "switch": None, "contract": {**NONE, "turn": "flag:VOICE_OFF"}}
        got = rules.state(m, off=set(), flags={"VOICE_OFF"})
        self.assertEqual((got["cut"], got["on"]), ("flag", False))
        self.assertEqual((rules.state(m, off=set(), flags=set())["cut"], rules.state(m, off=set(), flags=set())["on"]), (None, True))

    def test_nothing_cuts_an_extension_without_a_turn_verb(self):
        got = rules.state({"id": "x", "files": ["x"], "switch": None, "contract": NONE}, off={"y"}, flags={"VOICE_OFF"})
        self.assertEqual((got["on"], got["cut"]), (True, None))

    def test_health_is_ok_or_the_faults(self):
        m = {"id": "x", "contract": NONE}
        health = lambda d: rules.state(m, off=set(), flags=set(), diagnosis=d)["health"]
        self.assertEqual((health([]), health(["x"]), health(None)), ("ok", ["x"], None))

    def test_an_extension_with_no_file_is_not_installed_and_so_not_on(self):
        got = rules.state({"id": "gestion-horaires", "files": [], "switch": None, "contract": NONE}, off=set(), flags=set())
        self.assertEqual((got["installed"], got["on"]), (False, False))
        got = rules.state({"id": "voix", "files": ["bin/voice"], "switch": None, "contract": NONE}, off=set(), flags=set())
        self.assertEqual((got["installed"], got["on"]), (True, True))

    def test_an_undeclared_module_says_so(self):
        got = rules.state({"id": "x"}, off=set(), flags=set(), installed=True)
        self.assertEqual((got["declared"], got["installed"]), (False, True))
        self.assertIs(rules.state({"id": "x", "contract": NONE}, off=set(), flags=set())["declared"], True)


class TheInstance(unittest.TestCase):
    def test_every_extension_of_the_instance_declares_the_contract(self):
        modules = json.loads((next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/etc/modules.json").read_text())["modules"]
        self.assertEqual([m["id"] for m in modules], ["voix", "discord", "vpn", "gestion-horaires"])
        for m in modules:
            self.assertEqual(rules.faults(m), [], m["id"])


if __name__ == "__main__":
    unittest.main()
