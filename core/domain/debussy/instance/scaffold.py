"""scaffold: a new instance in a folder (`debussy instance init`, and `debussy start` where it finds none): its `debussy.toml` (id
from the name, version 0.1.0) and, unless one is there, a `.gitignore` that keeps `.env.local` and the Claude Code folder out of git (appended to the one there), a `library.toml` that plugs in the default library (unless one is there, or `library=False`), a `README.md` that says how to start it (unless one is there; French or English by `language`, the installed or the dev start), a `pyproject.toml` that pins the running Debussy (`debussy-cli` from
Debussy's repository, tag v<version>), or, for a dev instance, Debussy's checkout (an editable path: `git pull` there updates it, no
tag). No board: a board's id is emitted by the ledger (ADR 0076), so the first one is made by `debussy board create --name`. Refused: in Debussy's checkout (IN_CHECKOUT), a dev instance with no checkout (NO_CHECKOUT), EXISTS when one is defined there
already. It writes files only: making the folder a repository is whoever creates the instance's, not Debussy's. No ledger: nothing marks an instance as dev."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import get_args

from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.instance import CLAUDE_FOLDER, FILE, LOCAL, PRODUCT, VIBE_FOLDER, Instance, Language, read, released, tagged
from debussy.kernel.views import View

FIRST_VERSION = "0.1.0"
DEFAULT_LIBRARY = (
    "jcbianic/debussy-templates"  # the library a new instance plugs in (`library.toml`), read from its repository, no copy made here
)
IGNORED = (
    LOCAL,
    f"/{CLAUDE_FOLDER}/",
    f"/{VIBE_FOLDER}/",
)  # what an instance's repository never versions: this machine's settings, the Claude Code and Mistral Vibe folders


README = {
    "fr": """# {name}

Instance Debussy du Product `{product}`.

## Démarrage

{start}

## Ports (facultatif)

Par défaut, la passerelle écoute sur 3151 et la console sur 3150. Pour donner à cette instance ses propres ports (deux instances sur une machine), décommentez la table `[ports]` de `debussy.toml`.

## État

L'état de l'instance (le registre, les journaux des sessions) vit hors de ce dépôt, sous le dossier d'état de Debussy : il ne change que par la commande `debussy`.
""",
    "en": """# {name}

Debussy instance for the Product `{product}`.

## Getting started

{start}

## Ports (optional)

By default the gateway listens on 3151 and the console on 3150. To give this instance ports of its own (two instances on one machine), uncomment the `[ports]` table of `debussy.toml`.

## State

The instance's state (the ledger, the session logs) lives outside this repository, under Debussy's state folder: it only changes through the `debussy` command.
""",
}
START = {
    ("fr", False): "Depuis ce dossier : `uv sync`, puis `uv run debussy start`.",
    ("en", False): "From this folder: `uv sync`, then `uv run debussy start`.",
    (
        "fr",
        True,
    ): "Instance de dev : elle tourne depuis le checkout de Debussy, `{checkout}`. Mettez-la à jour depuis ce checkout avec `debussy update apply`.",
    (
        "en",
        True,
    ): "Dev instance: it runs from Debussy's checkout, `{checkout}`. Bring it up to date from that checkout with `debussy update apply`.",
}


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
    language: str = "fr",
    library: bool = True,
) -> Created:
    """The instance's files in `folder`; `home`: Debussy's checkout (None when installed); `library`: whether it plugs the default library in
    (False: the Director said no, ADR 0117 D2, and no `library.toml` is written)."""
    if in_checkout(folder, home):
        raise invalid(
            "IN_CHECKOUT", f"{folder} est dans le checkout de Debussy, qui ne tient aucune instance : créez-la dans un dossier à part"
        )
    if dev and home is None:
        raise not_found("NO_CHECKOUT", "ce Debussy est installé, pas tiré d'un checkout : une instance de dev tourne depuis un checkout")
    checkout = home if dev else None
    if (folder / FILE).exists():
        raise refused("EXISTS", f"{folder / FILE} : une instance y est déjà définie")
    if not (id_ := slug(name)):
        raise invalid("BAD_INSTANCE", f"nom invalide {name!r} : il faut au moins une lettre ou un chiffre")
    if language not in get_args(Language):
        raise invalid("BAD_INSTANCE", f"langue invalide {language!r} : fr ou en")
    if not PRODUCT.fullmatch(product):
        raise invalid("BAD_INSTANCE", f"Product invalide {product!r} : un dépôt, owner/name")
    q = json.dumps  # a TOML basic string
    folder.mkdir(parents=True, exist_ok=True)
    (folder / FILE).write_text(
        f"# What Debussy runs for (ADR 0015). Debussy itself is pinned in pyproject.toml.\n[instance]\nid = {q(id_)}\nname = {q(name)}\n"
        f"version = {q(FIRST_VERSION)}\nlanguage = {q(language)}\nproduct = {q(product)}\n"
        "\n# Where `debussy start` listens: uncomment to give this instance ports of its own (two instances on one machine).\n"
        "# [ports]\n# gateway = 3151\n# console = 3150\n"
    )
    files = [FILE]
    if not (folder / "pyproject.toml").exists():
        if checkout is None:
            source = f'{{ git = {q(upstream)}, tag = {q("v" + released(tagged(debussy)))}, subdirectory = "core/cli" }}'
            how = f"The instance runs Debussy {debussy}: `uv sync`, then `uv run debussy start`. Updating Debussy moves the tag below."
        else:
            source = f"{{ path = {q(str(checkout / 'core' / 'cli'))}, editable = true }}"
            how = f"A dev instance: it runs Debussy from its checkout, {checkout}; `debussy update apply` pulls it, with no tag."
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
    if library and not (folder / "library.toml").exists():
        (folder / "library.toml").write_text(f"[[source]]\nsource = {q(DEFAULT_LIBRARY)}\n")
        files.append("library.toml")
    if not (folder / "README.md").exists():
        start = START[language, checkout is not None].format(checkout=checkout)
        (folder / "README.md").write_text(README[language].format(name=name, product=product, start=start))
        files.append("README.md")
    return Created(instance=read(folder), files=files)
