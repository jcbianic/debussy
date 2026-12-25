"""The instance Debussy runs for (ADR 0015): its definition read from `debussy.toml`, found from a folder up, where its state
lives by default, and its mode on this machine (dev or production), kept in the ledger."""

import re
import tomllib
from pathlib import Path

import pytest

from conftest import cloned, committed, touching, write_agent
from debussy import instance as instance_module
from debussy.git import Position
from debussy.instance.scaffold import entries, in_checkout, init
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.clock import shifted
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import FILE, debussy_version, find, read, read_local
from debussy.kernel.settings import Settings
from debussy.library import Upstream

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


def test_the_language_is_french_unless_the_definition_says_english_and_nothing_else_reads(tmp_path):
    assert read(define(tmp_path)).language == "fr"
    assert read(define(tmp_path, TOML.replace('version = "0.1.0"', 'version = "0.1.0"\nlanguage = "en"'))).language == "en"
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, TOML.replace('version = "0.1.0"', 'version = "0.1.0"\nlanguage = "de"')))
    assert e.value.code == "BAD_INSTANCE" and "language : fr ou en est attendu" in str(e.value)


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


def test_the_four_packages_take_their_version_from_the_tag_alone():
    core = Path(__file__).resolve().parents[2]
    files = {
        core / "pyproject.toml": "tools/version.py",
        **{core / p / "pyproject.toml": "../tools/version.py" for p in ("domain", "cli", "gateway")},
    }
    for file, source in files.items():
        toml = tomllib.loads(file.read_text())
        assert "version" not in toml["project"] and toml["project"]["dynamic"] == ["version"], file  # no file says a version
        assert toml["tool"]["hatch"]["version"] == {"source": "code", "path": source}, file
    assert re.fullmatch(r"\d+\.\d+\.\d+(-nightly\.\d+)?(\+(\d+\.g[0-9a-f]+|untagged))?", debussy_version())


def test_about_says_which_debussy_runs_and_for_which_instance(world, tmp_path):
    a = world.keeper(Settings(home=None, runtime=tmp_path / "st", instance=read(define(tmp_path)))).about()
    assert a.debussy == world.running and a.instance is not None and a.instance.id == "acme"
    assert world.instance.about().instance is None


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


def test_the_product_is_the_repository_the_instance_moves_forward(tmp_path):
    assert read(define(tmp_path, TOML + 'product = "acme/shop"\n')).product == "acme/shop"
    assert read(define(tmp_path)).product is None
    with pytest.raises(DomainError, match="product"):
        read(define(tmp_path, TOML + 'product = "not a repo"\n'))


def test_the_channel_is_stable_unless_the_definition_says_nightly(tmp_path):
    assert read(define(tmp_path)).channel == "stable"
    assert read(define(tmp_path, TOML + 'channel = "nightly"\n')).channel == "nightly"
    with pytest.raises(DomainError, match="channel"):
        read(define(tmp_path, TOML + 'channel = "beta"\n'))


def test_a_nightly_debussy_pins_its_nightly_tag(tmp_path):
    init(tmp_path / "acme", "Acme", "acme/shop", debussy="0.2.0.dev3", upstream="https://example.org/debussy.git")
    assert 'tag = "v0.2.0-nightly.3"' in (tmp_path / "acme" / "pyproject.toml").read_text()


def test_init_writes_the_definition_and_a_pyproject_pinning_the_running_debussy(tmp_path):
    folder = tmp_path / "acme"
    made = init(folder, "Acme Shop", "acme/shop", debussy="0.3.0", upstream="https://example.org/debussy.git")
    i = made.instance
    assert (i.id, i.name, i.version, i.product, i.folder) == ("acme-shop", "Acme Shop", "0.1.0", "acme/shop", folder)
    assert made.files == ["debussy.toml", "pyproject.toml", ".gitignore", "library.toml", "README.md"]
    pin = tomllib.loads((folder / "pyproject.toml").read_text())
    assert pin["project"]["name"] == "acme-shop" and pin["project"]["dependencies"] == ["debussy-cli"]
    src = pin["tool"]["uv"]["sources"]["debussy-cli"]
    assert src == {"git": "https://example.org/debussy.git", "tag": "v0.3.0", "subdirectory": "core/cli"}
    assert pin["tool"]["uv"]["package"] is False


