"""The one lock on library.toml (card 127): a write changes the lines it finds now, never a list read earlier."""

from __future__ import annotations

import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind, not_found
from debussy.library import Line, Offer, Upstream
from debussy.library.service import parse_source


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
        "widget",
        check=lambda n: n,
        only="Directeur",
        offered=lambda r: {f.name: f for f in (r / "widgets").glob("*.toml")},
        looks_for="widget (widgets/)",
    )
    (widget.copy("o/r") / "widgets").mkdir(parents=True)
    assert up.offers("o/r") == {"widget": 0}
    for n in ("a", "b"):
        (widget.copy("o/r") / "widgets" / f"{n}.toml").write_text("")
    assert up.offers("o/r") == {"widget": 2}


def _widgets(up: Upstream, refs: dict[str, list[str]]):
    """A kind `widget` whose keys are `<sub>/<file>`, with the sources plugged in order and the files they hold."""
    kind = up.declare(
        "widget", check=lambda n: n, only="Directeur", offered=lambda r: {f.relative_to(r).as_posix(): f for f in sorted(r.rglob("*.toml"))}
    )
    kind.writable().write_text("".join(f'[[source]]\nsource = "{ref}"\n' for ref in refs))
    for ref, files in refs.items():
        for f in files:
            (kind.copy(ref) / f).parent.mkdir(parents=True, exist_ok=True)
            (kind.copy(ref) / f).write_text(ref)
    return kind


def test_what_the_sources_offer_is_read_in_their_order_and_a_source_with_no_copy_offers_nothing(tmp_path: Path) -> None:
    kind = _widgets(_up(tmp_path), {"o/a": ["a/x.toml", "y.toml"], "o/none": [], "o/b": ["x.toml"]})
    got = kind.offered()
    assert [(o.name, o.source, o.path) for o in got] == [
        ("x.toml", "o/a", "a/x.toml"),
        ("y.toml", "o/a", "y.toml"),
        ("x.toml", "o/b", "x.toml"),
    ]
    assert all(isinstance(o, Offer) and o.file == kind.copy(o.source) / o.path for o in got)


def test_first_drops_a_name_an_earlier_source_offered_by_its_last_segment_and_keeps_a_source_whole(tmp_path: Path) -> None:
    kind = _widgets(_up(tmp_path), {"o/a": ["a/x.toml", "b/x.toml"], "o/b": ["x.toml", "z.toml"]})
    assert [(o.source, o.path) for o in kind.offered(first=True)] == [
        ("o/a", "a/x.toml"),
        ("o/a", "b/x.toml"),
        ("o/b", "z.toml"),
    ]


def test_a_source_alone_is_read_and_an_unplugged_one_is_not_found(tmp_path: Path) -> None:
    kind = _widgets(_up(tmp_path), {"o/a": ["x.toml"], "o/b": ["y.toml"]})
    assert [o.name for o in kind.offered(source="o/b")] == ["y.toml"]
    with pytest.raises(DomainError) as e:
        kind.offered(source="o/c")
    assert e.value.code == "NO_SOURCE"


