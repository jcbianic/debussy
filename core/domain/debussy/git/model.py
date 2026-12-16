"""model: what GitHub says, as the module Git gives it (pure): an issue and its place on a project, a pull request, and the rule
that says an address is a pull request's. Nothing here touches a process."""

from __future__ import annotations

import re
from dataclasses import dataclass

PULL_URL = re.compile(r"https://github\.com/([\w.-]+/[\w.-]+)/pull/(\d+)(?:[/?#]\S*)?")


@dataclass(frozen=True)
class IssueProject:
    """An issue's place on a GitHub Project: the project's title and the issue's status there (its column; empty: none)."""

    project: str
    status: str = ""


@dataclass(frozen=True)
class Issue:
    """An issue as GitHub tells it, when it is read: its number in its repository, its title and text, its address, whether it is open,
    whom it is assigned to, its milestone and labels, when it last changed."""

    number: int
    title: str
    url: str = ""
    body: str = ""
    state: str = "open"  # open | closed
    assignees: tuple[str, ...] = ()
    milestone: str = ""
    labels: tuple[str, ...] = ()
    updated_at: str = ""
    projects: tuple[IssueProject, ...] = ()  # its places on GitHub Projects


@dataclass(frozen=True)
class Pull:
    """A pull request as GitHub tells it, when it is read: whether it is open, merged or closed, its title, and the branches it
    compares (`head`, `base`: names as GitHub says them, empty when it said none), its number, address and text, who wrote it, whether
    it is a draft and whether it comes from a fork (`cross`)."""

    state: str  # open | merged | closed
    title: str = ""
    head: str = ""
    base: str = ""
    number: int = 0
    url: str = ""
    body: str = ""
    author: str = ""
    draft: bool = False
    cross: bool = False  # from a fork: its head is in another repository
    sha: str = ""  # the full id of its head's commit, empty when GitHub said none (card 545: a review is published on it)


def is_pull(url: str) -> bool:
    """Whether `url` is the address of a pull request of GitHub: the one rule that says a link is a pull request."""
    return PULL_URL.fullmatch(url) is not None


def pulled(url: str) -> tuple[str, int] | None:
    """The repository (`owner/name`, lower case) and the number of the pull request at `url`; None when it is not one."""
    m = PULL_URL.fullmatch(url)
    return (m[1].casefold(), int(m[2])) if m else None
