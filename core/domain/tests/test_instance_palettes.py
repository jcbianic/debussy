"""The kind `palette` of the library (ADR 0093, D3): a source offers `palettes/<word>.toml`, data only; `Keeper.palettes` lists them with their
tokens, `preview_palette` is the screen (written nowhere) and `pull_palette` copies the file as shown, with its line `[[palette]]`. Through the
interface, on a local repository that plays the source. The grammar is tried on `debussy.instance.palette`'s own words, and a guard holds
`TOKENS` and `DERIVED` to the tokens the console's reference palette (`orbite.css`) sets."""

import re
import subprocess
import tomllib
from pathlib import Path

import pytest

from debussy import git
from debussy.instance import palette
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings
from debussy.library import Upstream, parse_source

ORBITE = Path(__file__).parents[2] / "console/app/assets/css/theme/palettes/orbite.css"


def made(docked="#f8f9fe", **change):
    """The text of a valid palette; `change` replaces a token of the light mode (`_` stands for `-`)."""
    light = dict.fromkeys(palette.TOKENS, "#336699") | {"docked": docked} | {k.replace("_", "-"): v for k, v in change.items()}
    rows = lambda mode: "".join(f'{k} = "{v}"\n' for k, v in mode.items())  # noqa: E731
    return f'name = "Aurore"\n[light]\n{rows(light)}[dark]\n{rows(dict.fromkeys(palette.TOKENS, "#112233"))}'


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code, e.value.why


@pytest.mark.parametrize(
    "value", ["#fff", "#ffff", "#a1b2c3", "#a1b2c3d4", "rgb(1 2 3)", "rgb(1 2 3 / .5)", "rgba(1, 2, 3, 0.5)", "hsl(120 50% 40%)"]
)
def test_a_colour_is_hex_or_a_plain_function_of_numbers(value):
    assert palette.is_color(value)


@pytest.mark.parametrize(
    "value",
    [
        "red",
        "url(x.png)",
        "var(--sk-ink)",
        "#12",
        "#12345",
        "linear-gradient(#fff, #000)",
        "rgb(1 2)",
        "rgb(var(--a) 2 3)",
        "calc(1px)",
        5,
        "",
    ],
)
def test_anything_else_is_not_a_colour(value):
    assert not palette.is_color(value)


def test_the_tokens_are_exactly_those_the_reference_palette_sets():
    css = ORBITE.read_text()
    for head in ('html[data-palette="orbite"] {', 'html.dark[data-palette="orbite"] {'):
        block = css.split(head)[1].split("\n}")[0]
        assert set(re.findall(r"--sk-([a-z0-9-]+):", block)) == set(palette.TOKENS) | set(palette.DERIVED)
    assert not set(palette.TOKENS) & set(palette.DERIVED)


def test_a_valid_palette_gives_its_name_and_its_tokens_by_mode():
    name, light, dark = palette.parse(made())
    assert name == "Aurore" and set(light) == set(dark) == set(palette.TOKENS)
    assert light["docked"] == "#f8f9fe" and dark["ink"] == "#112233"


def test_a_composed_token_given_as_a_colour_is_kept_in_its_mode_only_and_a_palette_without_any_still_reads():
    text = made(cast="#ff48b0", glow="rgb(0 0 0 / 0)")
    _, light, dark = palette.parse(text)
    assert light["cast"] == "#ff48b0" and light["glow"] == "rgb(0 0 0 / 0)"
    assert not set(dark) & set(palette.DERIVED)
    assert set(palette.parse(made())[1]) == set(palette.TOKENS)


@pytest.mark.parametrize(
    ("text", "key", "mode"),
    [
        (made(ink="url(x.png)"), "ink", "light"),
        (made(ink="var(--sk-ground)"), "ink", "light"),
        (made(glow="0 0 9px red"), "glow", "light"),  # a composed token is given as a colour, nothing else
        (made(nonsense="#ffffff"), "nonsense", "light"),
        (made(docked="rgb(1 2 3 / .5)"), "docked", "light"),
        (made(docked="#12345680"), "docked", "light"),
        (made(float="rgb(0 0 0 / 0)"), "float", "light"),  # what floats hides what it covers
        (made(float="#12345680"), "float", "light"),
        (made().replace("[dark]\n", '[dark]\nfloat = "#00000000"\n', 1), "float", "dark"),
        (made().replace('\nink = "#112233"', "", 1), "ink", "dark"),  # a token absent
    ],
)
def test_a_value_that_is_no_colour_a_composed_token_that_is_not_one_or_a_translucent_docked_is_refused_by_key_and_mode(text, key, mode):
    kind, code, why = refusal(lambda: palette.parse(text))
    assert (kind, code) == (Kind.INVALID, "BAD_PALETTE") and key in why and f"({mode})" in why


def test_a_missing_table_an_unknown_table_and_a_text_that_is_no_toml_are_refused():
    assert refusal(lambda: palette.parse("name = 'x'"))[:2] == (Kind.INVALID, "BAD_PALETTE")
    assert refusal(lambda: palette.parse(made() + "[css]\nx = 1\n"))[:2] == (Kind.INVALID, "BAD_PALETTE")
    assert refusal(lambda: palette.parse("[[["))[:2] == (Kind.INVALID, "BAD_PALETTE")


