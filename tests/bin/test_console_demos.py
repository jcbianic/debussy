"""bin/console demos() (proposal 2026-10-08-d25): a before/after is `<key>-avant` and
`<key>-apres` of one kind in one folder, a lone `<key>-avant` pairs with the bare
`<key>` only, its expected text is `<key>.txt` (else `<name>.txt`, 300 characters
at most) and the .txt files are not demos. improve-2026-10-15-g2: the older
spellings pair too (side word inside the name, numbered, before/after), a side
word inside a name without its other half (a recette step) does not.
improve-2026-10-19-d3: each media's subject and variant, read on its pair key."""
import unittest
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")


@ice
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

    def test_older_spellings_pair_avant_with_apres_under_one_key(self):
        pairs = {   # avant, apres -> their key
            ("pr-2385-avant-epinglage-avant-clair-fr-desktop.png", "pr-2385-avant-epinglage-apres-clair-fr-desktop.png"):
                "pr-2385-avant-epinglage-clair-fr-desktop",
            ("pr-2385-epingle-avant-clair-fr-desktop.png", "pr-2385-epingle-apres-clair-fr-desktop.png"):
                "pr-2385-epingle-clair-fr-desktop",
            ("pr-2238-avant-1.png", "pr-2238-apres-1.png"): "pr-2238-1",
            ("pr-2238-avant-2.png", "pr-2238-apres-2.png"): "pr-2238-2",
            ("improve-x-d47-before-1-galerie-zoom.png", "improve-x-d47-after-1-galerie-zoom.png"): "improve-x-d47-1-galerie-zoom",
            ("improve-x-d47-before-2-apres-fermeture.png", "improve-x-d47-after-2-apres-fermeture.png"):
                "improve-x-d47-2-apres-fermeture",
            ("pr-1997-before-consent-sheet.png", "pr-1997-after-consent-sheet.png"): "pr-1997-consent-sheet",
            ("pr-1998-before.png", "pr-1998-after.png"): "pr-1998",
        }
        ds = self.demos({n: "" for ab in pairs for n in ab})
        for (a, b), key in pairs.items():
            self.assertEqual((ds[a]["pair"], ds[a]["side"], ds[b]["pair"], ds[b]["side"]), (key, "avant", key, "apres"), a)

    def test_a_side_word_naming_a_step_stays_unpaired(self):
        names = ["release-1.5.0-recette-j2-07-texte-avant-import.png", "release-1.5.0-recette-j2-09-apres-import.png",
                 "release-1.5.0-recette-j2-14-apres-publication.png", "release-1.5.0-recette-j1-14-apres-publication-nouvelle.png",
                 "release-1.5.0-recette-j2-24-cas1-pastille-pause-avant-rechargement.png",
                 "release-1.5.0-recette-j2-25-cas1-pastille-apres-rechargement.png"]
        ds = self.demos({n: "" for n in names})
        for n in names:
            self.assertEqual((ds[n]["pair"], ds[n]["side"]), (None, None), n)

    def test_composites_in_any_spelling_are_both(self):
        ds = self.demos({"pr-2187-before-after.png": "", "pr-1956-mobile-before-after.png": "",
                         "pr-2360-interrupteur-entites-avant-apres-mobile.mp4": "", "pr-7-flow-after-before.webm": ""})
        got = {n: (d["pair"], d["side"]) for n, d in ds.items()}
        self.assertEqual(got, {"pr-2187-before-after.png": ("pr-2187", "both"),
                               "pr-1956-mobile-before-after.png": ("pr-1956-mobile", "both"),
                               "pr-2360-interrupteur-entites-avant-apres-mobile.mp4": ("pr-2360-interrupteur-entites-mobile", "both"),
                               "pr-7-flow-after-before.webm": ("pr-7-flow", "both")})

    def test_halves_of_another_kind_or_folder_do_not_pair(self):
        ds = self.demos({"pr-9-avant-1.png": "", "pr-9-apres-1.mp4": "",
                         "promo/pr-8-before-scene.png": "", "pr-8-after-scene.png": ""})
        for n in ("pr-9-avant-1.png", "pr-9-apres-1.mp4", "promo/pr-8-before-scene.png", "pr-8-after-scene.png"):
            self.assertIsNone(ds[n]["side"], n)

    def test_subject_and_variant_are_read_on_the_pair_key(self):
        ds = self.demos({"pr-2652-proprietaire-sombre-en-1440-avant.png": "", "pr-2652-proprietaire-sombre-en-1440-apres.png": "",
                         "pr-2621-pied-de-page-dark-fr-desktop-avant.png": "", "pr-2621-pied-de-page-dark-fr-desktop-apres.png": "",
                         "pr-2618-worklist-light-fr-mobile-avant-apres.mp4": "", "pr-2215-notification-apres.png": "",
                         "pr-2618-worklist.md": ""})
        got = {n: (d["subject"], d["variant"]) for n, d in ds.items()}
        self.assertEqual(got, {
            "pr-2652-proprietaire-sombre-en-1440-avant.png": ("proprietaire", {"theme": "sombre", "lang": "en", "device": "1440"}),
            "pr-2652-proprietaire-sombre-en-1440-apres.png": ("proprietaire", {"theme": "sombre", "lang": "en", "device": "1440"}),
            "pr-2621-pied-de-page-dark-fr-desktop-avant.png": ("pied-de-page", {"theme": "sombre", "lang": "fr", "device": "desktop"}),
            "pr-2621-pied-de-page-dark-fr-desktop-apres.png": ("pied-de-page", {"theme": "sombre", "lang": "fr", "device": "desktop"}),
            "pr-2618-worklist-light-fr-mobile-avant-apres.mp4": ("worklist", {"theme": "clair", "lang": "fr", "device": "mobile"}),
            "pr-2215-notification-apres.png": ("pr-2215-notification", {}),
            "pr-2618-worklist.md": (None, None)})

    def test_a_ticket_number_or_a_year_is_no_width(self):
        ds = self.demos({"pr-1440-board-avant.png": "", "pr-1440-board-apres.png": "",
                         "improve-2026-10-08-d2-release-ship-390.png": "", "issue-320-carte-en.png": ""})
        got = {n: (d["subject"], d["variant"]) for n, d in ds.items()}
        self.assertEqual(got, {"pr-1440-board-avant.png": ("pr-1440-board", {}), "pr-1440-board-apres.png": ("pr-1440-board", {}),
                               "improve-2026-10-08-d2-release-ship-390.png": ("improve-2026-10-08-d2-release-ship", {"device": "390"}),
                               "issue-320-carte-en.png": ("carte", {"lang": "en"})})


if __name__ == "__main__":
    unittest.main()
