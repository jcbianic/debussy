"""scaffold: a new instance in a folder (`debussy instance init`, and `debussy start` where it finds none): its `debussy.toml` (id
from the name, version 0.1.0, and `dev = true` for a dev instance) and, unless one is there, a `pyproject.toml` that pins the running Debussy (`debussy-cli` from
Debussy's repository, tag v<version>), or, for a dev instance, Debussy's checkout (an editable path: `git pull` there updates it, no
tag). EXISTS when one is defined there already. It writes files only: no ledger, no git."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from debussy.kernel.errors import invalid, refused
from debussy.kernel.instance import FILE, PRODUCT, Instance, read
from debussy.kernel.views import View

FIRST_VERSION = "0.1.0"


class Created(View):
    """What `init` made: the instance, and the files it wrote in its folder."""

    instance: Instance
    files: list[str]


def slug(name: str) -> str:
    """An id from a name: its letters and digits, accents dropped, lower case, the rest made dashes."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def init(folder: Path, name: str, product: str, *, debussy: str, upstream: str, checkout: Path | None = None) -> Created:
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
        f"version = {q(FIRST_VERSION)}\nproduct = {q(product)}\n" + ("dev = true\n" if checkout is not None else "")
    )
    files = [FILE]
    if not (folder / "pyproject.toml").exists():
        if checkout is None:
            source = f'{{ git = {q(upstream)}, tag = {q("v" + debussy)}, subdirectory = "core/cli" }}'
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
    return Created(instance=read(folder), files=files)