def test_init_declares_the_default_library_without_copying_it_and_keeps_a_library_toml_already_there(tmp_path):
    up = "https://example.org/debussy.git"
    made = init(tmp_path / "a", "Acme", "acme/shop", debussy="0.3.0", upstream=up)
    assert tomllib.loads((tmp_path / "a" / "library.toml").read_text()) == {"source": [{"source": "jcbianic/debussy-templates"}]}
    assert "library.toml" in made.files
    read_back = Upstream(tmp_path / "a" / "library.toml", tmp_path / "runtime").skills.sources()
    assert [(s.source, s.available) for s in read_back] == [("jcbianic/debussy-templates", None)]
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "library.toml").write_text("# mine\n")
    kept = init(tmp_path / "b", "Acme", "acme/shop", debussy="0.3.0", upstream=up)
    assert (tmp_path / "b" / "library.toml").read_text() == "# mine\n" and "library.toml" not in kept.files


@pytest.mark.proves("421:C2")
def test_init_declares_no_library_when_it_is_not_asked_to_and_the_setup_says_what_is_left(world, tmp_path):
    made = init(tmp_path, "Acme", "acme/shop", debussy="0.3.0", upstream="https://example.org/debussy.git", library=False)
    assert not (tmp_path / "library.toml").exists() and "library.toml" not in made.files
    k = world.keeper(Settings(home=None, runtime=tmp_path / "st", instance=made.instance))
    s = k.setup()
    assert [x.id for x in s.steps if not x.done][:2] == ["library", "steward"] and s.next == "library"


def test_init_writes_the_language_french_unless_asked_otherwise(tmp_path):
    up = "https://example.org/debussy.git"
    fr = init(tmp_path / "a", "Acme", "acme/shop", debussy="0.3.0", upstream=up)
    en = init(tmp_path / "b", "Acme", "acme/shop", debussy="0.3.0", upstream=up, language="en")
    assert tomllib.loads((tmp_path / "a" / FILE).read_text())["instance"]["language"] == "fr" and fr.instance.language == "fr"
    assert tomllib.loads((tmp_path / "b" / FILE).read_text())["instance"]["language"] == "en" and en.instance.language == "en"
    with pytest.raises(DomainError) as e:
        init(tmp_path / "c", "Acme", "acme/shop", debussy="0.3.0", upstream=up, language="de")
    assert e.value.code == "BAD_INSTANCE" and not (tmp_path / "c" / FILE).exists()


def test_a_new_definition_shows_the_ports_commented_so_the_key_is_found_and_the_defaults_hold(tmp_path):
    folder = tmp_path / "acme"
    made = init(folder, "Acme", "acme/shop", debussy="0.3.0", upstream="https://example.org/debussy.git")
    text = (folder / FILE).read_text()
    assert "# [ports]\n# gateway = 3151\n# console = 3150\n" in text
    assert "ports" not in tomllib.loads(text) and made.instance.ports.model_dump() == {"gateway": 3151, "console": 3150}


def test_init_writes_a_readme_that_says_how_to_start_an_installed_instance(tmp_path):
    made = init(tmp_path / "a", "Acme Shop", "acme/shop", debussy="0.3.0", upstream="u")
    text = (tmp_path / "a" / "README.md").read_text()
    assert "README.md" in made.files and text.startswith("# Acme Shop")
    assert "acme/shop" in text and "uv sync" in text and "uv run debussy start" in text and "[ports]" in text
    assert "debussy update apply" not in text


def test_init_writes_the_dev_readme_from_the_checkout_and_in_english_when_asked(tmp_path):
    init(tmp_path / "d", "Dev", "a/b", debussy="0.0.0", upstream="u", home=Path("/src/debussy"), dev=True, language="en")
    text = (tmp_path / "d" / "README.md").read_text()
    assert "debussy update apply" in text and "/src/debussy" in text and "uv sync" not in text and "Getting started" in text


def test_init_keeps_a_readme_already_there(tmp_path):
    (tmp_path / "README.md").write_text("# mine\n")
    made = init(tmp_path, "Acme", "acme/shop", debussy="0.3.0", upstream="u")
    assert (tmp_path / "README.md").read_text() == "# mine\n" and "README.md" not in made.files


def test_init_keeps_a_pyproject_already_there_and_refuses_an_instance_already_defined(tmp_path):
    (tmp_path / "pyproject.toml").write_text("# mine\n")
    made = init(tmp_path, "Démo", "acme/app", debussy="0.0.0", upstream="u")
    assert (
        made.files == ["debussy.toml", ".gitignore", "library.toml", "README.md"]
        and (tmp_path / "pyproject.toml").read_text() == "# mine\n"
    )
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
    assert made.instance.id == "debussy-dev" and "`debussy update apply` pulls it" in (tmp_path / "dev" / "pyproject.toml").read_text()
    assert "dev" not in tomllib.loads((tmp_path / "dev" / FILE).read_text())["instance"]  # the mode is said to its ledger, on this machine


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


