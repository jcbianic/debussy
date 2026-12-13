"""The kind `style` of the library (ADR 0093, D12): a source offers `styles/<word>.toml`, a `base` among the console's styles and typed,
bounded values, no CSS; `Keeper.styles` lists them, `preview_style` is the screen (written nowhere) and `pull_style` copies the file as
shown, with its line `[[style]]`. Through the interface, on a local repository that plays the source. Guards hold `FONTS` and `BASES` to
the console's text (`nuxt.config.ts`, `appearance.ts`)."""

import re
import subprocess
import tomllib
from pathlib import Path

import pytest

from debussy import git
from debussy.instance import style
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings
from debussy.library import Upstream, parse_source

CONSOLE = Path(__file__).parents[2] / "console"
VALID = """name = "Atelier"
base = "orbite"
font-ui = "Archivo"
font-display = "Newsreader"
radius = 4
panel-radius = 12
title-size = 22
title-weight = 600
title-case = "uppercase"
density = 1.1
elevation = "flat"
glass = false
texture = "grain"
texture-size = 16
title-tracking = -0.01
label-tracking = 0.16
font-label = "mono"
stroke = 2
round = 6
"""


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code, e.value.why


def test_the_fonts_are_the_families_the_console_declares_and_the_bases_its_styles():
    nuxt = (CONSOLE / "nuxt.config.ts").read_text()
    families = nuxt.split("families: [")[1].split("\n    ],")[0]
    # the reading face (`--sk-font-read`) is global, the console's own: no style names it
    assert set(style.FONTS) == set(re.findall(r'\{ name: "([^"]+)"', families)) - {"Source Serif 4"}
    styles = (CONSOLE / "app/utils/appearance.ts").read_text().split("export const STYLES = [")[1].split("] as const")[0]
    assert tuple(re.findall(r'\{ id: "([a-z-]+)"', styles)) == style.BASES


def test_every_key_of_the_grammar_is_read_by_the_console():
    head = (CONSOLE / "app/utils/appearance.ts").read_text().split("function styleVars(")[1].split("\n}\n")[0]
    assert [k for k in style.KEYS if f"values.{k}" not in head and f'values["{k}"]' not in head] == []


def test_a_valid_style_gives_its_name_its_base_and_its_values_typed():
    name, base, values = style.parse(VALID)
    assert (name, base) == ("Atelier", "orbite")
    assert values["radius"] == 4 and values["density"] == 1.1 and values["glass"] is False and values["font-ui"] == "Archivo"
    assert set(values) == set(style.KEYS)
    assert style.parse('base = "orbite"\ndensity = 1\n') == ("", "orbite", {"density": 1})  # an integer is a density


@pytest.mark.parametrize(
    ("row", "key"),
    [
        ('radius = "4px; background: url(x)"', "radius"),
        ("radius = 99", "radius"),
        ("radius = -1", "radius"),
        ("radius = true", "radius"),  # a boolean is no integer, whatever Python says
        ("radius = 4.5", "radius"),
        ('font-ui = "Comic; }"', "font-ui"),
        ('font-display = "Archivo, url(x)"', "font-display"),
        ('texture = "url(x)"', "texture"),
        ("stroke = 4", "stroke"),
        ("round = 100", "round"),
        ("title-tracking = 0.2", "title-tracking"),
        ("label-tracking = -0.1", "label-tracking"),
        ('font-label = "Rubik"', "font-label"),
        ('texture = "stars"', "texture"),
        ('elevation = "3px"', "elevation"),
        ('css = "html { background: red }"', "css"),
        ("panel-radius = 33", "panel-radius"),
        ("title-size = 13", "title-size"),
        ("title-weight = 650", "title-weight"),
        ("title-weight = 900", "title-weight"),
        ('title-case = "lowercase"', "title-case"),
        ("density = 1.5", "density"),
        ("density = nan", "density"),
        ("density = inf", "density"),
        ('density = "1.1"', "density"),
        ('elevation = "0 0 9px red"', "elevation"),
        ('glass = "yes"', "glass"),
        ("texture-size = 65", "texture-size"),
        ("texture-size = {}", "texture-size"),
        ("name = 4", "name"),
    ],
)
def test_a_value_out_of_its_type_its_bounds_or_its_list_and_an_unknown_key_are_refused_naming_the_key(row, key):
    kind, code, why = refusal(lambda: style.parse(f'base = "orbite"\n{row}\n'))
    assert (kind, code) == (Kind.INVALID, "BAD_STYLE") and why.startswith(f"{key} ")


