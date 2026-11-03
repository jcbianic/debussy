"""The home's own uncommitted work during a landing: what clashes with the branch, what is set aside (service.land step 4)."""
from __future__ import annotations

from guildery.repository.checkout import Checkout
from guildery.service._land_ctx import flat


def touched_dirty(home: Checkout, files: "list[str]") -> "tuple[list[str], list[str]]":
    """(the touched files the home has modified, the clashes found while reading them): an untracked file of the home that the
    branch touches is a clash. Renames and copies bring both names."""
    if not files:
        return [], []
    a = home.run("status", "--porcelain=v1", "-z", "--untracked-files=all", "--", *(f":(literal){f}" for f in files))
    entries = [e for e in a.out.split("\0")]
    dirty, clash, i = [], [], 0
    while i < len(entries):
        e = entries[i]
        if len(e) < 4:
            i += 1
            continue
        path = e[3:]
        if e[:2] == "??":
            clash.append(f"{path} (untracked in the home)")
        else:
            dirty.append(path)
            if e[0] in "RC":
                i += 1
                dirty.append(entries[i])
        i += 1
    return dirty, clash


def clashes(home: Checkout, old: str, new: str, dirty: "list[str]") -> "list[str]":
    """Of the home's modified files the branch touches, those the 3-way merge of the stash pop could not take (base `old`,
    the branch's version at `new`, the home's file as it is)."""
    found = []
    for p in dirty:
        base, theirs = home.show(old, p), home.show(new, p)
        file = home.path / p
        if base is not None and theirs is not None and file.is_file():
            if not home.merges(file, base, theirs):
                found.append(f"{p} (both changed it)")
        elif theirs is not None or file.exists():
            found.append(f"{p} (deleted on one side, changed on the other)")
    return found


class Stash:
    """The stash a landing makes of the home's touched files: `push` before the merge, `pop` (by its id) once landed."""

    def __init__(self, home: Checkout):
        self._home, self.sha = home, ""

    def push(self, slug: str, dirty: "list[str]") -> "str | None":
        """None when stashed (`self.sha` is its id), else why not."""
        before = self._home.out("rev-parse", "-q", "--verify", "refs/stash")
        a = self._home.run("stash", "push", "-q", "-m", f"bin/land {slug}: home changes on {' '.join(dirty)}", "--",
                           *(f":(literal){p}" for p in dirty))
        if a.code:
            return f"git stash push failed: {(a.out + a.err).strip()}"
        sha = self._home.out("rev-parse", "-q", "--verify", "refs/stash")
        if not sha or sha == before:
            return f"git stash push stashed nothing: {(a.out + a.err).strip()}"
        self.sha = sha
        return None

    def pop(self, say_err) -> bool:
        """True when nothing is held or the stash came back; False on a conflict (the stash is left) or when it is gone."""
        if not self.sha:
            return True
        ids = self._home.out("stash", "list", "--format=%H").splitlines()
        if self.sha not in ids:
            say_err(f"stash {self.sha} no longer in the stash list")
            return False
        n = ids.index(self.sha)
        if self._home.run("stash", "pop", "-q", f"stash@{{{n}}}").code == 0:
            self.sha = ""
            return True
        say_err(f"the stash pop conflicted; left as stash@{{{n}}} ({self.sha})")
        return False


def flat_clashes(found: "list[str]") -> str:
    return flat("".join(c + "\n" for c in found))
