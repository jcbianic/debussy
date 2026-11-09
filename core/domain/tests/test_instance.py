"""The instance Debussy runs for (ADR 0015): its definition read from `debussy.toml`, found from a folder up, and where its state
lives by default."""

import tomllib
from pathlib import Path

import pytest

from debussy.instance import about
from debussy.instance.scaffold import entries, in_checkout, init
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import FILE, VERSION, debussy_version, find, read
from debussy.kernel.settings import Settings

TOML = """
[instance]
id = "acme"
name = "Acme"
version = "0.1.0"
icon = "imagery/logo.svg"
"""


def define(folder: Path, text: str = TOML) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / FILE).write_text(text)
    return folder


def test_read_gives_the_definition(tmp_path):
    i = read(define(tmp_path))
    assert (i.folder, i.id, i.name, i.version, i.icon) == (tmp_path, "acme", "Acme", "0.1.0", "imagery/logo.svg")


def test_a_dev_instance_says_so_and_any_other_is_not_one(tmp_path):
    assert read(define(tmp_path, TOML + "dev = true\n")).dev is True
    assert read(define(tmp_path)).dev is False and read(define(tmp_path, TOML + "dev = false\n")).dev is False


def test_the_icon_is_optional(tmp_path):
    assert read(define(tmp_path, TOML.replace('icon = "imagery/logo.svg"', ""))).icon is None


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("not = [toml", "BAD_INSTANCE_FILE"),
        ("[other]\nid = 'x'", "BAD_INSTANCE"),
        (TOML.replace('id = "acme"', 'id = "Ac Me"'), "BAD_INSTANCE"),
        (TOML.replace('name = "Acme"', ""), "BAD_INSTANCE"),
        (TOML.replace('version = "0.1.0"', 'version = "one"'), "BAD_INSTANCE"),
        (TOML.replace("imagery/logo.svg", "/etc/logo.svg"), "BAD_INSTANCE"),
        (TOML.replace("imagery/logo.svg", "../logo.svg"), "BAD_INSTANCE"),
        (TOML + 'dev = "yes"\n', "BAD_INSTANCE"),
    ],
)
def test_a_bad_definition_is_invalid_and_says_why(tmp_path, text, code):
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, text))
    assert (e.value.kind, e.value.code) == (Kind.INVALID, code) and str(tmp_path / FILE) in str(e.value)


def test_a_folder_without_a_definition_is_not_found(tmp_path):
    with pytest.raises(DomainError) as e:
        read(tmp_path)
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "NO_INSTANCE")


def test_find_climbs_to_the_first_folder_with_a_definition(tmp_path):
    define(tmp_path / "acme")
    deep = tmp_path / "acme" / "a" / "b"
    deep.mkdir(parents=True)
    assert find(deep) == tmp_path / "acme"
    assert find(tmp_path) is None


def test_the_four_packages_carry_one_version_the_one_that_runs():
    core = Path(__file__).resolve().parents[2]
    files = [core / "pyproject.toml", *(core / p / "pyproject.toml" for p in ("domain", "cli", "gateway"))]
    versions = {tomllib.loads(f.read_text())["project"]["version"] for f in files}
    assert versions == {debussy_version()} and VERSION.fullmatch(debussy_version())  # ADR 0015 D4: tagged vX.Y.Z


def test_about_says_which_debussy_runs_and_for_which_instance(tmp_path):
    a = about(read(define(tmp_path)))
    assert a.debussy == debussy_version() and a.instance is not None and a.instance.id == "acme"
    assert about(None).instance is None


def test_settings_find_the_instance_from_the_working_folder_and_keep_its_state_out_of_it(tmp_path):
    folder = define(tmp_path / "acme")
    s = Settings.from_env({"HOME": str(tmp_path / "me")}, cwd=folder / "sub")
    assert s.instance is not None and s.instance.folder == folder
    assert s.runtime == tmp_path / "me" / ".local" / "state" / "debussy" / "acme"
    assert Settings.from_env({"XDG_STATE_HOME": "/st"}, cwd=folder).runtime == Path("/st/debussy/acme")
    assert Settings.from_env({"DEBUSSY_RUNTIME": "/r"}, cwd=folder).runtime == Path("/r")


def test_settings_take_the_instance_the_environment_names_over_the_working_folder(tmp_path):
    named, here = define(tmp_path / "named"), define(tmp_path / "here", TOML.replace("acme", "other"))
    s = Settings.from_env({"DEBUSSY_INSTANCE": str(named), "XDG_STATE_HOME": "/st"}, cwd=here)
    assert s.instance is not None and s.instance.id == "acme"
    with pytest.raises(DomainError):
        Settings.from_env({"DEBUSSY_INSTANCE": str(tmp_path / "none")}, cwd=here)


def test_without_an_instance_debussy_runs_bare_its_state_under_its_home(tmp_path):
    s = Settings.from_env({"DEBUSSY_HOME": "/h"}, cwd=tmp_path)
    assert s.instance is None and s.runtime == Path("/h/runtime")


# ---- the Product, and creating an instance


def test_the_product_is_the_repository_the_instance_moves_forward(tmp_path):
    assert read(define(tmp_path, TOML + 'product = "acme/shop"\n')).product == "acme/shop"
    assert read(define(tmp_path)).product is None
    with pytest.raises(DomainError, match="product"):
        read(define(tmp_path, TOML + 'product = "not a repo"\n'))


