"""git: what Debussy still asks of git and GitHub itself, gathered in one module (not a brick: it names none, and has no table). The
rest, an agent does: it clones, branches, commits, pushes and opens its pull requests, and says what it declares (ADR 0063). Here:

    from debussy.git import Gh, branch_diff, parse_diff, locate
    Gh(gh).issues(repository, state, assignee, milestone)   the issues of a repository on GitHub, read by `gh` (to arm a card from one)
    Gh(gh).pull(url)                         the state and the title of a pull request, or None (what a link deposited shows)
    Issue, IssueProject, Pull, is_pull       what GitHub says, and whether an address is a pull request's
    branch_diff(repo, name); head(repo, branch)   what a branch changed against `origin/HEAD` in a clone, and its last commit
    parse_diff(text); locate(files, path, side, line)   that diff read into files and numbered rows (`FilePatch`),
                                             and where a line of a file is: what a comment on the diff is made on
    tags(url); run(checkout, *args); PULL     Debussy's own versions: the tags its repository publishes, a git command in its
                                             checkout, the command that pulls it
    clone(url, folder); update(folder)        a shallow copy of a repository, and that copy brought up to date (a library of skills)
    root(folder)                              the root of the tree a folder is in: where `debussy test` runs

Behind it: model.py (what GitHub says, pure), patch.py (a diff's text read, pure), github.py (`gh`), branch.py (a branch's diff),
repository.py (a remote's tags, a checkout, a tree's root), pin.py (the instance's pin, committed and pushed). Nothing else of the core runs `git` or `gh`, nor names a git command to
anyone: `test_the_core_runs_git_only_in_its_module` and `test_the_core_tells_no_agent_a_git_command` hold it, with no exceptions."""

from debussy.git.branch import branch_diff, head
from debussy.git.github import GH, Gh
from debussy.git.model import Issue, IssueProject, Pull, is_pull
from debussy.git.patch import FilePatch, locate
from debussy.git.patch import parse as parse_diff
from debussy.git.pin import publish_pin
from debussy.git.repository import PULL, clone, root, run, tags, update

__all__ = [
    "GH",
    "PULL",
    "FilePatch",
    "Gh",
    "Issue",
    "IssueProject",
    "Pull",
    "branch_diff",
    "clone",
    "head",
    "is_pull",
    "locate",
    "parse_diff",
    "publish_pin",
    "root",
    "run",
    "tags",
    "update",
]
