"""Console v2 : le contrat vendu et le fichier des libellés sont là (hermétique, sans réseau)."""
import pathlib
import re
import unittest

ROOT = next((p for p in pathlib.Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), pathlib.Path(__file__).resolve().parent.parent)
CONTRACT = ROOT / "core/console2" / "contract"


class Console2Vendored(unittest.TestCase):
    def test_contract_directory_exists_and_is_stamped(self):
        files = sorted(CONTRACT.rglob("*.ts"))
        self.assertTrue((CONTRACT / "contract.ts").is_file())
        self.assertGreater(len(files), 1)
        patched = {m for m in re.findall(r"^Fichier : `console2/contract/([^`]+)`", (CONTRACT / "LOCAL-PATCHES.md").read_text(encoding="utf-8"), re.M)}
        for f in files:
            head = f.read_text(encoding="utf-8").splitlines()[0]
            self.assertIn("debussy@791c1b0", head, f"{f}: en-tête de provenance manquant")
            # un écart local est déclaré des deux côtés : en-tête du fichier ET liste LOCAL-PATCHES.md, jamais l'un sans l'autre
            self.assertEqual("ÉCART LOCAL Guildery" in head, str(f.relative_to(CONTRACT)) in patched, f"{f}: écart local non documenté (ou documenté sans en-tête)")

    def test_the_only_local_patch_is_later_and_is_additive(self):
        text = (CONTRACT / "contract.ts").read_text(encoding="utf-8")
        self.assertIn('export type VerdictKind = "validate" | "adjust" | "reject" | "later";', text)
        self.assertIn('export type CommandKind = Command["kind"] | "later";', text)
        self.assertIn('| { kind: "board-mode"; context: string; mode: "local" | "cloud" | "both"; default?: "local" | "cloud" }', text)   # n° 6
        self.assertNotIn("board-cards", text)   # n° 8 retiré : toute carte est orchestrée
        self.assertNotIn("cardMode", text)   # n° 11 retiré
        self.assertIn('| { kind: "problem"; description: string; context?: string; screen?: string }', text)   # n° 15
        self.assertIn('| { kind: "answers"; task: string; answers: AnswerInput[] }', text)   # n° 13
        self.assertIn('| { kind: "board-focus"; context: string; focus: boolean }', text)   # n° 17
        self.assertEqual(text.count("ÉCART LOCAL Guildery"), 9)

    def test_a_card_waiting_for_the_director_is_an_additive_patch(self):
        text = (CONTRACT / "contract" / "card.ts").read_text(encoding="utf-8")
        self.assertIn('  waitingDirector?: { since: string; item: string; gesture: "answer" | "go" | "validate"; cta: string; overdue?: true };', text)   # n° 13
        self.assertIn("## 13. ", (CONTRACT / "LOCAL-PATCHES.md").read_text(encoding="utf-8"))

    def test_a_card_family_is_an_additive_patch(self):
        text = (CONTRACT / "contract" / "card.ts").read_text(encoding="utf-8")
        self.assertIn("parent?: string; children?: string[]", text)   # n° 20
        self.assertIn("n° 20", text.splitlines()[0])
        self.assertIn("## 20. ", (CONTRACT / "LOCAL-PATCHES.md").read_text(encoding="utf-8"))

    def test_labels_file_exists(self):
        self.assertTrue((ROOT / "core/console2" / "app" / "utils" / "labels.ts").is_file())


if __name__ == "__main__":
    unittest.main()