def commit_all(root: Path) -> None:
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "palettes"], check=True)


@pytest.fixture
def remote(tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "palettes").mkdir(parents=True)
    (root / "palettes" / "aurore.toml").write_text(made())
    (root / "palettes" / "bad.toml").write_text(made(ink="url(x.png)"))
    (root / "palettes" / "aurore.css").write_text("html { color: red }")  # CSS is not offered
    (root / "palettes" / "Not A Word.toml").write_text(made())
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
    up.declare("palette", check=lambda name: name, only="Director").plug(parse_source("acme/looks"), DIRECTOR)
    keeper.folder, keeper.up, keeper.remote = folder, up, remote
    return keeper


def test_a_source_offers_its_valid_palettes_by_word_with_their_tokens_and_no_css(lab):
    (offer,) = lab.palettes()
    assert (offer.word, offer.source, offer.state, offer.name, offer.update) == ("aurore", "acme/looks", "to_pull", "Aurore", "")
    assert set(offer.light) == set(offer.dark) == set(palette.TOKENS)
    assert lab.up.offers("acme/looks")["palette"] == 2  # the file that does not read is counted: its preview says why


def test_the_preview_writes_nothing_and_a_bad_palette_is_refused_naming_its_key(lab):
    shown = lab.preview_palette("aurore", "acme/looks")
    assert len(shown.version) == 7 and shown.state == "to_pull"
    assert not (lab.folder / "palettes").exists() and "[[palette]]" not in (lab.folder / "library.toml").read_text()
    kind, code, why = refusal(lambda: lab.preview_palette("bad", "acme/looks"))
    assert (kind, code) == (Kind.INVALID, "BAD_PALETTE") and "ink (light)" in why
    assert refusal(lambda: lab.preview_palette("aurore", "acme/other"))[:2] == (Kind.NOT_FOUND, "NO_SOURCE")
    assert refusal(lambda: lab.preview_palette("aurore.css", "acme/looks"))[:2] == (Kind.NOT_FOUND, "NO_PALETTE")
    assert refusal(lambda: lab.preview_palette("nope", "acme/looks"))[:2] == (Kind.NOT_FOUND, "NO_PALETTE")


def test_a_pull_copies_the_file_byte_for_byte_with_its_line_and_the_whole_commit(lab):
    shown = lab.preview_palette("aurore", "acme/looks")
    done = lab.pull_palette("aurore", "acme/looks", shown.version)
    assert (done.word, done.state) == ("aurore", "pulled")
    assert (lab.folder / "palettes" / "aurore.toml").read_bytes() == (lab.remote / "palettes" / "aurore.toml").read_bytes()
    assert not list((lab.folder / "palettes").glob("*.css"))
    (line,) = tomllib.loads((lab.folder / "library.toml").read_text())["palette"]
    assert (line["name"], line["source"], line["path"]) == ("aurore", "acme/looks", "palettes/aurore.toml")
    assert len(line["version"]) == 40 and line["version"].startswith(shown.version)
    (listed,) = lab.palettes()
    assert (listed.state, listed.update, listed.problem) == ("pulled", "", "") and set(listed.dark) == set(palette.TOKENS)


def test_a_pull_is_refused_for_a_session_a_moved_source_and_a_palette_already_there(lab):
    assert refusal(lambda: lab.pull_palette("aurore", "acme/looks", caller=Caller("session", "s1")))[:2] == (Kind.REFUSED, "DIRECTOR")
    assert refusal(lambda: lab.pull_palette("aurore", "acme/looks", "0000000"))[:2] == (Kind.REFUSED, "MOVED")
    assert refusal(lambda: lab.pull_palette("bad", "acme/looks"))[:2] == (Kind.INVALID, "BAD_PALETTE")
    assert not (lab.folder / "palettes").exists()
    lab.pull_palette("aurore", "acme/looks")
    assert refusal(lambda: lab.pull_palette("aurore", "acme/looks"))[:2] == (Kind.REFUSED, "EXISTS")


def test_a_pulled_palette_says_its_update_only_when_its_file_moved_in_the_source(lab):
    lab.pull_palette("aurore", "acme/looks")
    (lab.remote / "palettes" / "bad.toml").write_text(made(ink="#000000"))
    commit_all(lab.remote)
    lab.up.declare("palette", check=lambda name: name, only="Director").refresh("acme/looks", DIRECTOR)
    assert [p.update for p in lab.palettes() if p.word == "aurore"] == [""]  # another file moved, not this one
    (lab.remote / "palettes" / "aurore.toml").write_text(made(ink="#010101"))
    commit_all(lab.remote)
    lab.up.declare("palette", check=lambda name: name, only="Director").refresh("acme/looks", DIRECTOR)
    (moved,) = [p for p in lab.palettes() if p.word == "aurore"]
    assert len(moved.update) == 7 and moved.light["ink"] == "#336699"  # what the instance has stays as it is


def test_a_palette_file_that_no_longer_reads_is_listed_with_its_problem(lab):
    lab.pull_palette("aurore", "acme/looks")
    (lab.folder / "palettes" / "aurore.toml").write_text("[light]\n")
    (listed,) = lab.palettes()
    assert listed.state == "pulled" and listed.problem
    assert listed.light == {}
