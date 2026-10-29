"""Console v2 : le contrat vendu et le fichier des libellés sont là (hermétique, sans réseau)."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "console2" / "contract"


class Console2Vendored(unittest.TestCase):
    def test_contract_directory_exists_and_is_stamped(self):
        files = sorted(CONTRACT.rglob("*.ts"))
        self.assertTrue((CONTRACT / "contract.ts").is_file())
        self.assertGreater(len(files), 1)
        for f in files:
            head = f.read_text(encoding="utf-8").splitlines()[0]
            self.assertIn("debussy@791c1b0", head, f"{f}: en-tête de provenance manquant")

    def test_labels_file_exists(self):
        self.assertTrue((ROOT / "console2" / "app" / "utils" / "labels.ts").is_file())


if __name__ == "__main__":
    unittest.main()