def _git(where: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(where), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _pulled(tmp: Path):
    """A kind `persona` (the files of `x/`, 8 bytes at most) with one line pulled at the first commit of a source whose copy then moves on."""
    up = _up(tmp)
    kind = up.declare(
        "persona", check=lambda n: n, only="Directeur", offered=lambda r: {f.name: f for f in sorted((r / "x").iterdir())}, limit=8
    )
    copy = kind.copy("o/r")
    copy.mkdir(parents=True)
    _git(copy, "init", "-q")
    (copy / "x").mkdir()
    (copy / "x" / "a").write_text("1")
    _git(copy, "add", ".")
    _git(copy, "commit", "-qm", "one")
    first = _git(copy, "rev-parse", "HEAD")
    kind.writable().write_text(f'[[source]]\nsource = "o/r"\n[[persona]]\nname = "a"\nsource = "o/r"\npath = "x/a"\nversion = "{first}"\n')
    return kind, copy


def _refusal(act) -> tuple[Kind, str]:
    with pytest.raises(DomainError) as e:
        act()
    return e.value.kind, e.value.code


def test_renew_refuses_a_session_an_unknown_name_and_a_line_nothing_moved_under(tmp_path: Path) -> None:
    kind, _ = _pulled(tmp_path)
    director, session = Caller("director"), Caller("session", "s")
    assert _refusal(lambda: kind.renew("a", session)) == (Kind.REFUSED, "DIRECTOR")
    assert _refusal(lambda: kind.renew("b", director)) == (Kind.NOT_FOUND, "NO_PERSONA")
    assert _refusal(lambda: kind.renew("a", director)) == (Kind.REFUSED, "CURRENT")


def test_renew_places_the_line_at_the_version_held_and_the_signal_goes_out(tmp_path: Path) -> None:
    kind, copy = _pulled(tmp_path)
    director = Caller("director")
    (copy / "x" / "a").write_text("2")
    _git(copy, "commit", "-qam", "two")
    assert kind.renew("a", director).version == _git(copy, "rev-parse", "HEAD")
    assert [p.version for p in kind.lines()] == [_git(copy, "rev-parse", "HEAD")]
    assert _refusal(lambda: kind.renew("a", director)) == (Kind.REFUSED, "CURRENT")


def test_renew_hands_the_source_s_file_to_write_before_the_line_moves(tmp_path: Path) -> None:
    kind, copy = _pulled(tmp_path)
    first = kind.lines()[0].version
    (copy / "x" / "a").write_text("2")
    _git(copy, "commit", "-qam", "two")
    head = _git(copy, "rev-parse", "HEAD")
    seen: list[tuple[str, bytes, str]] = []
    kind.renew("a", Caller("director"), lambda line, data: seen.append((line.version, data, kind.lines()[0].version)))
    assert seen == [(head, b"2", first)]  # the file as the source holds it, the lockfile not yet moved
    assert [p.version for p in kind.lines()] == [head]


def test_renew_without_an_instance_is_refused(tmp_path: Path) -> None:
    kind = Upstream(None, tmp_path / "runtime").declare("persona", check=lambda n: n, only="Directeur")
    assert _refusal(lambda: kind.renew("a", Caller("director"))) == (Kind.REFUSED, "NO_INSTANCE")


def test_take_finds_an_offer_reads_it_at_the_copy_s_version_and_record_adds_its_line(tmp_path: Path) -> None:
    kind, copy = _pulled(tmp_path)
    (copy / "x" / "b").write_text("new")
    _git(copy, "add", ".")
    _git(copy, "commit", "-qm", "two")
    head = _git(copy, "rev-parse", "HEAD")
    (copy / "x" / "a").write_text("not committed")  # the copy is read at its version, not as its folder stands

    def missing(has: list[str]) -> DomainError:
        return not_found("NO_WIDGET", ",".join(has))

    offer, version, data = kind.take("a", "o/r", missing)
    assert (offer.path, version, data) == ("x/a", head, b"1") and offer.pulled == kind.lines()[0]
    offer, version, data = kind.take("b", None, missing)  # no source named: the first plugged that offers it
    assert (offer.source, offer.pulled, data) == ("o/r", None, b"new")
    kind.record(Line("b", offer.source, offer.path, version))
    assert [(p.name, p.path, p.version) for p in kind.lines()][1] == ("b", "x/b", head)
    assert kind.take("b", "o/r", missing)[0].pulled == kind.lines()[1]
    with pytest.raises(DomainError) as e:
        kind.take("c", "o/r", missing)
    assert (e.value.code, e.value.why) == ("NO_WIDGET", "a,b")  # the kind's own refusal, given what is offered
    assert _refusal(lambda: kind.take("a", "o/z", missing)) == (Kind.NOT_FOUND, "NO_SOURCE")
    assert _refusal(lambda: kind.take("a", "", missing)) == (Kind.INVALID, "BAD_SOURCE")  # an empty source is none, not the first


def test_read_is_bounded_by_the_kind_s_limit_and_says_a_copy_that_cannot_answer(tmp_path: Path) -> None:
    kind, copy = _pulled(tmp_path)
    assert kind.read(kind.lines()[0]) == (_git(copy, "rev-parse", "HEAD"), b"1")  # a line is read as an offer is
    (copy / "x" / "a").write_text("123456789")
    _git(copy, "commit", "-qam", "big")
    assert _refusal(lambda: kind.read(kind.lines()[0])) == (Kind.INVALID, "TOO_BIG")
    assert _refusal(lambda: kind.read(Line("z", "o/none", "x/z", "a" * 40))) == (Kind.NOT_FOUND, "UPSTREAM")


def test_a_line_s_file_is_read_from_its_kept_folder_then_its_source_s_copy_at_its_version_never_fetched(tmp_path: Path) -> None:
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    ident = ["-c", "user.name=t", "-c", "user.email=t@t"]

    def commit(text: str) -> str:
        (root / "x").mkdir(exist_ok=True)
        (root / "x" / "a.md").write_text(text)
        subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(root), *ident, "commit", "-q", "-m", "m"], check=True)
        return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()

    then = commit("then")
    calls: list[str] = []

    def fetch(url: str, here: Path) -> None:
        calls.append(url)
        subprocess.run(["git", "clone", "-q", f"file://{root}", str(here)], check=True)

    up = Upstream(tmp_path / "library.toml", tmp_path / "runtime", fetch=fetch)
    kind = _open(up, "skill")
    line = Line("a", "o/r", "x", then)
    assert kind.local(line, "a.md") is None and calls == []  # no kept folder, no copy: nothing, and nothing downloaded
    kind.copy("o/r").parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", "-q", f"file://{root}", str(kind.copy("o/r"))], check=True)
    commit("now")  # the source moves on and its copy with it: the pin is read in the history
    subprocess.run(["git", "-C", str(kind.copy("o/r")), "pull", "-q"], check=True)
    assert kind.local(line, "a.md") == b"then" and kind.local(line, "ghost.md") is None
    kept = tmp_path / "runtime" / "pulled" / f"a@{then[:12]}"
    kept.mkdir(parents=True)
    (kept / "a.md").write_text("kept")
    assert kind.local(line, "a.md") == b"kept" and calls == []


