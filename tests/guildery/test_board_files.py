"""board_files: the closed catalogue of the files that define a board (domain, pure) and what the service shows of them from a home
(listing, read). A throwaway home, never the live one."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.domain import board_files as rules  # noqa: E402
from guildery.service.board_files import BoardFiles  # noqa: E402

SELF = ["operating/improvement-themes.json", "operating/pipeline.json", "operating/workflows.json", "operating/proofs.json"]


class CatalogueTest(unittest.TestCase):
    def test_self_is_the_four_files_in_order(self):
        self.assertEqual([e.path for e in rules.catalogue("self")], SELF)

    def test_each_file_has_a_label_and_a_format_from_its_suffix(self):
        for e in rules.catalogue("self"):
            self.assertTrue(e.label.strip(), e.path)
            self.assertEqual(e.format, "json", e.path)

    def test_the_format_follows_the_suffix(self):
        self.assertEqual([rules.format_of(p) for p in ("a.json", "a.yaml", "a.yml", "a.md")], ["json", "yaml", "yaml", "md"])

    def test_an_unknown_kind_has_no_file(self):
        for kind in ("production", "", "self/..", "SELF", None):
            self.assertEqual(rules.catalogue(kind), (), repr(kind))


class ListingTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        (self.home / "operating").mkdir()

    def put(self, rel, data):
        (self.home / rel).write_bytes(data)

    def test_lists_present_files_with_their_size_in_bytes_and_omits_the_absent(self):
        self.put("operating/pipeline.json", b'{"a": 1}\n')
        self.put("operating/proofs.json", "{\"é\": 1}".encode())
        got = BoardFiles.open(self.home).listing("self")
        self.assertEqual([(f.path, f.size) for f in got], [("operating/pipeline.json", 9), ("operating/proofs.json", 9)])
        self.assertEqual([(f.label, f.format) for f in got], [(e.label, e.format) for e in rules.catalogue("self") if e.path in
                                                              ("operating/pipeline.json", "operating/proofs.json")])

    def test_a_home_with_none_of_them_lists_nothing(self):
        self.assertEqual(BoardFiles.open(self.home).listing("self"), ())

    def test_an_unknown_kind_lists_nothing_even_when_the_files_exist(self):
        self.put("operating/pipeline.json", b"{}")
        self.assertEqual(BoardFiles.open(self.home).listing("production"), ())

    def test_a_directory_in_place_of_a_file_is_omitted(self):
        (self.home / "operating/pipeline.json").mkdir()
        self.assertEqual(BoardFiles.open(self.home).listing("self"), ())


if __name__ == "__main__":
    unittest.main()
