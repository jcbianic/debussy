"""A deposit through the module Artefact's interface (ADR 0060, D8): `prepare` checks what is deposited by the form of its type and
copies its files into the owner's media, the lock released; inside its block the owner writes its lines and `add`s their rows in its
transaction; anything raised there drops the files. Then `path`, where a file is kept, and `prune` and `drop`, its files gone. The owners
are made up (`ticket:12`); the commit captures are tied to is the one their manifest declares."""

from dataclasses import dataclass
from pathlib import Path

import pytest

from debussy.artifact import Artifact, Artifacts, ArtifactType
from debussy.artifact.model import Deposit
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.sqlite import Ledger
from debussy.schema import open_ledger

AT = "2026-11-14T10:00:00Z"
OWNER = "ticket:12"
NOTES = ArtifactType("notes", "Les notes")
LINK = ArtifactType("pr", "La PR", form="link")
QUESTIONS = ArtifactType("questions", "Questions", form="questionnaire")
SCREENS = ArtifactType("screens", "Écrans", form="captures", axes=(("theme", ("dark", "light")),))
PAGE = ArtifactType("proto", "Prototype", form="prototype")
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 8
COMMIT = "0123456789abcdef"


@dataclass
class World:
    ledger: Ledger
    artifacts: Artifacts
    media: Path
    files: Path

    def file(self, name: str, data: bytes | str = "x") -> Path:
        p = self.files / name
        p.write_bytes(data.encode() if isinstance(data, str) else data)
        return p

    def deposit(self, t: ArtifactType, files: list[Path] | None = None, **kw) -> list[Artifact]:
        """A deposit as an owner makes it: prepared, then a row each in its transaction, at the next places of its journal."""
        start = max(self.artifacts.of(OWNER), default=0) + 1
        with self.artifacts.prepare(OWNER, t, files or [], **kw) as ready, self.ledger.lock, self.ledger.transaction():
            return [self.artifacts.add(OWNER, n, AT, DIRECTOR, name, d) for n, (name, d) in enumerate(ready, start)]

    def kept(self) -> list[str]:
        return sorted(p.name.split("-", 1)[1] for p in self.media.rglob("*") if p.is_file())


@pytest.fixture
def w(tmp_path):
    (tmp_path / "in").mkdir()
    ledger = open_ledger(":memory:")
    return World(ledger, Artifacts(ledger, media=tmp_path / "media"), tmp_path / "media", tmp_path / "in")


def kind_of(f) -> tuple[Kind, str]:
    with pytest.raises(DomainError) as e:
        f()
    return e.value.kind, e.value.code


def test_the_files_of_a_deposit_are_kept_in_the_owners_folder_with_one_token(w):
    a, b = w.deposit(NOTES, [w.file("a.md", "un"), w.file("b.md", "deux")])
    assert (a.name, b.name, a.deposit.type) == ("a.md", "b.md", "notes")
    assert a.deposit.set == b.deposit.set != "" and a.deposit.file != b.deposit.file
    assert w.artifacts.path(OWNER, a).read_text() == "un" and w.artifacts.path(OWNER, a).parent == w.media / "12" / "notes"
    assert list(w.artifacts.of(OWNER)) == [1, 2]


def test_a_link_keeps_its_address_and_no_file_its_title_or_address_names_it(w):
    [a] = w.deposit(LINK, url=" https://example.org/pull/7 ", title="La PR 7", interactive=True)
    assert (a.name, a.deposit.url, a.deposit.file, a.deposit.interactive) == ("La PR 7", "https://example.org/pull/7", "", True)
    [b] = w.deposit(LINK, url="https://example.org/x")
    assert b.name == "https://example.org/x" and w.kept() == []
    assert kind_of(lambda: w.deposit(LINK, url="http://example.org")) == (Kind.INVALID, "URL")
    assert kind_of(lambda: w.deposit(LINK, [w.file("a.md")], url="https://example.org")) == (Kind.INVALID, "ARTIFACT")