LANTERNE = """name = "Lanterne 8 bits"
base = "orbite"
radius = 0
panel-radius = 0
title-size = 24
title-weight = 700
title-case = "uppercase"
font-ui = "JetBrains Mono"
font-display = "JetBrains Mono"
elevation = "hard"
texture = "grid"
texture-size = 8
glass = false
title-tracking = 0.01
label-tracking = 0.16
font-label = "mono"
stroke = 1
round = 0
"""


def test_the_pixel_style_of_lanterne_8_bits_is_expressible_as_it_is(tmp_path):
    """Card 176: on the base `orbite`, the keys give square panels and pills, one-pixel strokes, mono labels and capital titles, and a hard
    shadow offset by 4 px, with no key the grammar lacks."""
    name, base, values = style.parse(LANTERNE)
    assert (name, base) == ("Lanterne 8 bits", "orbite")
    assert (values["elevation"], values["title-case"], values["font-display"]) == ("hard", "uppercase", "JetBrains Mono")
    assert (values["round"], values["stroke"], values["font-label"]) == (0, 1, "mono")


def test_a_base_the_console_no_longer_ships_is_refused():
    kind, code, why = refusal(lambda: style.parse('base = "estampe"\n'))
    assert (kind, code) == (Kind.INVALID, "BAD_STYLE") and why.startswith("base ")


@pytest.mark.parametrize("text", ['base = "autre"', "radius = 4", "base = 4", "[base]\nx = 1", "[[[", 'base = "orbite"\n[css]\nhtml = "x"'])
def test_a_base_missing_or_unknown_a_table_and_a_text_that_is_no_toml_are_refused(text):
    assert refusal(lambda: style.parse(text))[:2] == (Kind.INVALID, "BAD_STYLE")


def test_the_base_is_named_when_it_is_refused():
    assert refusal(lambda: style.parse('base = "autre"'))[2].startswith("base ")


def commit_all(root: Path) -> None:
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "styles"], check=True)


@pytest.fixture
def remote(tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "styles").mkdir(parents=True)
    (root / "styles" / "atelier.toml").write_text(VALID)
    (root / "styles" / "hostile.toml").write_text('base = "orbite"\nradius = "4px; background: url(x)"\n')
    (root / "styles" / "atelier.css").write_text("html { color: red }")  # CSS is not offered
    commit_all(root)
    return root


@pytest.fixture
def lab(world, tmp_path, remote):
    """The keeper of an instance over an upstream that plays `acme/looks` with the local repository."""
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text('[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n')
    up = Upstream(folder / "library.toml", tmp_path / "rt", fetch=lambda url, here: git.clone(f"file://{remote}", here))
    keeper = world.keeper(Settings(home=None, runtime=tmp_path / "state", instance=read(folder)), upstream=up)
    up.declare("style", check=lambda name: name, only="Director").plug(parse_source("acme/looks"), DIRECTOR)
    keeper.folder, keeper.up, keeper.remote = folder, up, remote
    return keeper


def test_a_source_offers_its_valid_styles_by_word_and_counts_them(lab):
    (offer,) = lab.styles()
    assert (offer.word, offer.source, offer.state, offer.name, offer.base) == ("atelier", "acme/looks", "to_pull", "Atelier", "orbite")
    assert offer.values["title-weight"] == 600
    assert lab.up.offers("acme/looks")["style"] == 2  # the file that does not read is counted: its preview says why


