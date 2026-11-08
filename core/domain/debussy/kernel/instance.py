"""instance: the instance Debussy runs for, as its own repository declares it (ADR 0015). Not a brick: every brick runs for it, none
owns it, and its definition is a versioned file of its repository, not a table of the ledger.

    # <the instance's repository>/debussy.toml
    [instance]
    id = "mauricio"             # [a-z0-9][a-z0-9-]*, stable: it names the instance's state folder
    name = "Mauricio"           # what the console shows
    version = "0.1.0"           # the instance's own version, X.Y.Z, tagged vX.Y.Z in its repository
    icon = "imagery/logo.svg"   # optional: a file of the repository, by a relative path
    product = "libon/Libon-Tempo"   # the Product: the repository (owner/name) the instance moves forward

    find(Path.cwd())     the first folder from there up that holds a `debussy.toml`, or None
    read(folder)         its `Instance`; a bad file is INVALID, a folder without one NOT_FOUND
    init(folder, name, product, debussy=…, upstream=…, checkout=None)
                         a new instance: its `debussy.toml` (id from the name, version 0.1.0) and, unless one is there, a
                         `pyproject.toml` that pins the running Debussy (`debussy-cli` from `upstream`, tag v<debussy>), or, for a
                         dev instance, Debussy's checkout (an editable path: `git pull` there updates it, no tag); EXISTS when one
                         is defined there already
    about(instance, checkout)
                         `About`: the version of Debussy that runs (its package's), the checkout it runs from (None: installed),
                         and the instance, or None when it runs bare"""

from __future__ import annotations

import json
import re
import tomllib
import unicodedata
from importlib.metadata import version
from pathlib import Path, PurePosixPath

from pydantic import BaseModel

from debussy.kernel.errors import DomainError, invalid, not_found

FILE = "debussy.toml"
ID = re.compile(r"[a-z0-9][a-z0-9-]*")
VERSION = re.compile(r"\d+\.\d+\.\d+")
PRODUCT = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
FIRST_VERSION = "0.1.0"


class Instance(BaseModel):
    folder: Path
    id: str
    name: str
    version: str
    icon: str | None = None
    product: str | None = None


class Created(BaseModel):
    """What `init` made: the instance, and the files it wrote in its folder."""

    instance: Instance
    files: list[str]


class About(BaseModel):
    """What runs: Debussy's version, and the instance it runs for (None: Debussy runs bare, as for its own tests)."""

    debussy: str
    checkout: Path | None = None  # Debussy runs from this checkout (a dev instance, or Debussy's own work); None: installed
    instance: Instance | None


def find(start: Path) -> Path | None:
    for p in (start, *start.parents):
        if (p / FILE).is_file():
            return p
    return None


def read(folder: Path) -> Instance:
    path = folder / FILE
    if not path.is_file():
        raise not_found("NO_INSTANCE", f"{path}: no instance is defined there")
    try:
        data = tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_INSTANCE_FILE", f"{path}: {e}") from None
    section = data.get("instance")

    def bad(why: str) -> DomainError:
        return invalid("BAD_INSTANCE", f"{path}: {why}")

    if not isinstance(section, dict):
        raise bad("no [instance] table")
    fields = {k: section.get(k) for k in ("id", "name", "version", "icon", "product")}
    if not isinstance(fields["id"], str) or not ID.fullmatch(fields["id"]):
        raise bad("id must match [a-z0-9][a-z0-9-]*")
    if not isinstance(fields["name"], str) or not fields["name"].strip():
        raise bad("name is required")
    if not isinstance(fields["version"], str) or not VERSION.fullmatch(fields["version"]):
        raise bad("version must be X.Y.Z")
    icon = fields["icon"]
    if icon is not None and (not isinstance(icon, str) or PurePosixPath(icon).is_absolute() or ".." in PurePosixPath(icon).parts):
        raise bad("icon must be a relative path inside the instance's folder")
    product = fields["product"]
    if product is not None and (not isinstance(product, str) or not PRODUCT.fullmatch(product)):
        raise bad("product must be a repository, owner/name")
    return Instance(folder=folder, id=fields["id"], name=fields["name"], version=fields["version"], icon=icon, product=product)


def slug(name: str) -> str:
    """An id from a name: its letters and digits, accents dropped, lower case, the rest made dashes."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def init(folder: Path, name: str, product: str, *, debussy: str, upstream: str, checkout: Path | None = None) -> Created:
    if (folder / FILE).exists():
        raise invalid("EXISTS", f"{folder / FILE}: an instance is defined there already")
    if not (id_ := slug(name)):
        raise invalid("BAD_INSTANCE", f"{name!r}: a name needs a letter or a digit")
    if not PRODUCT.fullmatch(product):
        raise invalid("BAD_INSTANCE", f"{product!r}: the Product is a repository, owner/name")
    q = json.dumps  # a TOML basic string
    folder.mkdir(parents=True, exist_ok=True)
    (folder / FILE).write_text(
        f"# What Debussy runs for (ADR 0015). Debussy itself is pinned in pyproject.toml.\n[instance]\nid = {q(id_)}\nname = {q(name)}\n"
        f"version = {q(FIRST_VERSION)}\nproduct = {q(product)}\n"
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


def debussy_version() -> str:
    return version("debussy")


def about(instance: Instance | None, checkout: Path | None = None) -> About:
    return About(debussy=debussy_version(), checkout=checkout, instance=instance)