def test_a_file_form_takes_files_and_no_address(w):
    assert kind_of(lambda: w.deposit(NOTES, [w.file("a.md")], url="https://example.org")) == (Kind.INVALID, "ARTIFACT")
    assert kind_of(lambda: w.deposit(NOTES, [w.file("a.md")], title="Un titre")) == (Kind.INVALID, "ARTIFACT")
    assert kind_of(lambda: w.deposit(NOTES)) == (Kind.INVALID, "FILE")
    assert kind_of(lambda: w.deposit(NOTES, [w.files / "absent.md"])) == (Kind.NOT_FOUND, "FILE")
    assert w.kept() == [] and w.artifacts.of(OWNER) == {}


def test_a_questionnaire_is_read_and_checked_before_anything_is_kept(w):
    good = '[[questions]]\nid = "mobile"\ntext = "Garder ?"\ncontext = "Ce qui est demandé, et ce qui change selon l option."\noptions = [{ id = "keep", label = "Garder" }, { id = "drop", label = "Non" }]\n'
    [a] = w.deposit(QUESTIONS, [w.file("q.toml", good)])
    assert [q.id for q in a.deposit.questions] == ["mobile"]
    assert kind_of(lambda: w.deposit(QUESTIONS, [w.file("bad.toml", "pas = du = toml")])) == (Kind.INVALID, "QUESTIONNAIRE")
    assert kind_of(lambda: w.deposit(QUESTIONS, [w.file("latin.toml", b"\xff\xfe")])) == (Kind.INVALID, "FILE")
    assert w.kept() == ["q.toml"]


def manifest(*shots: tuple[str, str, str], commit: str = COMMIT) -> str:
    head = f'commit = "{commit}"\n' if commit else ""
    return head + "".join(f'[[shots]]\nfile = "{f}"\nkey = "home"\ndescription = "L\'accueil"\nside = "{s}"\n{x}\n' for f, s, x in shots)


def test_captures_drop_their_manifest_and_are_tied_to_the_commit_it_declares(w):
    m = w.file("m.toml", manifest(("a.png", "before", ""), ("b.png", "after", 'config = "theme=dark"'), ("c.png", "after", 'ref = "v2"')))
    a, b, c = w.deposit(SCREENS, [m, w.file("a.png", PNG), w.file("b.png", PNG), w.file("c.png", PNG)])
    assert [(x.name, x.deposit.shot.ref, x.deposit.shot.config) for x in (a, b, c)] == [
        ("a.png", "origin/HEAD", "theme=dark"),
        ("b.png", "0123456", "theme=dark"),
        ("c.png", "v2", "theme=dark"),
    ]
    assert {(x.deposit.commit, x.deposit.commit_at) for x in (a, b, c)} == {(COMMIT, "")} and w.kept() == ["a.png", "b.png", "c.png"]
    bad = w.file("m2.toml", manifest(("d.gif", "after", "")))
    assert kind_of(lambda: w.deposit(SCREENS, [bad, w.file("d.gif", "pas une image")])) == (Kind.INVALID, "IMAGE")


def test_a_capture_with_no_config_is_taken_in_the_reference_and_the_manifest_orders_the_flow(w):
    both = ArtifactType(
        "s", "S", form="captures", axes=(("device", ("mobile", "desktop")), ("theme", ("dark", "light"))), default=(("theme", "light"),)
    )
    assert both.reference == "device=mobile,theme=light"  # an axis the default leaves out takes its first value
    m = w.file(
        "m.toml", manifest(("c.png", "after", ""), ("a.png", "after", 'config = "device=desktop,theme=dark"'), ("b.png", "after", ""))
    )
    files = [
        m,
        *(w.file(n, PNG) for n in ("a.png", "b.png", "c.png")),
    ]  # the command line's order is the alphabet's: the flow is the manifest's
    got = w.deposit(both, files)
    assert [(x.name, x.deposit.shot.config) for x in got] == [
        ("c.png", "device=mobile,theme=light"),
        ("a.png", "device=desktop,theme=dark"),
        ("b.png", "device=mobile,theme=light"),
    ]


