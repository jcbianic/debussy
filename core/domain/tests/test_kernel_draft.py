"""`kernel.draft.Gestures`: a verb that writes says what it touched, and the draft records one gesture; a verb that calls another is one gesture."""

from pathlib import Path

from debussy.kernel.caller import DIRECTOR
from debussy.kernel.draft import Gestures, InPlace


class Spy:
    root = Path("/x")

    def __init__(self):
        self.recorded = []

    def record(self, paths, said, caller):
        self.recorded.append((list(paths), said, caller))

    def removed(self):
        return set()

    def committed(self, path):
        return None


def test_a_gesture_is_one_record_of_what_was_touched_when_it_ends():
    spy = Spy()
    with Gestures(spy).gesture("agent create", DIRECTOR) as touched:
        touched("agents/a.toml")
        touched("cast.toml")
        assert spy.recorded == []
    assert spy.recorded == [(["agents/a.toml", "cast.toml"], "agent create", DIRECTOR)]


def test_a_gesture_inside_another_is_part_of_it_even_through_another_brick():
    spy = Spy()
    with Gestures(spy).gesture("agent create", DIRECTOR) as outer:
        outer("agents/a.toml")
        with Gestures(spy).gesture("persona write", DIRECTOR) as inner:
            inner("personas/p.toml")
    assert spy.recorded == [(["agents/a.toml", "personas/p.toml"], "agent create", DIRECTOR)]


def test_a_gesture_that_touched_nothing_records_nothing_and_one_that_failed_records_what_it_wrote():
    spy = Spy()
    with Gestures(spy).gesture("agent edit a", DIRECTOR):
        pass
    try:
        with Gestures(spy).gesture("agent edit a", DIRECTOR) as touched:
            touched("agents/a.toml")
            raise ValueError
    except ValueError:
        pass
    assert spy.recorded == [(["agents/a.toml"], "agent edit a", DIRECTOR)]


def test_a_draft_in_place_commits_nothing_so_no_file_is_said_committed(tmp_path):
    (tmp_path / "a.toml").write_text("x")
    assert InPlace(tmp_path).committed("a.toml") is None


def test_seen_is_the_path_itself_in_place_and_asks_git_nothing(tmp_path):
    assert Gestures(None, tmp_path).seen(tmp_path / "agents") == tmp_path / "agents"


def test_seen_is_the_drafts_folder_when_it_exists_and_the_instances_when_it_does_not(tmp_path):
    class Folded(Spy):
        def __init__(self, folder):
            super().__init__()
            self.folder = folder

    instance, draft = tmp_path / "inst", tmp_path / "draft"
    gestures = Gestures(Folded(draft), instance)
    assert gestures.seen(instance / "agents") == instance / "agents"  # no draft yet
    draft.mkdir()
    assert gestures.seen(instance / "agents") == draft / "agents"
