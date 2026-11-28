"""A message carries files: kept in the media, named in what a run reads, shown in the session, served by name."""

import pytest

from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Attachment, Start, Tell
from debussy.session import model as d

START = Start(cwd="/w", model="sonnet")
PNG = Attachment(name="photo 1.png", data=b"\x89PNG\r\n\x1a\n")


def tell(w, name="alpha", text="regarde", files=(PNG,), start=START):
    return w.sessions.tell(Tell(name=name, text=text, files=list(files), start=start), DIRECTOR)


def refused(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def test_a_run_reads_where_the_files_are_kept(world):
    tell(world)
    launch = world.agent.launches[0][0]
    [view] = world.sessions.get("alpha").messages[0].files
    path = world.sessions.attachment("alpha", view.name)
    assert path.read_bytes() == PNG.data
    assert launch.told == (("regarde", (f"runtime:media/sessions/{launch.session}/{view.name}",)),)  # the keys, never the path
    prompt = launch.text(lambda k: str(path))
    assert prompt == f"regarde\n\nFichiers joints (à lire à leur chemin) :\n- {path} (image/png)"


def test_the_session_shows_each_file_with_how_to_draw_it(world):
    tell(
        world, files=[PNG, Attachment(name="clip.mp4", data=b"x"), Attachment(name="n.txt", data=b"x"), Attachment(name="a.zip", data=b"x")]
    )
    files = world.sessions.get("alpha").messages[0].files
    assert [(f.label, f.kind) for f in files] == [("photo-1.png", "image"), ("clip.mp4", "video"), ("n.txt", "text"), ("a.zip", "other")]


def test_files_alone_make_a_message(world):
    tell(world, text="")
    assert world.sessions.get("alpha").messages[0].body == ""
    assert world.agent.launches[0][0].prompt.startswith("Fichiers joints")


def test_a_message_without_files_reads_as_before(world):
    tell(world, files=[])
    assert world.agent.launches[0][0].prompt == "regarde" and world.sessions.get("alpha").messages[0].files == []


def test_too_many_files_or_too_big_or_empty_are_refused_and_nothing_starts(world):
    six = [PNG] * (d.FILES_MAX + 1)
    assert refused(lambda: tell(world, files=six)) == (Kind.INVALID, "FILES")
    assert refused(lambda: tell(world, files=[Attachment(name="e", data=b"")])) == (Kind.INVALID, "FILES")
    assert refused(lambda: tell(world, files=[Attachment(name="big", data=b"x" * (d.FILE_MAX + 1))])) == (Kind.INVALID, "FILES")
    assert not world.agent.launches


def test_a_file_is_served_only_by_a_name_a_message_carries(world):
    tell(world)
    assert refused(lambda: world.sessions.attachment("alpha", "../../etc/passwd")) == (Kind.NOT_FOUND, "FILE")
    assert refused(lambda: world.sessions.attachment("nobody", "x")) == (Kind.NOT_FOUND, "NOT_FOUND")


def test_a_name_with_a_path_in_it_is_kept_as_a_name(world):
    tell(world, files=[Attachment(name="../../x.txt", data=b"x")])
    [f] = world.sessions.get("alpha").messages[0].files
    assert "/" not in f.name and world.sessions.attachment("alpha", f.name).read_bytes() == b"x"