def test_the_instance_is_files_only_making_its_folder_a_repository_is_not_debussy_s(tmp_path):
    made = init(tmp_path / "new", "A", "a/b", debussy="0.0.0", upstream="u")
    assert ".git" not in made.files and not (tmp_path / "new" / ".git").exists()
    assert entries(tmp_path / "new") == 5 and entries(tmp_path / "nowhere") == 0


def test_about_says_when_debussy_runs_from_a_checkout(world, tmp_path):
    assert world.keeper(Settings(home=Path("/src/debussy"), runtime=tmp_path)).about().checkout == Path("/src/debussy")
    assert world.instance.about().checkout is None


def test_what_runs_says_the_ledger_s_version_as_it_is_now_and_the_one_its_code_reads_up_to(tmp_path):
    from debussy import runtime, schema
    from debussy.kernel.sqlite import Ledger

    file = tmp_path / "st" / "l.sqlite"
    settings = Settings(home=None, runtime=tmp_path / "st", instance=read(define(tmp_path / "acme")))
    mine = runtime.wire(Ledger(file, schema.MIGRATIONS), settings)
    n = len(schema.MIGRATIONS)
    assert (mine.about().ledger, mine.about().reads) == (n, n)
    Ledger(file, (*schema.MIGRATIONS, "CREATE TABLE later (x)"), migrate=True)  # a newer Debussy migrates the file under it
    assert (mine.about().ledger, mine.about().reads) == (n + 1, n)


def test_the_priority_is_optional_and_orders_nothing_by_default(tmp_path):
    p = read(define(tmp_path)).priority
    assert (p.posts, p.boards, p.states) == ((), (), ()) and p.rank("any", "any", "any") == (0, 0, 0)


def test_the_priority_ranks_by_function_then_board_then_state_what_it_does_not_name_comes_last(tmp_path):
    text = TOML + '[priority]\nposts = ["board-steward", "handler"]\nboards = ["a", "b"]\nstates = ["landing"]\n'
    p = read(define(tmp_path, text)).priority
    assert p.rank("board-steward", "b", "") == (0, 1, 1)
    assert p.rank("handler", "a", "landing") == (1, 0, 0)
    assert p.rank("", "c", "build") == (2, 2, 1)  # an agent without a function comes after those the list names


def test_the_priority_says_its_posts(tmp_path):
    i = read(define(tmp_path, TOML + '[priority]\nposts = ["instance-steward", "board-steward", "handler"]\n'))
    assert i.priority.posts == ("instance-steward", "board-steward", "handler")


def test_a_word_that_is_no_post_is_read_as_written_and_ranks_as_a_typo(tmp_path):
    i = read(define(tmp_path, TOML + '[priority]\nposts = ["handler", "ghost", "stage-steward"]\n'))
    assert i.priority.posts == ("handler", "ghost", "stage-steward")


@pytest.mark.parametrize(
    "extra",
    ["master = { ravel = 2 }\n", 'master = "x"\n', 'colour = "red"\n', "dev = true\n"],  # `dev` is each machine's, not the definition's,
)
def test_an_unknown_key_of_the_instance_is_refused_master_among_them(tmp_path, extra):
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, TOML + extra))
    key = extra.split(" ")[0]
    assert e.value.code == "BAD_INSTANCE" and f"instance : clé inconnue '{key}'" in e.value.why and "sont attendues" in e.value.why


def test_the_functions_key_of_the_priority_is_an_unknown_key(tmp_path):
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, TOML + '[priority]\nfunctions = ["handler"]\n'))
    assert e.value.code == "BAD_INSTANCE" and "priority : clé inconnue 'functions'" in e.value.why


def test_the_instance_says_its_steward(tmp_path):
    assert read(define(tmp_path, TOML + "steward = { ravel = 2, satie = 1 }\n")).steward == {"ravel": 2, "satie": 1}


def test_the_priority_by_role_no_longer_reads_and_says_where_to_write(tmp_path):
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, TOML + '[priority]\nroles = ["board-master"]\n'))
    assert e.value.code == "BAD_INSTANCE" and "[priority] roles ne se lit plus" in e.value.why and "posts" in e.value.why


