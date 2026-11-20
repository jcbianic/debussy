"""brand: the moon `debussy start` opens on, on a terminal, and the drawings it reads (the console's too, one format for both)."""

import io
from pathlib import Path

import pytest

from debussy_cli import brand, stack

ASSETS = Path(__file__).parents[2] / "console" / "app" / "assets" / "brand"
WORD = "debussy"


def images(path: Path) -> dict[str, list[str]]:
    """A drawing file is a run of images: a line `@<name>`, then its rows."""
    out: dict[str, list[str]] = {}
    for line in path.read_text(encoding="ascii").split("\n")[:-1]:
        if line.startswith("@"):
            rows = out.setdefault(line[1:], [])
        else:
            rows.append(line)
    return out


class Tty(io.StringIO):
    def isatty(self) -> bool:
        return True


@pytest.fixture
def shown(monkeypatch):
    """What `banner()` writes at `cols` columns on a terminal (`tty=False`: stdout redirected, the way `| cat` does)."""

    def show(cols: int = 80, *, tty: bool = True) -> str:
        out = Tty() if tty else io.StringIO()
        monkeypatch.setattr("sys.stdout", out)
        monkeypatch.setenv("COLUMNS", str(cols))
        brand.banner()
        return out.getvalue()

    return show


# ---- the drawings


def test_the_terminal_drawing_is_one_still_of_fifteen_rows_in_ascii_within_72_columns():
    path = ASSETS / "clair-de-lune.72.txt"
    assert all(b == 10 or 0x20 <= b <= 0x7E for b in path.read_bytes())
    still = images(path)
    assert list(still) == ["still"]
    assert len(still["still"]) == 15
    assert max(map(len, still["still"])) <= 72
    assert all(row == row.rstrip() for row in still["still"])


def test_the_console_drawing_is_a_sky_of_19_rows_and_a_lake_of_9_in_ascii_within_100_columns():
    path = ASSETS / "clair-de-lune.100.txt"
    assert all(b == 10 or 0x20 <= b <= 0x7E for b in path.read_bytes())
    pictures = images(path)
    sky = ["stars", "moon", "earth", "veil"]
    lake = ["horizon", "water", *(f"rise.{n}" for n in range(9)), *(f"sway.{k}" for k in range(8))]
    assert list(pictures) == sky + lake
    assert {n: len(r) for n, r in pictures.items()} == {**dict.fromkeys(sky, 19), **dict.fromkeys(lake, 9)}
    assert max(len(row) for rows in pictures.values() for row in rows) <= 100
    assert all(row == row.rstrip() for rows in pictures.values() for row in rows)


def test_the_eight_sway_frames_all_differ():
    pictures = images(ASSETS / "clair-de-lune.100.txt")
    assert len({"\n".join(pictures[f"sway.{k}"]) for k in range(8)}) == 8


# ---- the banner


def test_stdout_redirected_writes_nothing(shown):
    assert shown(80, tty=False) == ""


def test_at_80_columns_the_still_shifted_by_4_then_the_word_centred(shown):
    lines = shown(80).split("\n")[:-1]
    still = images(ASSETS / "clair-de-lune.72.txt")["still"]
    assert len(lines) == 16
    assert max(map(len, lines)) <= 80
    assert lines[:15] == [" " * 4 + row if row else "" for row in still]
    assert lines[15] == " " * (4 + 33) + WORD


@pytest.mark.parametrize(("cols", "offset"), [(72, 0), (76, 2), (200, 4)])
def test_from_72_columns_the_drawing_is_centred_in_at_most_80(shown, cols, offset):
    lines = shown(cols).split("\n")[:-1]
    assert len(lines) == 16
    assert lines[15] == " " * (offset + 33) + WORD


def test_under_72_columns_the_word_alone(shown):
    assert shown(71) == WORD + "\n"


@pytest.mark.parametrize("env", [{"NO_COLOR": "1"}, {"TERM": "dumb"}])
def test_no_color_and_a_dumb_terminal_change_nothing_and_no_escape_is_written(shown, monkeypatch, env):
    plain = shown(80)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    assert shown(80) == plain
    assert "\x1b" not in plain


def test_without_the_drawing_folder_the_word_alone(shown, monkeypatch, tmp_path):
    monkeypatch.setattr(stack, "SHIPPED", tmp_path / "none")
    monkeypatch.setattr(brand, "CHECKOUT", tmp_path / "none")
    assert shown(80) == WORD + "\n"


def test_an_unreadable_drawing_gives_the_word_alone(shown, monkeypatch, tmp_path):
    (tmp_path / "app/assets/brand").mkdir(parents=True)
    (tmp_path / "app/assets/brand/clair-de-lune.72.txt").write_bytes(b"@still\n\xff\xfe\n")
    monkeypatch.setattr(stack, "SHIPPED", tmp_path)
    monkeypatch.setattr(brand, "CHECKOUT", tmp_path)
    assert shown(80) == WORD + "\n"


def test_the_shipped_folder_comes_before_the_checkout(shown, monkeypatch, tmp_path):
    (tmp_path / "app/assets/brand").mkdir(parents=True)
    (tmp_path / "app/assets/brand/clair-de-lune.72.txt").write_text("@still\nmoon\n")
    monkeypatch.setattr(stack, "SHIPPED", tmp_path)
    assert shown(80).split("\n")[0] == "    moon"
