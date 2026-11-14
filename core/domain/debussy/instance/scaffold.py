"""scaffold: a new instance in a folder (`debussy instance init`, and `debussy start` where it finds none): its `debussy.toml` (id
from the name, version 0.1.0), a `boards/meta.toml` (the board of the instance itself, meta.toml here, unless one is there) and, unless one is there, a `.gitignore` that keeps `.env.local` and the Claude Code folder out of git (appended to the one there), a `pyproject.toml` that pins the running Debussy (`debussy-cli` from
Debussy's repository, tag v<version>), or, for a dev instance, Debussy's checkout (an editable path: `git pull` there updates it, no
tag). Refused: in Debussy's checkout (IN_CHECKOUT), a dev instance with no checkout (NO_CHECKOUT), EXISTS when one is defined there
already. The folder becomes a git repository when it is not in one and was new or empty, or when the caller says so. No ledger
(where a dev instance is marked so: `Keeper.set_dev`)."""

from __future__ import annotations

import json
import re
import subprocess
import unicodedata
from pathlib import Path

from debussy.instance.update import tagged
from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.instance import CLAUDE_FOLDER, FILE, LOCAL, PRODUCT, Instance, read
from debussy.kernel.views import View

FIRST_VERSION = "0.1.0"
IGNORED = (LOCAL, f"/{CLAUDE_FOLDER}/")  # what an instance's repository never versions: this machine's settings and Claude Code's login
META_BOARD = Path(__file__).with_name("meta.toml")  # the board every new instance ships with, `boards/meta.toml`


class Created(View):
    """What `init` made: the instance, and the files it wrote in its folder."""

    instance: Instance
    files: list[str]


def slug(name: str) -> str:
    """An id from a name: its letters and digits, accents dropped, lower case, the rest made dashes."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def entries(folder: Path) -> int:
    """How many entries a folder holds (0 when it does not exist)."""
    return sum(1 for _ in folder.iterdir()) if folder.is_dir() else 0


def in_checkout(folder: Path, home: Path | None) -> bool:
    """Whether `folder` is inside Debussy's checkout `home` (None when installed), which holds no instance."""
    return home is not None and folder.resolve().is_relative_to(home.resolve())


def init(
    folder: Path,
    name: str,
    product: str,
    *,
    debussy: str,
    upstream: str,
    home: Path | None = None,
    dev: bool = False,
    git_init: bool = False,
) -> Created:
    """The instance's files in `folder`; `home`: Debussy's checkout (None when installed); `git_init`: make a folder that already
    holds files a repository too (a new or empty one always is, unless it is in one)."""
    if in_checkout(folder, home):
        raise invalid(
            "IN_CHECKOUT", f"{folder} est dans le checkout de Debussy, qui ne tient aucune instance : créez-la dans un dossier à part"
        )
    if dev and home is None:
        raise not_found("NO_CHECKOUT", "ce Debussy est installé, pas tiré d'un checkout : une instance de dev tourne depuis un checkout")
    checkout = home if dev else None
    fresh = not entries(folder)
    if (folder / FILE).exists():
        raise refused("EXISTS", f"{folder / FILE} : une instance y est déjà définie")
    if not (id_ := slug(name)):
        raise invalid("BAD_INSTANCE", f"nom invalide {name!r} : il faut au moins une lettre ou un chiffre")
    if not PRODUCT.fullmatch(product):
        raise invalid("BAD_INSTANCE", f"Product invalide {product!r} : un dépôt, owner/name")
    q = json.dumps  # a TOML basic string
    folder.mkdir(parents=True, exist_ok=True)
    (folder / FILE).write_text(
        f"# What Debussy runs for (ADR 0015). Debussy itself is pinned in pyproject.toml.\n[instance]\nid = {q(id_)}\nname = {q(name)}\n"
        f"version = {q(FIRST_VERSION)}\nproduct = {q(product)}\n"
        "\n# Where `debussy start` listens: uncomment to give this instance ports of its own (two instances on one machine).\n"
        "# [ports]\n# gateway = 3151\n# console = 3150\n"
    )
    files = [FILE]
    if not (folder / "boards" / "meta.toml").exists():
        (folder / "boards").mkdir(exist_ok=True)
        (folder / "boards" / "meta.toml").write_text(META_BOARD.read_text(encoding="utf-8"), encoding="utf-8")
        files.append("boards/meta.toml")
    if not (folder / "pyproject.toml").exists():
        if checkout is None:
            source = f'{{ git = {q(upstream)}, tag = {q("v" + tagged(debussy))}, subdirectory = "core/cli" }}'
            how = f"The instance runs Debussy {debussy}: `uv sync`, then `uv run debussy start`. Updating Debussy moves the tag below."
        else:
            source = f"{{ path = {q(str(checkout / 'core' / 'cli'))}, editable = true }}"
            how = f"A dev instance: it runs Debussy from its checkout, {checkout}; `git pull` there updates it, with no tag."
        (folder / "pyproject.toml").write_text(
            f"# {how}\n"
            f'[project]\nname = {q(id_)}\nversion = {q(FIRST_VERSION)}\nrequires-python = ">=3.14"\ndependencies = ["debussy-cli"]\n\n'
            f"[tool.uv]\npackage = false\n\n[tool.uv.sources]\ndebussy-cli = {source}\n"
        )
        files.append("pyproject.toml")
    ignore = folder / ".gitignore"
    kept = ignore.read_text().splitlines() if ignore.exists() else []
    if missing := [line for line in IGNORED if line not in kept]:
        head = "\n".join(kept) + "\n" if kept else ""
        ignore.write_text(
            head
            + "# This machine's own: its settings and its Claude Code login (one account per instance, ADR 0020).\n"
            + "\n".join(missing)
            + "\n"
        )
        files.append(".gitignore")
    in_repo = subprocess.run(["git", "-C", str(folder), "rev-parse", "--git-dir"], capture_output=True, check=False).returncode == 0
    if not in_repo and (fresh or git_init):
        subprocess.run(["git", "init", "-q", str(folder)], check=True)
        files.append(".git")
    return Created(instance=read(folder), files=files)