def test_captures_with_no_commit_declared_are_tied_to_none(w):
    [a] = w.deposit(SCREENS, [w.file("m.toml", manifest(("a.png", "after", ""), commit="")), w.file("a.png", PNG)])
    assert a.deposit.commit == "" and a.deposit.shot.ref == ""
    bad = w.file("n.toml", manifest(("a.png", "after", ""), commit="deux mots"))
    assert kind_of(lambda: w.deposit(SCREENS, [bad, w.files / "a.png"])) == (Kind.INVALID, "COMMIT")


@pytest.mark.parametrize(
    ("names", "code"),
    [(["a.png", "a.png"], "SHOT"), (["a.png"], "MANIFEST"), (["m.toml", "n.toml", "a.png"], "MANIFEST")],
)
def test_captures_are_one_manifest_and_images_of_their_own_names(w, names, code):
    files = [w.file(n, manifest(("a.png", "after", "")) if n.endswith(".toml") else PNG) for n in names]
    assert kind_of(lambda: w.deposit(SCREENS, files)) == (Kind.INVALID, code)


def test_a_prototype_is_one_html_page(w):
    [a] = w.deposit(PAGE, [w.file("p.html", "<p>ok</p>")])
    assert a.deposit.file and w.kept() == ["p.html"]
    assert kind_of(lambda: w.deposit(PAGE, [w.file("p.html"), w.file("q.html")])) == (Kind.INVALID, "PROTOTYPE")
    assert kind_of(lambda: w.deposit(PAGE, [w.file("p.txt")])) == (Kind.INVALID, "PROTOTYPE")


def test_a_diagram_too_big_is_refused_and_nothing_is_kept(w):
    big = w.file("g.svg", b"<svg/>" + b"x" * 1_000_000)
    assert kind_of(lambda: w.deposit(NOTES, [w.file("ok.md"), big])) == (Kind.INVALID, "DIAGRAM")
    assert kind_of(lambda: w.deposit(PAGE, [w.file("p.html"), big])) == (Kind.INVALID, "DIAGRAM")
    assert w.kept() == [] and w.artifacts.of(OWNER) == {}
    assert w.deposit(NOTES, [w.file("big.png", b"x" * 2_000_000)]) and w.kept() == ["big.png"]


def test_what_fails_in_the_block_drops_the_files_copied_and_writes_no_row(w):
    with pytest.raises(ZeroDivisionError), w.artifacts.prepare(OWNER, NOTES, [w.file("a.md"), w.file("b.md")]) as ready:
        assert len(ready) == 2 and w.kept() == ["a.md", "b.md"]
        _ = 1 / 0
    assert w.kept() == [] and w.artifacts.of(OWNER) == {}


def test_pruned_files_are_marked_in_the_owners_transaction_then_dropped(w):
    a, b = w.deposit(NOTES, [w.file("a.md"), w.file("b.md")])
    [pr] = w.deposit(LINK, url="https://example.org/pull/1")
    with w.ledger.lock, w.ledger.transaction():
        w.artifacts.prune(OWNER, [a.place, pr.place], 9)
    w.artifacts.drop(OWNER, [a.place, pr.place])  # a link has no file to drop
    assert w.kept() == ["b.md"] and {n: x.pruned for n, x in w.artifacts.of(OWNER).items()} == {1: 9, 2: 0, 3: 9}
    with pytest.raises(RuntimeError, match="transaction"):
        w.artifacts.prune(OWNER, [b.place], 10)
    with pytest.raises(ValueError, match="kind"):
        w.artifacts.path("12", b)


@pytest.mark.proves("333:C1")
def test_each_deposit_of_a_type_is_a_new_file_in_the_types_folder_and_the_first_is_left_alone(w):
    [a] = w.deposit(NOTES, [w.file("n.md", "un")])
    [b] = w.deposit(NOTES, [w.file("n.md", "deux")])
    folder = w.media / "12" / "notes"
    assert a.deposit.file != b.deposit.file and a.deposit.file.startswith("notes/")
    assert sorted(p.name for p in folder.iterdir()) == sorted(x.deposit.file.split("/")[1] for x in (a, b))
    assert w.artifacts.path(OWNER, a).read_bytes() == b"un" and w.artifacts.path(OWNER, b).read_bytes() == b"deux"