@pytest.mark.parametrize(
    "table",
    [
        "priority = 3",
        "[priority]\nteams = []",
        "[priority]\nposts = 'board-steward'",
        "[priority]\nfunctions = 'board-master'",
        "[priority]\nboards = ['a', 'a']",
    ],
)
def test_a_bad_priority_is_invalid_and_says_where(tmp_path, table):
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, TOML + table + "\n" if table.startswith("[") else table + "\n" + TOML))
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_INSTANCE") and "priority" in e.value.why


def test_the_ports_are_optional_and_default_to_the_gateway_3151_and_the_console_3150(tmp_path):
    assert read(define(tmp_path)).ports.model_dump() == {"gateway": 3151, "console": 3150}


def test_the_ports_are_read_one_by_one_the_other_keeps_its_default(tmp_path):
    assert read(define(tmp_path, TOML + "[ports]\ngateway = 3251\nconsole = 3250\n")).ports.model_dump() == {
        "gateway": 3251,
        "console": 3250,
    }
    assert read(define(tmp_path, TOML + "[ports]\nconsole = 3250\n")).ports.model_dump() == {"gateway": 3151, "console": 3250}


def test_the_ports_are_a_field_of_the_instance_the_console_is_given(tmp_path):
    assert read(define(tmp_path)).model_dump()["ports"] == {"gateway": 3151, "console": 3150}


@pytest.mark.parametrize(
    ("table", "named"),
    [
        ("ports = 3", "ports"),
        ("[ports]\nweb = 3000", "web"),
        ("[ports]\ngateway = 0", "ports.gateway"),
        ("[ports]\nconsole = 65536", "ports.console"),
        ("[ports]\ngateway = -1", "ports.gateway"),
        ("[ports]\ngateway = '3251'", "ports.gateway"),
        ("[ports]\ngateway = true", "ports.gateway"),
        ("[ports]\ngateway = 3000\nconsole = 3000", "ports"),
        ("[ports]\ngateway = 3150", "ports"),
    ],
)
def test_a_bad_ports_table_is_invalid_and_names_the_key(tmp_path, table, named):
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, TOML + table + "\n" if table.startswith("[") else table + "\n" + TOML))
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_INSTANCE") and named in e.value.why


def test_one_port_that_meets_the_other_s_default_says_so_and_asks_for_the_other_key(tmp_path):
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, TOML + "[ports]\ngateway = 3150\n"))
    assert e.value.why.endswith("ports.gateway : 3150 est déjà le port par défaut de console ; donnez aussi ports.console")
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, TOML + "[ports]\nconsole = 3151\n"))
    assert e.value.why.endswith("ports.console : 3151 est déjà le port par défaut de gateway ; donnez aussi ports.gateway")
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, TOML + "[ports]\ngateway = 3000\nconsole = 3000\n"))
    assert e.value.why.endswith("ports : le gateway et la console ne peuvent pas écouter sur le même port (3000)")


def test_the_instance_knows_which_ports_its_file_wrote_even_at_their_default(tmp_path):
    assert read(define(tmp_path)).ports_written == frozenset()
    assert read(define(tmp_path, TOML + "[ports]\ngateway = 3151\n")).ports_written == {"gateway"}
    assert "ports_written" not in read(define(tmp_path)).model_dump()


def test_the_relief_threshold_is_70_percent_by_default_a_model_s_over_it_a_post_s_over_both(tmp_path):
    r = read(define(tmp_path)).relief
    assert (r.threshold, r.of("opus"), r.of("opus", post=50)) == (70, 70, 50)
    text = TOML + "[relief]\nthreshold = 80\nmodels = { opus = 60, sonnet = 75 }\n"
    r = read(define(tmp_path, text)).relief
    assert (r.of("sonnet"), r.of("haiku"), r.of(""), r.of("opus", post=90)) == (75, 80, 80, 90)
    assert r.of("claude-opus-5-5") == 60  # a model as Claude Code serves it: by the word it holds


@pytest.mark.parametrize(
    "table",
    [
        "relief = 3",
        "[relief]\nthreshold = 0",
        "[relief]\nthreshold = 101",
        "[relief]\nthreshold = '70'",
        "[relief]\nmodels = { opus = true }",
        "[relief]\nmodels = 60",
        "[relief]\nlevel = 70",
    ],
)
def test_a_bad_relief_is_invalid_and_says_where(tmp_path, table):
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, TOML + table + "\n" if table.startswith("[") else table + "\n" + TOML))
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_INSTANCE") and "relief" in e.value.why


