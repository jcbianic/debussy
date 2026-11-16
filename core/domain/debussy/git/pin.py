"""pin: the pin of an installed instance, committed and pushed in the instance's repository once Debussy runs on the new version
(ADR 0064 D4). Debussy's own commit, not an agent's (ADR 0063, D3): it adds the pin (`pyproject.toml`, and `uv.lock` unless git ignores
it), commits those alone, whatever else the tree holds, and pushes. It never merges, pulls nor rebases: a push the remote refuses (another
host pushed first) is a failure that is said, with the commit left in the clone.

    publish_pin(folder, version)   "pushed", "unchanged" (the pin was committed already: nothing is pushed), or "none" (`folder` is
                                   in no repository, which is its owner's choice); PIN_NOT_COMMITTED or PIN_NOT_PUSHED (refused)
                                   with why otherwise"""

from __future__ import annotations

import subprocess
from pathlib import Path

from debussy.kernel.errors import refused

TIMEOUT = 60.0
FILES = ("pyproject.toml", "uv.lock")  # the pin, and the lock that follows it


def _git(folder: Path, *args: str, code: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise refused(code, f"git : {e}") from None


def _said(r: subprocess.CompletedProcess[str]) -> str:
    return (r.stderr.strip().splitlines() or r.stdout.strip().splitlines() or ["sans un mot"])[-1]


def publish_pin(folder: Path, version: str) -> str:
    if _git(folder, "rev-parse", "--show-toplevel", code="PIN_NOT_COMMITTED").returncode != 0:
        return "none"
    files = [
        f
        for f in FILES
        if (folder / f).is_file() and _git(folder, "check-ignore", "--quiet", "--", f, code="PIN_NOT_COMMITTED").returncode == 1
    ]
    if not files or (r := _git(folder, "add", "--", *files, code="PIN_NOT_COMMITTED")).returncode != 0:
        raise refused("PIN_NOT_COMMITTED", f"l'épingle n'a pas pu être commitée : {_said(r) if files else 'aucun fichier à commiter'}")
    if _git(folder, "diff", "--cached", "--quiet", "--", *files, code="PIN_NOT_COMMITTED").returncode == 0:
        return "unchanged"
    subject, body = f"Pin Debussy {version}", "The runtime moved the pin when it updated (ADR 0064)."
    if (r := _git(folder, "commit", "--quiet", "-m", subject, "-m", body, "--", *files, code="PIN_NOT_COMMITTED")).returncode != 0:
        raise refused("PIN_NOT_COMMITTED", f"l'épingle n'a pas pu être commitée : {_said(r)}")
    if (r := _git(folder, "push", "--quiet", code="PIN_NOT_PUSHED")).returncode != 0:
        why = _said(r)
        advanced = "rejected" in r.stderr or "fetch first" in r.stderr or "non-fast-forward" in r.stderr
        raise refused(
            "PIN_NOT_PUSHED",
            "le distant a avancé : l'épingle est commitée ici mais pas poussée, et rien n'est fusionné (un autre host a poussé ?)"
            if advanced
            else f"l'épingle est commitée ici mais pas poussée : {why}",
        )
    return "pushed"