def test_captures_are_kept_under_the_types_folder(w):
    m = w.file("m.toml", manifest(("a.png", "before", ""), ("b.png", "after", "")))
    a, b = w.deposit(SCREENS, [m, w.file("a.png", PNG), w.file("b.png", PNG)])
    assert {w.artifacts.path(OWNER, x).parent for x in (a, b)} == {w.media / "12" / "screens"}


@pytest.mark.proves("333:C2")
def test_a_deposit_from_before_the_folders_stays_flat_and_is_read_and_pruned_as_ever(w):
    [a] = w.deposit(NOTES, [w.file("a.md", "ancien")])
    flat = w.media / "12" / "0123456789ab-old.md"  # a line from before: its `file` has no folder
    flat.write_text("ancien")
    with w.ledger.lock, w.ledger.transaction():
        old = w.artifacts.add(OWNER, 2, AT, DIRECTOR, "old.md", Deposit("notes", flat.name))
    assert w.artifacts.path(OWNER, old) == flat and flat.read_text() == "ancien"
    with w.ledger.lock, w.ledger.transaction():
        w.artifacts.prune(OWNER, [a.place, old.place], 9)
    w.artifacts.drop(OWNER, [a.place, old.place])
    assert w.kept() == [] and not flat.exists()


# ---- a folder a recipe wrote (ADR 0099): what the form takes of it, and the commit its depositor read


def out(w: World, name: str, files: dict[str, bytes | str]) -> Path:
    """A folder written by a recipe, made in the files folder."""
    folder: Path = w.files / name
    folder.mkdir()
    for n, data in files.items():
        (folder / n).write_bytes(data.encode() if isinstance(data, str) else data)
    return folder


def test_a_folder_of_captures_deposits_its_manifest_s_images_and_leaves_the_rest_aside(w):
    folder = out(w, "o", {"m.toml": manifest(("a.png", "after", ""), commit=""), "a.png": PNG, "extra.png": PNG, "log.txt": "x"})
    (folder / "sub").mkdir()
    [a] = w.deposit(SCREENS, folder=folder, commit=COMMIT)
    assert (a.name, a.deposit.commit, a.deposit.shot.ref) == ("a.png", COMMIT, "0123456") and w.kept() == ["a.png"]
    assert kind_of(lambda: w.deposit(SCREENS, folder=out(w, "two", {"a.png": PNG}), commit=COMMIT)) == (Kind.INVALID, "MANIFEST")
    both = out(w, "three", {"a.toml": manifest(("a.png", "after", "")), "b.toml": "", "a.png": PNG})
    assert kind_of(lambda: w.deposit(SCREENS, folder=both, commit=COMMIT)) == (Kind.INVALID, "MANIFEST")


def test_captures_given_a_commit_take_it_and_a_manifest_that_says_another_is_refused(w):
    folder = out(w, "o", {"m.toml": manifest(("a.png", "after", ""), commit="fedcba9"), "a.png": PNG})
    assert kind_of(lambda: w.deposit(SCREENS, folder=folder, commit=COMMIT)) == (Kind.REFUSED, "COMMIT")
    assert w.kept() == [] and w.artifacts.of(OWNER) == {}


def test_a_manifest_that_says_the_same_commit_short_or_long_is_taken(w):
    for n, said in enumerate(("0123456", COMMIT, "")):
        folder = out(w, f"o{n}", {"m.toml": manifest(("a.png", "after", ""), commit=said), "a.png": PNG})
        [a] = w.deposit(SCREENS, folder=folder, commit=COMMIT)
        assert a.deposit.commit == COMMIT
    longer = out(w, "l", {"m.toml": manifest(("a.png", "after", ""), commit=COMMIT), "a.png": PNG})
    assert w.deposit(SCREENS, folder=longer, commit="0123456")[0].deposit.commit == "0123456"


def test_a_folder_of_files_deposits_its_top_files_and_none_is_refused(w):
    [a, b] = w.deposit(NOTES, folder=out(w, "o", {"b.md": "b", "a.md": "a"}))
    assert [x.name for x in (a, b)] == ["a.md", "b.md"]
    assert kind_of(lambda: w.deposit(NOTES, folder=out(w, "empty", {}))) == (Kind.INVALID, "FILE")