def test_without_an_archive_table_the_instance_reads_as_before_and_archives_nothing(tmp_path):
    assert read(define(tmp_path)).archive is None


@pytest.mark.parametrize(
    ("after", "minutes"), [(None, 7 * 24 * 60), ("30m", 30), ("2h", 120), ("14d", 14 * 24 * 60), ("365d", 365 * 24 * 60)]
)
def test_the_archive_table_names_the_archivist_and_how_long_a_finished_card_waits(tmp_path, after, minutes):
    text = TOML + '[archive]\nagent = "nadia"\n' + (f'after = "{after}"\n' if after else "")
    a = read(define(tmp_path, text)).archive
    assert a is not None and (a.agent, a.after) == (
        "nadia",
        minutes,
    )  # a week when it says none, beyond master_after's week when it says so


@pytest.mark.parametrize(
    "table",
    [
        "archive = 3",
        "[archive]\nafter = '7d'",
        "[archive]\nagent = ''",
        "[archive]\nagent = 'Nadia Z'",
        "[archive]\nagent = 4",
        "[archive]\nagent = 'nadia'\nafter = 7",
        "[archive]\nagent = 'nadia'\nafter = '0m'",
        "[archive]\nagent = 'nadia'\nafter = '366d'",
        "[archive]\nagent = 'nadia'\nafter = '7 days'",
        "[archive]\nagent = 'nadia'\nprune = 'yes'",
        "[archive]\nagent = 'nadia'\nprune = 1",
        "[archive]\nagent = 'nadia'\nkeep = true",
    ],
)
def test_a_bad_archive_is_invalid_and_says_where(tmp_path, table):
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, TOML + table + "\n" if table.startswith("[") else table + "\n" + TOML))
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_INSTANCE") and "archive" in e.value.why


def test_pruning_is_opt_in_and_a_boolean(tmp_path):
    off, on = (read(define(tmp_path, TOML + f'[archive]\nagent = "nadia"\n{more}')).archive for more in ("", "prune = true\n"))
    assert off is not None and on is not None and (off.prune, on.prune) == (False, True)


def test_the_archive_is_the_engine_s_not_the_console_s(tmp_path):
    assert "archive" not in read(define(tmp_path, TOML + '[archive]\nagent = "nadia"\n')).model_dump()


def test_init_ships_no_board_for_a_board_s_id_is_emitted_by_the_ledger(tmp_path):
    """A board's id is emitted (ADR 0076): a file `init` wrote would carry an id no registry emitted, and be refused at every list."""
    made = init(tmp_path / "a", "Acme", "acme/app", debussy="0.0.0", upstream="u")
    assert not (made.instance.folder / "boards").exists() and not any(f.startswith("boards/") for f in made.files)


def test_the_groups_are_optional_and_none_by_default(tmp_path):
    assert read(define(tmp_path)).groups == ()


def test_the_groups_are_kept_as_written_in_the_file_s_order(tmp_path):
    text = TOML + '[[groups]]\nname = "Inklyne"\nboards = ["a", "b"]\n[[groups]]\nboards = ["c"]\n'
    assert read(define(tmp_path, text)).groups == (("Inklyne", ("a", "b")), ("", ("c",)))


@pytest.mark.parametrize(
    "groups",
    [
        "groups = 3",
        "groups = [1]",
        "[[groups]]\nboards = ['a']\nteam = 1",
        "[[groups]]\nname = 3\nboards = ['a']",
        "[[groups]]\nname = ' '\nboards = ['a']",
        "[[groups]]\nname = 'X'",
        "[[groups]]\nboards = 'a'",
        "[[groups]]\nboards = [1]",
        "[[groups]]\nboards = ['A b']",
        "[[groups]]\nboards = ['a', 'a']",
        "[[groups]]\nboards = ['a']\n[[groups]]\nboards = ['b', 'a']",
    ],
)
def test_bad_groups_are_invalid_and_say_where(tmp_path, groups):
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, TOML + groups + "\n" if groups.startswith("[") else groups + "\n" + TOML))
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_INSTANCE") and "groups" in e.value.why