def test_the_preview_writes_nothing_and_a_hostile_style_is_refused_naming_its_key(lab):
    shown = lab.preview_style("atelier", "acme/looks")
    assert len(shown.version) == 7 and shown.state == "to_pull"
    assert not (lab.folder / "styles").exists()
    kind, code, why = refusal(lambda: lab.preview_style("hostile", "acme/looks"))
    assert (kind, code) == (Kind.INVALID, "BAD_STYLE") and why.startswith("radius ")
    assert refusal(lambda: lab.preview_style("atelier", "acme/other"))[:2] == (Kind.NOT_FOUND, "NO_SOURCE")
    assert refusal(lambda: lab.preview_style("atelier.css", "acme/looks"))[:2] == (Kind.NOT_FOUND, "NO_STYLE")
    assert refusal(lambda: lab.preview_style("../palettes/x", "acme/looks"))[:2] == (Kind.NOT_FOUND, "NO_STYLE")


def test_a_pull_copies_the_file_byte_for_byte_with_its_line_and_the_whole_commit(lab):
    shown = lab.preview_style("atelier", "acme/looks")
    done = lab.pull_style("atelier", "acme/looks", shown.version)
    assert (done.word, done.state) == ("atelier", "pulled")
    assert (lab.folder / "styles" / "atelier.toml").read_bytes() == (lab.remote / "styles" / "atelier.toml").read_bytes()
    (line,) = tomllib.loads((lab.folder / "library.toml").read_text())["style"]
    assert (line["name"], line["source"], line["path"]) == ("atelier", "acme/looks", "styles/atelier.toml")
    assert len(line["version"]) == 40 and line["version"].startswith(shown.version)
    (listed,) = lab.styles()
    assert (listed.state, listed.update, listed.problem, listed.base) == ("pulled", "", "", "orbite")


def test_a_pull_is_refused_for_a_session_a_moved_source_a_hostile_file_and_a_style_already_there(lab):
    assert refusal(lambda: lab.pull_style("atelier", "acme/looks", caller=Caller("session", "s1")))[:2] == (Kind.REFUSED, "DIRECTOR")
    assert refusal(lambda: lab.pull_style("atelier", "acme/looks", "0000000"))[:2] == (Kind.REFUSED, "MOVED")
    assert refusal(lambda: lab.pull_style("hostile", "acme/looks"))[:2] == (Kind.INVALID, "BAD_STYLE")
    assert not (lab.folder / "styles").exists() and "[[style]]" not in (lab.folder / "library.toml").read_text()
    lab.pull_style("atelier", "acme/looks")
    assert refusal(lambda: lab.pull_style("atelier", "acme/looks"))[:2] == (Kind.REFUSED, "EXISTS")


def test_a_pulled_style_says_its_update_when_its_file_moved_and_its_problem_when_it_no_longer_reads(lab):
    lab.pull_style("atelier", "acme/looks")
    (lab.remote / "styles" / "atelier.toml").write_text(VALID.replace("radius = 4", "radius = 6"))
    commit_all(lab.remote)
    lab.up.declare("style", check=lambda name: name, only="Director").refresh("acme/looks", DIRECTOR)
    (moved,) = [s for s in lab.styles() if s.word == "atelier"]
    assert len(moved.update) == 7 and moved.values["radius"] == 4  # what the instance has stays as it is
    (lab.folder / "styles" / "atelier.toml").write_text('base = "orbite"\ncss = "x"\n')
    (broken,) = [s for s in lab.styles() if s.word == "atelier"]
    assert broken.state == "pulled" and broken.problem.startswith("css ") and broken.values == {}


def test_a_palette_and_a_style_of_the_same_source_keep_their_own_lines(lab, remote):
    (remote / "palettes").mkdir()
    (remote / "palettes" / "atelier.toml").write_text("[light]\n")  # not a palette: it does not stop a style of the same word
    commit_all(remote)
    lab.up.declare("style", check=lambda name: name, only="Director").refresh("acme/looks", DIRECTOR)
    lab.pull_style("atelier", "acme/looks")
    assert lab.palettes() == [] and [s.word for s in lab.styles()] == ["atelier"]
    assert "[[palette]]" not in (lab.folder / "library.toml").read_text()
