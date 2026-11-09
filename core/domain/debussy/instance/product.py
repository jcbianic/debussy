"""product: can Debussy reach the instance's Product, the repository its sessions work on (`product` in `debussy.toml`, glossary)?
Behind `Keeper.product`.

    reach("acme/app", at="…")    ProductCheck(product="acme/app", reachable=True, why="", checked_at=…); `reachable=False` and why when
                                 the repository does not answer (it does not exist, it is private and this host has no access, no network)

It asks the repository for its head (`git ls-remote`, nothing fetched), with no prompt for credentials: what the sessions would get. The
repository is read through one function, `ls(url) -> why` ("" when it answers): `remote_head` on this machine, any other in the tests."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable

from debussy.kernel.views import View

TIMEOUT = 20.0


class ProductCheck(View):
    product: str
    reachable: bool
    why: str = ""  # why it does not answer
    checked_at: str


def url(product: str) -> str:
    return f"https://github.com/{product}.git"


def remote_head(at: str) -> str:
    """Nothing (an empty string) when the repository at `at` answers; otherwise the last line git said, or why git did not run."""
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}  # a private repository fails at once instead of asking for a password
    try:
        r = subprocess.run(
            ["git", "ls-remote", "--exit-code", at, "HEAD"], capture_output=True, text=True, timeout=TIMEOUT, check=False, env=env
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        return str(e)
    if r.returncode == 0:
        return ""
    return (r.stderr.strip().splitlines() or [f"git ls-remote exited {r.returncode}"])[-1]


def reach(product: str, *, at: str, ls: Callable[[str], str] = remote_head) -> ProductCheck:
    why = ls(url(product))
    return ProductCheck(product=product, reachable=not why, why=why, checked_at=at)
