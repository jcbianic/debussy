"""gh_listed — GitHub as a script test sets it: a FakeGithub over the test's own `prs` list (the very
list, so the test may change it), `pr` reads from its `views` {number: row} (a number with no row is a failed
read), every call recorded in its `gh_calls`."""
import sys
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[1]) / "core/src"))
from guildery.repository.github import GithubError  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402


class Listed(FakeGithub):
    def __init__(self, test):
        super().__init__("o/r", prs=test.prs)
        self.test, self.calls = test, test.gh_calls

    def pr(self, ref, fields):
        self._enter("pr", ref)
        row = getattr(self.test, "views", {}).get(int(ref))
        if row is None:
            raise GithubError(f"gh pr view: no row for {ref}")
        return row