def test_init_writes_the_definition_and_a_pyproject_pinning_the_running_debussy(tmp_path):
    folder = tmp_path / "acme"
    made = init(folder, "Acme Shop", "acme/shop", debussy="0.3.0", upstream="https://example.org/debussy.git")
    i = made.instance
    assert (i.id, i.name, i.version, i.product, i.folder) == ("acme-shop", "Acme Shop", "0.1.0", "acme/shop", folder)
    assert made.files == ["debussy.toml", "pyproject.toml", ".git"]
    pin = tomllib.loads((folder / "pyproject.toml").read_text())
    assert pin["project"]["name"] == "acme-shop" and pin["project"]["dependencies"] == ["debussy-cli"]
    src = pin["tool"]["uv"]["sources"]["debussy-cli"]
    assert src == {"git": "https://example.org/debussy.git", "tag": "v0.3.0", "subdirectory": "core/cli"}
    assert pin["tool"]["uv"]["package"] is False


def test_init_keeps_a_pyproject_already_there_and_refuses_an_instance_already_defined(tmp_path):
    (tmp_path / "pyproject.toml").write_text("# mine\n")
    made = init(tmp_path, "Démo", "acme/app", debussy="0.0.0", upstream="u")
    assert made.files == ["debussy.toml"] and (tmp_path / "pyproject.toml").read_text() == "# mine\n"
    assert made.instance.id == "demo"
    with pytest.raises(DomainError) as e:
        init(tmp_path, "Démo", "acme/app", debussy="0.0.0", upstream="u")
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "EXISTS")


@pytest.mark.parametrize(("name", "product"), [("", "acme/app"), ("!!!", "acme/app"), ("Démo", ""), ("Démo", "acme")])
def test_init_needs_a_name_and_a_product(tmp_path, name, product):
    with pytest.raises(DomainError) as e:
        init(tmp_path, name, product, debussy="0.0.0", upstream="u")
    assert e.value.kind == Kind.INVALID and not (tmp_path / FILE).exists()


def test_a_dev_instance_pins_debussy_s_checkout_and_needs_no_tag(tmp_path):
    made = init(tmp_path / "dev", "Debussy dev", "jcbianic/debussy", debussy="0.0.0", upstream="u", home=Path("/src/debussy"), dev=True)
    pin = tomllib.loads((tmp_path / "dev" / "pyproject.toml").read_text())
    assert pin["tool"]["uv"]["sources"]["debussy-cli"] == {"path": "/src/debussy/core/cli", "editable": True}
    assert made.instance.id == "debussy-dev" and "git pull" in (tmp_path / "dev" / "pyproject.toml").read_text()
    assert made.instance.dev is True  # marked in its debussy.toml: it updates by the checkout's commits
    assert init(tmp_path / "prod", "Prod", "acme/app", debussy="0.0.0", upstream="u").instance.dev is False


def test_an_instance_is_refused_in_debussy_s_checkout_and_a_dev_one_without_a_checkout(tmp_path):
    home = tmp_path / "home"
    (home / "core").mkdir(parents=True)
    with pytest.raises(DomainError) as e:
        init(home / "core", "Acme", "acme/shop", debussy="0.0.0", upstream="u", home=home)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "IN_CHECKOUT") and not (home / "core" / FILE).exists()
    with pytest.raises(DomainError) as e:
        init(tmp_path / "dev", "Acme", "acme/shop", debussy="0.0.0", upstream="u", dev=True)
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "NO_CHECKOUT") and not (tmp_path / "dev").exists()
    assert in_checkout(home / "core", home) and not in_checkout(tmp_path / "other", home) and not in_checkout(home, None)


def test_a_new_or_empty_folder_becomes_a_repository_and_one_that_holds_files_only_when_asked(tmp_path):
    new = init(tmp_path / "new", "A", "a/b", debussy="0.0.0", upstream="u")
    assert new.files[-1] == ".git" and (tmp_path / "new" / ".git").is_dir()
    (tmp_path / "empty").mkdir()
    assert init(tmp_path / "empty", "A", "a/b", debussy="0.0.0", upstream="u").files[-1] == ".git"
    (tmp_path / "full").mkdir()
    (tmp_path / "full" / "a.txt").write_text("x")
    assert ".git" not in init(tmp_path / "full", "A", "a/b", debussy="0.0.0", upstream="u").files
    assert not (tmp_path / "full" / ".git").exists()
    (tmp_path / "asked").mkdir()
    (tmp_path / "asked" / "a.txt").write_text("x")
    assert init(tmp_path / "asked", "A", "a/b", debussy="0.0.0", upstream="u", git_init=True).files[-1] == ".git"
    assert entries(tmp_path / "asked") == 4 and entries(tmp_path / "nowhere") == 0


def test_a_folder_already_in_a_repository_is_not_initialised_again(tmp_path):
    init(tmp_path, "A", "a/b", debussy="0.0.0", upstream="u")
    (tmp_path / "sub").mkdir()
    assert ".git" not in init(tmp_path / "sub", "B", "a/b", debussy="0.0.0", upstream="u").files


def test_about_says_when_debussy_runs_from_a_checkout():
    assert about(None, checkout=Path("/src/debussy")).checkout == Path("/src/debussy")
    assert about(None).checkout is None