def test_init_keeps_this_machine_s_settings_and_the_claude_login_out_of_git(tmp_path):
    folder = tmp_path / "acme"
    made = init(folder, "Acme", "acme/shop", debussy="0.1.0", upstream="https://x/y.git")
    lines = (folder / ".gitignore").read_text().splitlines()
    assert ".env.local" in lines and "/.claude-instance/" in lines and "/.vibe-instance/" in lines and ".gitignore" in made.files
    again = tmp_path / "old"
    again.mkdir()
    (again / ".gitignore").write_text("node_modules/\n.env.local\n")
    init(again, "Old", "acme/shop", debussy="0.1.0", upstream="https://x/y.git")
    kept = (again / ".gitignore").read_text().splitlines()
    assert kept.count(".env.local") == 1 and "node_modules/" in kept and "/.claude-instance/" in kept and "/.vibe-instance/" in kept


def test_a_port_comes_from_the_environment_then_the_file_then_the_default(tmp_path):
    """The one place a port is resolved (card 221): `debussy start` and the work's launcher ask it the same way."""
    from debussy.kernel.instance import port

    folder = define(tmp_path / "a", TOML + "[ports]\ngateway = 3251\n")
    inst = read(folder)
    assert port({}, "gateway", None) == (3151, "default") and port({}, "console", inst) == (3150, "default")
    assert port({}, "gateway", inst) == (3251, "debussy.toml")
    assert port({"DEBUSSY_GATEWAY_PORT": "4000"}, "gateway", inst) == (4000, "environment")
    with pytest.raises(DomainError) as e:
        port({"DEBUSSY_GATEWAY_PORT": "http"}, "gateway", inst)
    assert e.value.code == "PORT" and "DEBUSSY_GATEWAY_PORT" in e.value.why


def test_the_console_listens_on_loopback_unless_the_file_says_an_address(tmp_path):
    assert (read(define(tmp_path)).listen, read(define(tmp_path)).listen_written) == ("127.0.0.1", False)
    i = read(define(tmp_path, TOML + '[listen]\naddress = "192.168.1.20"\n'))
    assert (i.listen, i.listen_written) == ("192.168.1.20", True)
    assert "listen" not in i.model_dump()


@pytest.mark.parametrize(
    "table",
    ["listen = 3", "[listen]\nport = 1", "[listen]\naddress = 3", '[listen]\naddress = ""'],
)
def test_a_bad_listen_table_is_invalid_and_names_the_key(tmp_path, table):
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, TOML + table + "\n" if table.startswith("[") else table + "\n" + TOML))
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_INSTANCE") and "listen" in e.value.why


def test_the_door_of_the_runners_is_closed_unless_the_file_says_where_it_listens(tmp_path):
    none = read(define(tmp_path))
    assert (none.runners_listen, none.runners_port) == ("", 3152)
    i = read(define(tmp_path, TOML + '[runners]\nlisten = "192.168.1.20"\nport = 4152\n'))
    assert (i.runners_listen, i.runners_port) == ("192.168.1.20", 4152)
    assert read(define(tmp_path, TOML + '[runners]\nlisten = "10.0.0.5"\n')).runners_port == 3152
    assert "runners_listen" not in i.model_dump()


@pytest.mark.parametrize(
    "table",
    [
        "[runners]\nlisten = 3",
        '[runners]\nlisten = ""',
        "[runners]\nport = 4152",
        '[runners]\nlisten = "10.0.0.5"\nport = 0',
        "[runners]\nlistn = 1",
    ],
)
def test_a_bad_runners_table_is_invalid_and_names_the_key(tmp_path, table):
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, TOML + table + "\n"))
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_INSTANCE") and "runners" in e.value.why


def test_the_listen_address_is_read_in_the_instance_s_local_settings(tmp_path):
    folder = define(tmp_path)
    (folder / ".env.local").write_text("DEBUSSY_LISTEN_ADDRESS=10.0.0.5\n")
    assert read_local(folder) == {"DEBUSSY_LISTEN_ADDRESS": "10.0.0.5"}


class Repo:
    """A folder whose position and fetches are told by the test: what `look` and `fetch` answer, and how often each was asked."""

    def __init__(self, tmp_path):
        folder = tmp_path / "demo"
        folder.mkdir()
        (folder / "debussy.toml").write_text(TOML)
        self.folder, self.at = folder, "2026-01-01T10:00:00Z"
        self.position = Position(
            True, "7afe0e8", "main", "origin/main", behind=1, ahead=0, fetched="2026-01-01T09:00:00Z", pull="git -C /d pull --ff-only"
        )
        self.fetches, self.looks, self.works = 0, 0, True

    def look(self, folder):
        self.looks += 1
        return self.position

    def fetch(self, folder):
        self.fetches += 1
        return self.works

    def keeper(self, world, tmp_path):
        s = Settings(home=None, runtime=tmp_path / "state", instance=read(self.folder))
        return instance_module.wire(
            s,
            world.sessions,
            world.assignments,
            world.runtime_for(s),
            mark=world.ledger.mark,
            look=self.look,
            fetch=self.fetch,
            clock=lambda: self.at,
        )


