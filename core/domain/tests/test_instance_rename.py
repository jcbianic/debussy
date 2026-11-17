"""The instance's name as `debussy instance rename` changes it (`Keeper.set_name`, rename.py): written in `debussy.toml`, the id and the
rest of the file kept."""

import pytest

from debussy.instance.rename import with_name
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings

TOML = '# What Debussy runs for.\n[instance]\nid = "demo"\nname = "Démo"  # shown\nversion = "0.1.0"\n\n[tools]\nname = "other"\n'


@pytest.fixture
def demo(tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text(TOML)
    return folder


def keeper(world, folder, tmp_path):
    return world.keeper(Settings(home=None, runtime=tmp_path / "state", instance=read(folder)))


def test_the_name_line_is_given_its_new_value_and_the_rest_kept():
    assert with_name(TOML, 'Le "Démo"') == TOML.replace('"Démo"', '"Le \\"Démo\\""')  # the comment, the other table, kept
    assert with_name("[instance]\nname = 'x'\n", "y") == '[instance]\nname = "y"\n'
    for text in ('instance.id = "x"\n', '[instance]\nid = "x"\n[tools]\nname = "t"\n'):  # no table, or no name in it
        with pytest.raises(DomainError) as e:
            with_name(text, "y")
        assert e.value.kind is Kind.INVALID


def test_a_new_name_is_written_and_the_id_stays(world, demo, tmp_path):
    defined = keeper(world, demo, tmp_path).set_name("  Conservatoire  ")
    assert (defined.id, defined.name) == ("demo", "Conservatoire")
    assert read(demo).name == "Conservatoire" and "# shown" in (demo / FILE).read_text()


@pytest.mark.parametrize(("name", "kind"), [("", Kind.INVALID), ("  ", Kind.INVALID), ("a\nb", Kind.INVALID), ("Démo", Kind.REFUSED)])
def test_an_empty_or_the_same_name_is_refused_and_the_file_left_as_it_was(world, demo, tmp_path, name, kind):
    with pytest.raises(DomainError) as e:
        keeper(world, demo, tmp_path).set_name(name)
    assert e.value.kind is kind
    assert (demo / FILE).read_text() == TOML
