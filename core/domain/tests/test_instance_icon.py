"""The instance's icon as the console changes it (`Keeper.set_icon`, icon.py): written in the instance's folder and named in its
`debussy.toml`, and the favicon drawn from it (`Keeper.favicon`)."""

import base64

import pytest

from debussy.instance.icon import ICON_BYTES, kind, with_icon
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings

TOML = '# What Debussy runs for.\n[instance]\nid = "demo"\nname = "Démo"  # shown\nversion = "0.1.0"\n\n[tools]\nx = 1\n'
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"/>'


@pytest.fixture
def demo(tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text(TOML)
    return folder


def keeper(world, folder, tmp_path):
    return world.keeper(Settings(home=None, runtime=tmp_path / "state", instance=read(folder)))


@pytest.mark.parametrize(
    ("content", "suffix"),
    [
        (PNG, ".png"),
        (b"\xff\xd8\xff\xe0rest", ".jpg"),
        (b"GIF89a...", ".gif"),
        (b"RIFF\x00\x00\x00\x00WEBPVP8 ", ".webp"),
        (b"\x00\x00\x01\x00\x01\x00", ".ico"),
        (SVG, ".svg"),
        (b'\xef\xbb\xbf<?xml version="1.0"?>\n<!-- a logo -->\n<svg/>', ".svg"),
        (b"<html><svg/></html>", None),
        (b"not an image", None),
        (b"", None),
    ],
)
def test_an_image_is_known_by_its_first_bytes_not_its_name(content, suffix):
    assert kind(content) == suffix


def test_the_icon_line_is_replaced_or_added_to_the_instance_table_and_the_rest_kept():
    added = with_icon(TOML, "icon.png")
    assert added == TOML.replace('version = "0.1.0"\n', 'version = "0.1.0"\nicon = "icon.png"\n')
    assert with_icon(added, "imagery/logo.svg") == added.replace('icon = "icon.png"', 'icon = "imagery/logo.svg"')
    assert with_icon("[instance]", "i.svg") == '[instance]\nicon = "i.svg"\n'
    assert with_icon('[instance]\nid = "x"', "i.svg") == '[instance]\nid = "x"\nicon = "i.svg"\n'
    with pytest.raises(DomainError) as e:
        with_icon('instance.id = "x"\n', "i.svg")  # no table to write in
    assert e.value.kind is Kind.INVALID


def test_a_new_icon_is_written_in_the_instance_s_folder_and_named_in_its_definition(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    defined = k.set_icon(PNG)
    assert defined.icon == "icon.png" and (demo / "icon.png").read_bytes() == PNG
    assert read(demo).name == "Démo" and "# shown" in (demo / FILE).read_text()  # the rest of the file as it was
    with pytest.raises(DomainError) as e:
        k.icon()  # the running definition names none yet: a restart applies it
    assert e.value.code == "NO_ICON"
    assert "icon" in [c.field for c in k.state().changes]


def test_an_icon_of_the_kind_declared_is_written_over_it_and_served_at_once(world, demo, tmp_path):
    (demo / "imagery").mkdir()
    (demo / "imagery" / "logo.svg").write_bytes(SVG)
    (demo / FILE).write_text(with_icon(TOML, "imagery/logo.svg"))
    k = keeper(world, demo, tmp_path)
    other = SVG.replace(b"0 0 8 8", b"0 0 9 9")
    assert k.set_icon(other).icon == "imagery/logo.svg"
    assert k.icon().read_bytes() == other and not k.state().changes
    assert k.set_icon(PNG).icon == "imagery/logo.png"  # another kind: beside it, the definition then names it
    assert (demo / "imagery" / "logo.png").read_bytes() == PNG and [c.field for c in k.state().changes] == ["icon"]


@pytest.mark.parametrize(("content", "why"), [(b"plain text", "PNG"), (PNG + b"\x00" * ICON_BYTES, "Kio")])
def test_what_is_no_image_or_too_heavy_is_invalid_and_nothing_is_written(world, demo, tmp_path, content, why):
    k = keeper(world, demo, tmp_path)
    with pytest.raises(DomainError) as e:
        k.set_icon(content)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_ICON") and why in e.value.why
    assert (demo / FILE).read_text() == TOML and sorted(p.name for p in demo.iterdir()) == [FILE]


def test_no_icon_is_written_while_the_definition_does_not_read_or_outside_the_folder(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    (demo / FILE).write_text("[instance]\n")
    with pytest.raises(DomainError) as e:
        k.set_icon(PNG)
    assert e.value.kind is Kind.INVALID and not (demo / "icon.png").exists()
    (demo / FILE).write_text(with_icon(TOML, "out/logo.png"))
    (demo / "out").symlink_to(tmp_path)  # the declared icon's folder leads out of the instance's
    with pytest.raises(DomainError) as e:
        k.set_icon(PNG)
    assert e.value.code == "ICON_OUTSIDE" and not (tmp_path / "logo.png").exists()


def test_the_favicon_is_the_icon_on_a_white_tile(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    k.set_icon(SVG)
    k = keeper(world, demo, tmp_path)  # restarted: the definition names it
    svg = k.favicon()
    assert svg.startswith('<svg xmlns="http://www.w3.org/2000/svg"') and 'fill="#fff"' in svg
    assert f"data:image/svg+xml;base64,{base64.b64encode(SVG).decode()}" in svg
    (demo / "icon.svg").write_bytes(b"no longer an image")
    with pytest.raises(DomainError) as e:
        k.favicon()
    assert e.value.code == "BAD_ICON"


def test_bare_there_is_no_icon_to_set_nor_favicon(world):
    for act in (lambda: world.instance.set_icon(PNG), world.instance.favicon):
        with pytest.raises(DomainError) as e:
            act()
        assert e.value.code == "NO_INSTANCE"