@pytest.fixture
def repo(tmp_path):
    return Repo(tmp_path)


def test_the_instance_reads_its_repository_now_and_fetches_at_most_once_a_minute(world, repo, tmp_path):
    k = repo.keeper(world, tmp_path)
    assert k.repository().behind == 1 and repo.fetches == 0
    k.repository(fresh=True)
    assert repo.fetches == 1
    repo.at = shifted(repo.at, 30)
    k.repository(fresh=True)
    assert repo.fetches == 1
    repo.at = shifted(repo.at, 31)
    k.repository(fresh=True)
    assert repo.fetches == 2
    repo.position = Position(True, "9999999", "main", "origin/main")  # a pull made in a terminal shows at the next read
    v = k.repository()
    assert (v.gap, v.commit, v.state) == ("", "9999999", "tracked")


@pytest.mark.proves("343:C5")
def test_a_failed_fetch_keeps_the_last_figures_and_says_why_and_when(world, repo, tmp_path):
    k = repo.keeper(world, tmp_path)
    ok = k.repository(fresh=True)
    assert ok.failed is False and ok.checked_at == repo.at
    repo.works = False
    repo.at = shifted(repo.at, 120)
    v = k.repository(fresh=True)
    assert (v.behind, v.gap) == (1, "behind")  # the remote refs did not move: the figures stand
    assert v.failed is True and v.checked_at == repo.at and v.fetched_at == "2026-01-01T09:00:00Z"
    repo.works, repo.at = True, shifted(repo.at, 120)
    assert k.repository(fresh=True).failed is False


@pytest.mark.proves("343:C9")
@pytest.mark.parametrize(
    ("position", "state"),
    [
        (Position(), "none"),
        (Position(True, "7afe0e8", ""), "detached"),
        (Position(True, "7afe0e8", "main"), "untracked"),
        (Position(True, "7afe0e8", "main", "origin/main", gone=True, behind=2), "gone"),
    ],
)
def test_a_detached_untracked_or_gone_repository_shows_no_gap(world, repo, tmp_path, position, state):
    repo.position = position
    k = repo.keeper(world, tmp_path)
    v = k.repository(fresh=True)
    assert (v.state, v.gap) == (state, "")
    assert repo.fetches == (1 if state in ("gone",) else 0)


def test_modified_files_never_make_a_gap(world, repo, tmp_path):
    repo.position = Position(True, "7afe0e8", "main", "origin/main", modified=4)
    v = repo.keeper(world, tmp_path).repository()
    assert (v.modified, v.gap) == (4, "")


def test_without_an_instance_the_repository_is_none(world, tmp_path):
    k = world.keeper(Settings(home=None, runtime=tmp_path / "state"))
    assert k.repository(fresh=True).state == "none"


def test_a_new_instance_has_its_product_and_nothing_else_set_up(world, tmp_path):
    k = world.keeper(Settings(home=None, runtime=tmp_path / "st", instance=read(define(tmp_path, TOML + 'product = "acme/app"\n'))))
    s = k.setup()
    assert ([x.id for x in s.steps if x.done], s.next, s.count, s.open) == (["product"], "library", 1, True)


def test_the_setup_counts_the_agents_a_file_declares_the_steward_s_aside_without_reading_what_they_did(world, tmp_path):
    k = world.keeper(Settings(home=None, runtime=tmp_path / "st", instance=read(define(tmp_path, TOML + 'product = "acme/app"\n'))))
    agents = world.folder.parent / "agents"
    write_agent(agents, "instance-steward")
    write_agent(agents, "clerk", "effort = 3\n")  # it does not read
    assert next(x for x in k.setup().steps if x.id == "agents").done is False
    write_agent(agents, "scribe")
    write_agent(agents, "satie")
    step = next(x for x in k.setup().steps if x.id == "agents")
    assert (step.done, step.detail) == (True, "2")


