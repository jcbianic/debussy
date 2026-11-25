"""The one lock on library.toml (card 127): a write changes the lines it finds now, never a list read earlier."""

from __future__ import annotations

import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from debussy.library import Line, Upstream


def _up(tmp: Path) -> Upstream:
    return Upstream(tmp / "library.toml", tmp / "runtime")


def _open(up: Upstream, kind: str):
    return up.declare(kind, check=lambda n: n, only="Directeur")


def _line(name: str) -> Line:
    return Line(name, "o/r", f"x/{name}", "a" * 40)


def test_an_avatar_pulled_during_a_skill_download_leaves_both_lines(tmp_path: Path) -> None:
    up = _up(tmp_path)
    skills, avatars = _open(up, "skill"), _open(up, "avatar")
    seen = skills.lines()  # what the skill pull read before its slow download
    avatars.edit(lambda refs, lines: (refs, [*lines, _line("moon.png")]))  # the avatar lands meanwhile
    skills.edit(lambda refs, lines: (refs, [*lines, _line("tdd")]))  # the skill's change, applied to what is there now
    assert seen == []
    assert [p.name for p in skills.lines()] == ["tdd"]
    assert [p.name for p in avatars.lines()] == ["moon.png"]


def test_a_persona_table_is_read_and_written_and_the_others_keep_their_order_and_bytes(tmp_path: Path) -> None:
    up = _up(tmp_path)
    palette = '[[palette]]\nname = "dusk"\nsource = "o/r"\npath = "palettes/dusk.toml"\nversion = "' + "b" * 40 + '"\n'
    avatar = '[[avatar]]\nname = "moon.png"\nsource = "o/r"\npath = "x/moon.png"\nversion = "' + "a" * 40 + '"\n'
    (tmp_path / "library.toml").write_text(f'[[source]]\nsource = "o/r"\n\n{avatar}\n{palette}')
    before = (tmp_path / "library.toml").read_text()
    personas = _open(up, "persona")
    personas.edit(lambda refs, lines: (refs, [*lines, _line("farrenc")]))
    text = (tmp_path / "library.toml").read_text()
    assert [p.name for p in personas.lines()] == ["farrenc"]
    assert avatar in text and palette in text
    _open(up, "skill").edit(lambda refs, lines: (refs, [*lines, _line("tdd")]))  # the others follow it, in the order of the kinds
    text = (tmp_path / "library.toml").read_text()
    assert (
        text.index("[[skill]]") < text.index("[[avatar]]") < text.index("[[palette]]") < text.index("[[persona]]")
    )  # a new kind goes last
    _open(up, "skill").edit(lambda refs, lines: (refs, []))
    personas.edit(lambda refs, lines: (refs, []))
    assert (tmp_path / "library.toml").read_text().strip() == before.strip()


def test_a_table_no_kind_names_survives_a_write(tmp_path: Path) -> None:
    up = _up(tmp_path)
    (tmp_path / "library.toml").write_text('[[futur]]\nname = "x"\nrang = 3\n\n[[source]]\nsource = "o/r"\n')
    _open(up, "skill").edit(lambda refs, lines: (refs, [*lines, _line("tdd")]))
    text = (tmp_path / "library.toml").read_text()
    assert '[[futur]]\nname = "x"\nrang = 3' in text
    assert [p.name for p in _open(up, "skill").lines()] == ["tdd"]
    assert _open(up, "skill").refs() == ["o/r"]


def test_the_lockfile_is_written_in_one_place() -> None:
    root = Path(__file__).resolve().parents[1] / "debussy"
    writers = sorted(
        str(f.relative_to(root)) for f in root.rglob("*.py") if "lockfile.write(" in f.read_text() or "library.write(" in f.read_text()
    )
    assert writers == ["library/service.py"]


@pytest.mark.slow
def test_two_processes_pulling_at_once_lose_no_line(tmp_path: Path) -> None:
    script = textwrap.dedent(
        """
        import sys
        from pathlib import Path
        from debussy.library import Line, Upstream
        tmp, kind, i = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
        up = Upstream(tmp / "library.toml", tmp / "runtime")
        d = up.declare(kind, check=lambda n: n, only="x")
        d.edit(lambda refs, lines: (refs, [*lines, Line(f"{kind}{i}", "o/r", "p", "a" * 40)]))
        """
    )
    for i in range(20):
        procs = [subprocess.Popen([sys.executable, "-I", "-c", script, str(tmp_path), k, str(i)]) for k in ("skill", "avatar")]
        assert [p.wait() for p in procs] == [0, 0]
        up = _up(tmp_path)
        assert len(_open(up, "skill").lines()) == i + 1
        assert len(_open(up, "avatar").lines()) == i + 1


def test_a_kind_declared_by_a_test_is_counted_among_a_source_s_offers(tmp_path: Path) -> None:
    up = _up(tmp_path)
    widget = up.declare(
        "widget", check=lambda n: n, only="Directeur", offered=lambda r: list((r / "widgets").glob("*.toml")), looks_for="widget (widgets/)"
    )
    (widget.copy("o/r") / "widgets").mkdir(parents=True)
    assert up.offers("o/r") == {"widget": 0}
    for n in ("a", "b"):
        (widget.copy("o/r") / "widgets" / f"{n}.toml").write_text("")
    assert up.offers("o/r") == {"widget": 2}
