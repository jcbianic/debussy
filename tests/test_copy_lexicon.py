"""bin/lib/copy_lexicon.py on operating/copy-lexicon.json (proposal 2026-10-07-d14,
grill 1.4.0 q8): the strict lexicon outside the app, between letter boundaries,
on the scope the Livraison « copy » check reads."""
import unittest

from tests.support import ROOT

import copy_lexicon as CL

LEX = CL.load(ROOT / CL.LEXICON)
# Published notes of inklyne v1.0.0, line 20 (FR then EN): the sentence the check exists for.
V100 = "\n" * 19 + "  - \"Rapport « Parcours d'écriture » : une certification d'authenticité de votre texte.\"\n"
V100_EN = "\n" * 19 + "  - \"\\\"Writing Journey\\\" report: a text-authenticity certification.\"\n"
# Lines of past notes that use the verb, never the participle (v1.2.1:7, v1.3.1:11, v1.3.4:14).
CLEAN = """---
version: 1.3.4
---
  - { features: ["prima_lectio"], text: "Sur la carte « Connecter un client IA » de l'accueil, un bouton dédié revérifie l'état de la connexion sans recharger la page." }
  - { features: ["editor"], text: "plus besoin d'ouvrir la voie pour vérifier où vous en êtes." }
  - "Un clic sur le numéro de version, dans la barre latérale, vérifie immédiatement si une mise à jour est disponible."
  - "Improved provider settings and an approved proofreading flow."
"""


def words(text):
    return [w for _, w in CL.scan(text, LEX)]


class Boundaries(unittest.TestCase):
    def test_the_participle_hits_the_verb_never(self):
        self.assertEqual(words("Un relevé vérifié, des notes vérifiées."), ["vérifié", "vérifiées"])
        self.assertEqual(words("On vérifie, on revérifie, il faut vérifier."), [])

    def test_a_hyphen_is_a_boundary_a_letter_is_not(self):
        self.assertEqual(words("a text-authenticity certification"), ["authenticity", "certification"])
        self.assertEqual(words("waterproof, improve, éprouver, authenticated"), [])

    def test_case_and_decomposed_accents(self):
        self.assertEqual(words("PREUVE · Certifié · VÉRIFIÉ · Proven"), ["PREUVE", "Certifié", "VÉRIFIÉ", "Proven"])
        self.assertEqual(words("un texte ve\u0301rifie\u0301"), ["vérifié"])   # NFD as some editors save it

    def test_cent_pour_cent_humain_with_any_space(self):
        for s in ("100 % humain", "100\u00a0% humain", "100\u202f%\u00a0humaine", "100% humains", "100 %humaines"):
            with self.subTest(s=s):
                self.assertEqual(len(CL.scan(f"Un texte {s}.", LEX)), 1)
        self.assertEqual(words("100 % humanisé"), [])


class Notes(unittest.TestCase):
    def test_v100_line_20_is_caught(self):
        self.assertEqual(CL.scan(V100, LEX), [(20, "certification"), (20, "authenticité")])
        self.assertEqual(CL.scan(V100_EN, LEX), [(20, "authenticity"), (20, "certification")])

    def test_notes_without_a_term_are_clean(self):
        self.assertEqual(CL.scan(CLEAN, LEX), [])

    def test_lines_are_counted_from_one(self):
        self.assertEqual(CL.scan("titre\n\nune preuve\n", LEX), [(3, "preuve")])


class Scope(unittest.TestCase):
    def test_notes_and_landings_in_articles_out(self):
        for path, inside in (("frontend/content/release-notes/v1.4.0.md", True),
                             ("frontend/content/landings/fr.yml", True),
                             ("frontend/content/essay-landings/en.yml", True),
                             ("frontend/content/articles/craft/proof.md", False),
                             ("frontend/content/legal/terms.md", False),
                             ("frontend/src/components/Journey.tsx", False),
                             ("frontend/content/a/b-landings/x.yml", False)):
            with self.subTest(path=path):
                self.assertEqual(CL.in_scope(path, LEX), inside)


class Cli(unittest.TestCase):
    def test_exit_and_output(self):
        import contextlib
        import io
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            bad, ok = Path(d, "ad.txt"), Path(d, "ok.txt")
            bad.write_text("Écrit à la main.\nUn texte 100 % humain, certifié.\n")
            ok.write_text(CLEAN)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(CL.main([str(ok)]), 0)
                self.assertEqual(CL.main([str(ok), str(bad)]), 1)
            self.assertEqual(out.getvalue().splitlines(), [f"{bad}:2:100 % humain", f"{bad}:2:certifié"])
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(CL.main([]), 2)
                self.assertEqual(CL.main([str(Path(d, "missing.txt"))]), 2)


if __name__ == "__main__":
    unittest.main()