def test_the_setup_counts_one_agent_when_two_come_from_the_steward_s_template(world, tmp_path):
    for id in ("k7m2qx", "k7m3qx"):
        write_agent(world.folder.parent / "agents", id, 'template = "instance-steward"\n')
    k = world.keeper(Settings(home=None, runtime=tmp_path / "st", instance=read(define(tmp_path, TOML + 'product = "acme/app"\n'))))
    steps = {x.id: (x.done, x.detail) for x in k.setup().steps}
    assert (steps["steward"], steps["agents"]) == (
        (False, ""),
        (True, "1"),
    )  # the word names neither: one of the two is still the steward's


def test_the_setup_reads_the_name_of_a_library_not_its_copy_and_who_plays_the_steward_not_what_it_did(world, tmp_path, monkeypatch):
    """The Home asks it at each load: no process (git says a copy's commit), nothing of the copy, nothing of the agent's page."""
    lib = tmp_path / "lib"
    (lib / "skills" / "tdd").mkdir(parents=True)
    (lib / "skills" / "tdd" / "SKILL.md").write_text("---\nname: tdd\ndescription: d\n---\n")
    committed(lib)
    skills = world.fonds(tmp_path / "rt", lambda url, here: cloned(lib, here))
    skills.add("acme/skills", DIRECTOR)
    write_agent(world.folder.parent / "agents", "instance-steward", persona='name = "Ravel"\n')
    k = world.keeper(Settings(home=None, runtime=tmp_path / "st", instance=read(define(tmp_path, TOML + 'product = "acme/app"\n'))))
    monkeypatch.setattr(instance_module.service, "DEFAULT_LIBRARY", "acme/skills")
    assert skills.sources()[0].commit
    monkeypatch.setattr(skills, "sources", lambda *_, **__: pytest.fail("the copies were read"))
    monkeypatch.setattr(world.assignments, "agent", lambda id: pytest.fail(f"the page of {id} was read"))
    k.setup()
    with touching() as touched:
        made = k.setup()
    steps = {x.id: (x.done, x.detail) for x in made.steps}
    assert (steps["library"], steps["steward"]) == ((True, "acme/skills"), (True, "instance-steward"))
    assert skills.refs() == ["acme/skills"]
    assert [t for t in touched if "Popen" in t or "/rt/" in t] == [], touched


def test_the_setup_of_debussy_running_bare_is_refused(world):
    with pytest.raises(DomainError) as e:
        world.instance.setup()
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "NO_INSTANCE")


def test_the_instance_s_own_agent_for_its_steward_and_a_born_steward_on_the_core_template_leave_the_step_to_do(world, tmp_path):
    k = world.keeper(Settings(home=None, runtime=tmp_path / "st", instance=read(define(tmp_path, TOML + 'product = "acme/app"\n'))))
    k.start("Bonjour")
    assert "steward" not in [x.id for x in k.setup().steps if x.done]


def test_a_subject_on_the_thread_setup_makes_the_proposal_done_with_its_session(world, tmp_path):
    k = world.keeper(Settings(home=None, runtime=tmp_path / "st", instance=read(define(tmp_path, TOML + 'product = "acme/app"\n'))))
    assert next(x for x in k.setup().steps if x.id == "proposal").done is False
    k._upkeep.start("Propose", subject="s", topic="Mise en route", thread="setup")
    step = next(x for x in k.setup().steps if x.id == "proposal")
    assert step.done and step.session


@pytest.mark.proves("421:C5")
def test_start_setup_opens_a_subject_on_the_thread_setup_told_the_product_and_the_seven_states(world, tmp_path):
    k = world.keeper(Settings(home=None, runtime=tmp_path / "st", instance=read(define(tmp_path, TOML + 'product = "acme/app"\n'))))
    told = k.start_setup("")
    s = world.sessions.get(told.session).session
    assert s.title == "Mise en route"
    [launch, _] = world.agent.launches[0]
    assert "acme/app" in launch.prompt and "onboard-instance" in launch.prompt
    for step in ("product", "library", "steward", "proposal", "board", "agents", "card"):
        assert f"`{step}`" in launch.prompt
    assert "debussy " not in launch.prompt.split("\n\n---\n\n", 2)[1].replace("`debussy help`", "")
    done = next(x for x in k.setup().steps if x.id == "proposal")
    assert done.done and done.session == told.session
    assert world.sessions.get(k.start_setup("Analyse-le").session).session.title == "Analyse-le"


def test_start_setup_of_debussy_running_bare_is_refused(world):
    with pytest.raises(DomainError) as e:
        world.instance.start_setup("x")
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "NO_INSTANCE")
