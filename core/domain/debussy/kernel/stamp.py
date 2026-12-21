"""stamp: where some files stand, read by `stat` alone, never opened: a short word that moves when one of them is written, created or
removed, or an entry of one of the folders, and stays while none is. Each module stamps the files it keeps (`Keeper.stamp`,
`Runtime.stamp`, `git.stamp`); the gateway's mark adds them to the ledger's (ADR 0087, amended).

    stat_stamp(files, folders, known)   the word: 12 hex characters"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Iterable
from pathlib import Path


def stat_stamp(files: Iterable[Path] = (), folders: Iterable[Path] = (), known: object = ()) -> str:
    """The name, inode, time and size of each of `files` (one that is not there says so), and of each entry of `folders`, with `known`
    (what a module already stamped its own way), hashed: 12 hex characters. The inode tells a file replaced by a rename (git's refs, an
    atomic write) within the clock's grain; a folder's entries are stamped, not the folder itself, whose time a lock file made and removed
    beside them moves; an entry that does not stat (a dangling link, a file gone while it was read) says so, the others still count."""
    seen: list[str] = [repr(known)]
    for f in files:
        seen.append(f"{f.name}:{_stat(f)}")
    for d in folders:
        try:
            with os.scandir(d) as entries:
                found = sorted(entries, key=lambda e: e.name)
        except OSError:  # no folder
            seen.append(f"{d.name}/-")
            continue
        seen += [f"{d.name}/{e.name}:{_stat(e)}" for e in found]
    return hashlib.blake2b("|".join(seen).encode(), digest_size=6).hexdigest()


def _stat(path: Path | os.DirEntry[str]) -> str:
    try:
        st = path.stat()
    except OSError:
        return "-"
    return f"{st.st_ino}:{st.st_mtime_ns}:{st.st_size}"
