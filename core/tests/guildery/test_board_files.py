"""board_files: the closed catalogue of the files that define a board (domain, pure) and what the service shows of them from a home
(listing, read). A throwaway home, never the live one."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import board_files as rules  # noqa: E402
from guildery.domain.board_flow import Flow  # noqa: E402
from guildery.service.board_files import BoardFiles  # noqa: E402

SELF = ["core/etc/board-self.yaml", "core/etc/improvement-themes.json", "core/etc/pipeline.json", "core/etc/workflows.json", "core/etc/proofs.json"]


class CatalogueTest(unittest.TestCase):
    def test_self_is_the_five_files_in_order(self):
        self.assertEqual([e.path for e in rules.catalogue("self")], SELF)

    def test_each_file_has_a_label_and_a_format_from_its_suffix(self):
        for e in rules.catalogue("self"):
            self.assertTrue(e.label.strip(), e.path)
            self.assertEqual(e.format, "yaml" if e.path.endswith(".yaml") else "json", e.path)

    def test_the_board_file_comes_first_and_is_yaml(self):
        self.assertEqual(rules.catalogue("self")[0].path, "core/etc/board-self.yaml")
        self.assertEqual(rules.catalogue("self")[0].format, "yaml")

    def test_the_flow_path_is_the_self_board_file_and_no_other_kind_has_one(self):
        self.assertEqual(rules.flow_path("self"), "core/etc/board-self.yaml")
        for kind in ("production", "", "SELF", None):
            self.assertIsNone(rules.flow_path(kind), repr(kind))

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
        (self.home / "operating").mkdir(); (self.home / "core/etc").mkdir(parents=True, exist_ok=True)
    def put(self, rel, data):
        (self.home / rel).write_bytes(data)

    def test_lists_present_files_with_their_size_in_bytes_and_omits_the_absent(self):
        self.put("core/etc/pipeline.json", b'{"a": 1}\n')
        self.put("core/etc/proofs.json", "{\"é\": 1}".encode())
        got = BoardFiles.open(self.home).listing("self")
        self.assertEqual([(f.path, f.size) for f in got], [("core/etc/pipeline.json", 9), ("core/etc/proofs.json", 9)])
        self.assertEqual([(f.label, f.format) for f in got], [(e.label, e.format) for e in rules.catalogue("self") if e.path in
                                                              ("core/etc/pipeline.json", "core/etc/proofs.json")])

    def test_a_home_with_none_of_them_lists_nothing(self):
        self.assertEqual(BoardFiles.open(self.home).listing("self"), ())

    def test_an_unknown_kind_lists_nothing_even_when_the_files_exist(self):
        self.put("core/etc/pipeline.json", b"{}")
        self.assertEqual(BoardFiles.open(self.home).listing("production"), ())

    def test_a_directory_in_place_of_a_file_is_omitted(self):
        (self.home / "core/etc/pipeline.json").mkdir()
        self.assertEqual(BoardFiles.open(self.home).listing("self"), ())


class SecretTest(unittest.TestCase):
    def test_what_looks_like_a_secret(self):
        for text in ('-----BEGIN OPENSSH PRIVATE KEY-----\n', '{"t": "ghp_' + "a1" * 18 + '"}', "key=sk-ant-api03-abcdef0123456789",
                     "xoxb-123456789012-abcdefABCDEF", "github_pat_11AAAAAAA0abcdefghij_klmnop"):
            self.assertTrue(rules.looks_secret(text), text)

    def test_ordinary_words_are_not_secrets(self):
        for text in ('{"id": "task-based", "risk-free": "ask-me", "box": 1}', "skip-this sk- alone", "ghp_ alone"):
            self.assertFalse(rules.looks_secret(text), text)


class ReadTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        (self.home / "operating").mkdir(); (self.home / "core/etc").mkdir(parents=True, exist_ok=True)
        self.files = BoardFiles.open(self.home)

    def put(self, rel, data):
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def test_a_catalogue_file_comes_back_raw_byte_for_byte(self):
        raw = '{\n  "é":   [1,2],\r\n "z": null }\n\n'.encode()
        self.put("core/etc/workflows.json", raw)
        got = self.files.read("self", "core/etc/workflows.json")
        self.assertEqual((got.path, got.format, got.bytes, got.text), ("core/etc/workflows.json", "json", len(raw), raw.decode()))

    def test_an_empty_file_is_read(self):
        self.put("core/etc/proofs.json", b"")
        self.assertEqual(self.files.read("self", "core/etc/proofs.json").text, "")

    def test_the_ceiling_is_256_ko_and_the_file_at_the_ceiling_is_read(self):
        self.assertEqual(rules.MAX_BYTES, 256 * 1024)
        self.put("core/etc/pipeline.json", b" " * rules.MAX_BYTES)
        self.assertEqual(self.files.read("self", "core/etc/pipeline.json").bytes, rules.MAX_BYTES)
        self.put("core/etc/pipeline.json", b" " * (rules.MAX_BYTES + 1))
        self.assertIsNone(self.files.read("self", "core/etc/pipeline.json"))

    def test_outside_the_catalogue_nothing_is_read(self):
        for rel in ("operating/budget.json", "guildery.conf", "runtime/console.auth", "../operating/pipeline.json",
                    "operating/../operating/pipeline.json", "/operating/pipeline.json", str(self.home / "core/etc/pipeline.json"),
                    "operating/%2e%2e/guildery.conf", "operating%2fpipeline.json", "core/etc/pipeline.json\x00", "operating/.pipeline.json",
                    "./operating/pipeline.json", "operating//pipeline.json", "core/etc/pipeline.json/", "", None, 3):
            self.put("core/etc/pipeline.json", b"{}")
            self.put("operating/budget.json", b"{}")
            self.put("guildery.conf", b"X=1\n")
            self.assertIsNone(self.files.read("self", rel), repr(rel))

    def test_a_kind_other_than_self_reads_nothing(self):
        self.put("core/etc/pipeline.json", b"{}")
        for kind in ("production", "", "self/..", "SELF", None):
            self.assertIsNone(self.files.read(kind, "core/etc/pipeline.json"), repr(kind))

    def test_an_absent_file_or_a_directory_reads_nothing(self):
        self.assertIsNone(self.files.read("self", "core/etc/pipeline.json"))
        (self.home / "core/etc/pipeline.json").mkdir()
        self.assertIsNone(self.files.read("self", "core/etc/pipeline.json"))

    def test_a_symbolic_link_is_refused_even_towards_a_catalogue_file(self):
        self.put("core/etc/proofs.json", b"{}")
        os.symlink("proofs.json", self.home / "core/etc/pipeline.json")
        self.assertIsNone(self.files.read("self", "core/etc/pipeline.json"))
        self.assertEqual([f.path for f in self.files.listing("self")], ["core/etc/proofs.json"])
        self.assertIsNotNone(self.files.read("self", "core/etc/proofs.json"))

    def test_a_symbolic_link_on_a_folder_of_the_path_is_refused(self):
        other = self.home / "elsewhere"
        other.mkdir()
        (other / "pipeline.json").write_bytes(b"{}")
        (self.home / "operating").rmdir()
        os.symlink(other, self.home / "operating")
        self.assertIsNone(self.files.read("self", "core/etc/pipeline.json"))

    def test_a_file_that_is_not_utf8_reads_nothing(self):
        self.put("core/etc/pipeline.json", b'{"a": "\xff\xfe"}')
        self.assertIsNone(self.files.read("self", "core/etc/pipeline.json"))

    def test_a_file_that_carries_a_secret_reads_nothing(self):
        for body in (b"-----BEGIN PRIVATE KEY-----\n", b'{"t": "ghp_' + b"x9" * 18 + b'"}', b'{"k": "sk-proj-0123456789abcdef"}'):
            self.put("core/etc/pipeline.json", body)
            self.assertIsNone(self.files.read("self", "core/etc/pipeline.json"), body)

    def test_a_fifo_is_not_read_and_does_not_block(self):
        os.mkfifo(self.home / "core/etc/pipeline.json")
        self.assertIsNone(self.files.read("self", "core/etc/pipeline.json"))


class FlowTest(unittest.TestCase):
    """BoardFiles.flow: the parsed board, under the guards of read; None, never an error, whatever goes wrong."""
    REAL = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/etc/board-self.yaml"

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        (self.home / "operating").mkdir(); (self.home / "core/etc").mkdir(parents=True, exist_ok=True)
        self.files = BoardFiles.open(self.home)
        self.path = self.home / "core/etc/board-self.yaml"

    def put(self, data):
        self.path.write_bytes(data)

    def test_the_self_board_is_served_as_a_flow(self):
        self.put(self.REAL.read_bytes())
        got = self.files.flow("self")
        self.assertIsInstance(got, Flow)
        self.assertEqual(got.columns[0].id, "frame")
        self.assertIn("framing", [s.id for s in got.steps])

    def test_a_kind_other_than_self_has_no_flow(self):
        self.put(self.REAL.read_bytes())
        for kind in ("production", "", "SELF", None):
            self.assertIsNone(self.files.flow(kind), repr(kind))

    def test_an_absent_file_has_no_flow(self):
        self.assertIsNone(self.files.flow("self"))

    def test_a_symbolic_link_has_no_flow(self):
        (self.home / "real.yaml").write_bytes(self.REAL.read_bytes())
        os.symlink("../real.yaml", self.path)
        self.assertIsNone(self.files.flow("self"))

    def test_a_file_over_the_ceiling_has_no_flow(self):
        self.put(self.REAL.read_bytes() + b"#" * rules.MAX_BYTES)
        self.assertIsNone(self.files.flow("self"))

    def test_a_file_that_looks_secret_has_no_flow(self):
        self.put(self.REAL.read_bytes() + b"# -----BEGIN PRIVATE KEY-----\n")
        self.assertIsNone(self.files.flow("self"))

    def test_an_invalid_yaml_has_no_flow(self):
        for body in (b"board: self\n\tmode: x\n", b"- just\n- a list\n", b"board: self\nmode: free\n", b"", b"\xff\xfe"):
            self.put(body)
            self.assertIsNone(self.files.flow("self"), body)


if __name__ == "__main__":
    unittest.main()
