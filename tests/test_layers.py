"""operating/layers.json (proposal 2026-10-07-d4): the map of Debussy's layers,
read by bin/lib/layers.py. Every tracked file has a layer, the map has no dead
path, its data paths are ignored by git, no module file is the instance's."""
import json
import subprocess
import unittest

from tests.support import ROOT

import layers


class Rules(unittest.TestCase):
    RS = [("runtime/", "data"), ("operating/routines.json", "instance"), ("bin/*.md", "instance"),
          ("bin/", "engine"), ("operating/", "engine")]

    def test_first_matching_path_wins(self):
        self.assertEqual(layers.classify("operating/routines.json", self.RS, {}), "instance")
        self.assertEqual(layers.classify("operating/runtime.md", self.RS, {}), "engine")
        self.assertEqual(layers.classify("bin/a/notes.md", self.RS, {}), "instance")   # * crosses /

    def test_a_folder_covers_what_is_under_it_only(self):
        self.assertEqual(layers.classify("runtime/sessions/x.json", self.RS, {}), "data")
        for path in ("runtime", "runtimes/x", "binx/tick"):
            self.assertIsNone(layers.classify(path, self.RS, {}), path)

    def test_a_module_file_comes_before_the_layers(self):
        self.assertEqual(layers.classify("bin/voice", self.RS, {"bin/voice": "voix"}), "module:voix")

    def test_shape_errors(self):
        ok = {"v": 1, "_doc": "d", "layers": [{"layer": "engine", "paths": ["bin/"]}]}
        self.assertEqual(layers.check(ok), [])
        entry = ok["layers"][0]
        for bad in ({**ok, "v": 2}, {**ok, "_doc": ""}, {**ok, "layers": []},
                    {**ok, "layers": [{**entry, "layer": "core"}]},
                    {**ok, "layers": [{**entry, "paths": []}]},
                    {**ok, "layers": [{**entry, "paths": ["/bin/"]}]},
                    {**ok, "layers": [{**entry, "note": ""}]},
                    {**ok, "layers": [{**entry, "owner": "x"}]},
                    {**ok, "layers": [entry, {"layer": "instance", "paths": ["bin/"]}]}):
            with self.subTest(bad=bad):
                self.assertNotEqual(layers.check(bad), [])


class TrackedTree(unittest.TestCase):
    # Tracked in a fork only, written there by bin/instance-new: its bin/test
    # (bin/instance-new --check) needs it classified; this repository has none.
    # instances/ (lot S1 Roots) is the same: this repository ships no instances/<id>/ yet.
    FORK_ONLY = {".gitattributes", "instances/"}

    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((ROOT / layers.MAP).read_text())
        cls.ids, cls.mods = layers.modules(ROOT)
        cls.files = layers.tracked(ROOT)

    def rules(self):
        self.assertEqual(layers.check(self.doc), [], layers.MAP)
        return layers.rules(self.doc)

    def test_shape_v1(self):
        self.rules()

    def test_every_tracked_file_has_a_layer(self):
        rs = self.rules()
        loose = [f for f in self.files if layers.classify(f, rs, self.mods) is None]
        self.assertEqual(loose, [], f"tracked files no path of {layers.MAP} classifies (add them, by folder)")

    def test_no_dead_path(self):
        rs = self.rules()
        won = {layers.match(f, rs) for f in self.files if f not in self.mods}
        dead = [p for p, layer in rs if layer != "data" and (p, layer) not in won and p not in self.FORK_ONLY]
        self.assertEqual(dead, [], f"paths of {layers.MAP} that classify no tracked file")

    def test_data_paths_are_ignored_by_git(self):
        rs = self.rules()
        tracked_data = [f for f in self.files if layers.classify(f, rs, self.mods) == "data"]
        self.assertEqual(tracked_data, [], "tracked files in the data layer")
        # One path the pattern covers: a file under a folder, the wildcards filled in.
        sample = {p: (p + "x" if p.endswith("/") else p.replace("*", "x").replace("?", "x"))
                  for p, layer in rs if layer == "data"}
        out = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "--", *sample.values()],
                             capture_output=True, text=True).stdout.splitlines()
        self.assertEqual([p for p, s in sample.items() if s not in out], [],
                         "data paths .gitignore does not ignore")

    def test_no_module_file_is_the_instances(self):
        rs = self.rules()
        inst = [f for f in self.mods if (layers.match(f, rs) or ("", ""))[1] == "instance"]
        self.assertEqual(inst, [], f"files of {layers.MODULES} that {layers.MAP} puts in instance")


if __name__ == "__main__":
    unittest.main()