def _skins(up: Upstream):
    """The kinds a source of skins offers, declared as the instance does: one `<folder>/<word>.toml` each."""
    word = re.compile(r"[a-z][a-z0-9-]*")
    return [
        up.declare(k, check=lambda n: n, only="Directeur", files=(f, word), looks_for=f"{k} ({f}/)")
        for k, f in (("palette", "palettes"), ("style", "styles"))
    ]


def _plug(tmp: Path, held: dict[str, str]):
    def fetch(where: str, here: Path) -> None:
        for name, text in held.items():
            (here / name).parent.mkdir(parents=True, exist_ok=True)
            (here / name).write_text(text)
        here.mkdir(parents=True, exist_ok=True)

    up = Upstream(tmp / "library.toml", tmp / "runtime", fetch=fetch)
    return up, _skins(up)[0]


def test_a_source_of_palettes_and_styles_alone_is_plugged_and_counts_what_it_offers(tmp_path: Path) -> None:
    held = {"palettes/dusk.toml": "", "palettes/dawn.toml": "", "styles/mono.toml": ""}
    up, palettes = _plug(tmp_path, held)
    palettes.plug(parse_source("acme/skins"), DIRECTOR)
    assert palettes.refs() == ["acme/skins"]
    assert up.offers("acme/skins") == {"palette": 2, "style": 1}


def test_a_source_with_no_skin_and_nothing_else_is_refused_and_leaves_no_copy(tmp_path: Path) -> None:
    _, palettes = _plug(tmp_path, {"README.md": "nothing"})
    with pytest.raises(DomainError) as e:
        palettes.plug(parse_source("acme/empty"), DIRECTOR)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "EMPTY_SOURCE")
    assert palettes.refs() == [] and not palettes.copy("acme/empty").exists()
