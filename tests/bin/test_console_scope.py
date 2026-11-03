"""bin/console issue_labels(): the subject Product files an issue under at the
cadrage (a sujet:* label, department.md *Cadrage* 3) is what the tab *Cadrage*
groups the milestone by: the first one as `sujet`, all of them in `sujets`
only when there are several (the « deux sujets » chip)."""
import unittest

from tests.support import load_script, ice

CONSOLE = load_script("console")


def labels(*names: str) -> dict:
    return CONSOLE.issue_labels({"labels": [{"name": n} for n in names]})


@ice
class IssueSujet(unittest.TestCase):
    def test_no_sujet_label_is_an_empty_subject(self):
        got = labels("priority:high", "type:bug", "dept:tech", "domain:sharing")
        self.assertEqual(got["sujet"], "")
        self.assertNotIn("sujets", got)
        self.assertEqual((got["priority"], got["type"], got["depts"]), ("high", "bug", ["tech"]))

    def test_one_sujet_label_names_the_subject_without_its_prefix(self):
        got = labels("dept:tech", "sujet:accélérer la landing")
        self.assertEqual(got["sujet"], "accélérer la landing")
        self.assertNotIn("sujets", got)

    def test_two_sujet_labels_keep_the_first_and_list_both(self):
        got = labels("sujet:accélérer la landing", "dept:qa", "sujet:durcir le relevé public")
        self.assertEqual(got["sujet"], "accélérer la landing")
        self.assertEqual(got["sujets"], ["accélérer la landing", "durcir le relevé public"])


if __name__ == "__main__":
    unittest.main()
