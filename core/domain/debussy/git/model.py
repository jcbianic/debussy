"""model: what GitHub says, as the module Git gives it (pure): an issue and its place on a project, a pull request, and the rule
that says an address is a pull request's. Nothing here touches a process."""

from __future__ import annotations

import re
from dataclasses import dataclass

PULL_URL = re.compile(r"https://github\.com/[\w.-]+/[\w.-]+/pull/\d+(?:[/?#]\S*)?")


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
    """A pull request as GitHub tells it, when it is read: whether it is open, merged or closed, and its title."""

    state: str  # open | merged | closed
    title: str = ""


def is_pull(url: str) -> bool:
    """Whether `url` is the address of a pull request of GitHub: the one rule that says a link is a pull request."""
    return PULL_URL.fullmatch(url) is not None