def test_a_folder_is_refused_on_any_other_form(w):
    folder = out(w, "o", {"a.md": "a"})
    for t in (LINK, QUESTIONS, PAGE):
        assert kind_of(lambda t=t: w.deposit(t, folder=folder)) == (Kind.INVALID, "ARTIFACT")
    assert kind_of(lambda: w.deposit(NOTES, [w.file("x.md")], folder=folder)) == (Kind.INVALID, "ARTIFACT")


# ---- a clip is a capture

WEBM = b"\x1a\x45\xdf\xa3" + b"\0" * 8
MP4 = b"\0\0\0\x18ftypisom"
MOV = b"\0\0\0\x14ftypqt  "
CLIPS = ArtifactType("clips", "Clips", form="captures")


def _sparse(w: World, name: str, size: int) -> Path:
    p = w.files / name
    with p.open("wb") as f:
        f.write(WEBM)
        f.truncate(size)  # a sparse file: no 50 MB is written
    return p


@pytest.mark.proves("507:C1")
def test_a_manifest_that_names_two_clips_is_accepted(w):
    m = w.file("m.toml", manifest(("x-before.webm", "before", ""), ("x-after.webm", "after", "")))
    a, b = w.deposit(CLIPS, [m, w.file("x-before.webm", WEBM), w.file("x-after.webm", WEBM)])
    assert [(x.name, x.deposit.shot.side, x.deposit.shot.ref) for x in (a, b)] == [
        ("x-before.webm", "before", "origin/HEAD"),
        ("x-after.webm", "after", "0123456"),
    ]
    mp4 = w.file("m2.toml", manifest(("y.MP4", "after", "")))
    assert [x.name for x in w.deposit(CLIPS, [mp4, w.file("y.MP4", MP4)])] == ["y.MP4"]


@pytest.mark.proves("507:C4")
@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("a.mp4", "du texte"),
        ("a.mov", MOV),
        ("a.png", WEBM),
        ("a.webm", PNG),
        ("a.webm", MOV),
        ("a.mp4", PNG),
        ("a.mov", PNG),
        ("a.m4v", PNG),
    ],
)
def test_a_capture_whose_bytes_do_not_say_its_name_is_refused_and_the_message_cites_the_six_formats(w, name, data):
    m = w.file("m.toml", manifest((name, "after", "")))
    with pytest.raises(DomainError) as e:
        w.deposit(CLIPS, [m, w.file(name, data)])
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "IMAGE")
    assert all(f in e.value.why for f in ("PNG", "JPEG", "GIF", "WebP", "MP4", "WebM"))


@pytest.mark.proves("507:C5")
def test_a_clip_at_fifty_megabytes_passes_in_captures_and_in_a_file(w):
    m = w.file("m.toml", manifest(("a.webm", "after", "")))
    assert [x.name for x in w.deposit(CLIPS, [m, _sparse(w, "a.webm", 50_000_000)])] == ["a.webm"]
    assert [x.name for x in w.deposit(NOTES, [_sparse(w, "film.mov", 50_000_000)])] == ["film.mov"]  # a file piece: only the ceiling


@pytest.mark.proves("507:C5")
def test_a_clip_over_fifty_megabytes_is_refused_in_captures_and_in_a_file(w):
    m = w.file("m.toml", manifest(("a.webm", "after", "")))
    clip, film = _sparse(w, "a.webm", 50_000_001), _sparse(w, "film.mov", 50_000_001)
    assert kind_of(lambda: w.deposit(CLIPS, [m, clip])) == (Kind.INVALID, "VIDEO")
    assert kind_of(lambda: w.deposit(NOTES, [film])) == (Kind.INVALID, "VIDEO")


@pytest.mark.proves("507:C6")
def test_a_gif_is_still_a_capture(w):
    m = w.file("m.toml", manifest(("a.gif", "after", "")))
    assert [x.name for x in w.deposit(CLIPS, [m, w.file("a.gif", b"GIF89a" + b"\0" * 8)])] == ["a.gif"]
