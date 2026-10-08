"""bin/console demos() (proposal 2026-10-08-d25): a before/after is `<key>-avant` and
`<key>-apres` of one kind in one folder, a lone `<key>-avant` pairs with the bare
`<key>` only, its expected text is `<key>.txt` (else `<name>.txt`, 300 characters
at most) and the .txt files are not demos."""
import unittest
from unittest import mock

from tests.support import load_script, tmp_home

CONSOLE = load_script("console")


class DemoPairs(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        p = mock.patch.object(CONSOLE, "HOME", self.home)
        p.start()
        self.addCleanup(p.stop)
        self.review = self.home / "bridge/review"
        self.review.mkdir(parents=True, exist_ok=True)

    def demos(self, files: dict) -> dict:
        for name, text in files.items():
            (self.review / name).parent.mkdir(parents=True, exist_ok=True)
            (self.review / name).write_text(text)
        return {d["name"] if not d["folder"] else f'{d["folder"]}/{d["name"]}': d for d in CONSOLE.demos()}

    def test_avant_and_apres_share_a_key_and_its_expected_text(self):
        ds = self.demos({"pr-2372-username-dark-avant.png": "", "pr-2372-username-dark-apres.png": "",
                         "pr-2372-username-dark.txt": "Le message d'erreur passe en rouge.\n\nLe champ ne bouge pas."})
        a, b = ds["pr-2372-username-dark-avant.png"], ds["pr-2372-username-dark-apres.png"]
        self.assertEqual((a["pair"], a["side"], b["pair"], b["side"]),
                         ("pr-2372-username-dark", "avant", "pr-2372-username-dark", "apres"))
        self.assertEqual(a["expect"], "Le message d'erreur passe en rouge.\nLe champ ne bouge pas.")
        self.assertEqual(b["expect"], a["expect"])
        self.assertNotIn("pr-2372-username-dark.txt", ds)

    def test_a_lone_avant_pairs_with_the_exact_bare_name_of_its_kind_only(self):
        ds = self.demos({"improve-x-board-avant.png": "", "improve-x-board.png": "", "improve-x-board.webm": "",
                         "improve-x-board-1920.png": "", "improve-y-install-avant.png": "", "improve-y-install-1920.png": ""})
        self.assertEqual((ds["improve-x-board.png"]["pair"], ds["improve-x-board.png"]["side"]), ("improve-x-board", "apres"))
        for n in ("improve-x-board.webm", "improve-x-board-1920.png", "improve-y-install-1920.png"):
            self.assertIsNone(ds[n]["side"], n)
        self.assertEqual(ds["improve-y-install-avant.png"]["side"], "avant")

    def test_a_bare_name_is_not_taken_when_the_apres_exists(self):
        ds = self.demos({"pr-1-a-avant.png": "", "pr-1-a-apres.png": "", "pr-1-a.png": ""})
        self.assertIsNone(ds["pr-1-a.png"]["side"])

    def test_a_composite_is_both_and_reads_the_key_text(self):
        ds = self.demos({"pr-2054-flow-avant-apres.mp4": "", "pr-2054-flow.txt": "La reprise garde la page."})
        d = ds["pr-2054-flow-avant-apres.mp4"]
        self.assertEqual((d["pair"], d["side"], d["expect"]), ("pr-2054-flow", "both", "La reprise garde la page."))

    def test_a_bare_name_in_another_folder_is_not_the_apres(self):
        ds = self.demos({"promo/s-avant.png": "", "s.png": "", "promo/s.png": ""})
        self.assertIsNone(ds["s.png"]["side"])
        self.assertEqual((ds["promo/s.png"]["pair"], ds["promo/s.png"]["side"]), ("s", "apres"))

    def test_a_single_media_has_its_own_text_cut_at_300(self):
        ds = self.demos({"release-1.4.0-recette-j1-02-apres-suppression.png": "",
                         "release-1.4.0-recette-j1-02-apres-suppression.txt": "x" * 400})
        d = ds["release-1.4.0-recette-j1-02-apres-suppression.png"]
        self.assertIsNone(d["side"])
        self.assertEqual(len(d["expect"]), 300)
        self.assertTrue(d["expect"].endswith("…"))

    def test_notes_carry_no_pair_nor_expected_text(self):
        ds = self.demos({"pr-5-avant.md": "note", "pr-5-avant.txt": "t"})
        self.assertEqual((ds["pr-5-avant.md"]["side"], ds["pr-5-avant.md"]["expect"]), (None, None))

    def test_a_txt_linked_outside_bridge_review_is_never_read(self):
        (self.home / "secret.env").write_text("GH_TOKEN=ghp_SECRETVALUE123\n")
        (self.review / "pr-1234-x.txt").symlink_to("../../secret.env")
        (self.review / "pr-1234-y.txt").symlink_to(self.home / "secret.env")
        ds = self.demos({"pr-1234-x.png": "", "pr-1234-y.png": ""})
        self.assertEqual((ds["pr-1234-x.png"]["expect"], ds["pr-1234-y.png"]["expect"]), (None, None))


if __name__ == "__main__":
    unittest.main()
