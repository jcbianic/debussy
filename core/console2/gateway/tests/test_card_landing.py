"""Une carte dont bin/land est en file ou en cours (runtime/landing/<slug>) le dit : `landing {phase, since}`, optionnel, jamais deviné."""
from guildery_gateway import state
from guildery_gateway.state import Source
from guildery.service import _land_marker

C = {"id": "2026-11-02-d1", "title": "t", "stage": "building", "framed_at": "2026-11-02T10:00:00Z", "context": None}
SLUG = "improve-2026-11-02-d1"
MARKS = {SLUG: {"phase": "queued", "since": "2026-11-03T10:00:00Z"}}


def view(c=C, marks=MARKS):
    return state.card_view(c, 0, {}, {}, {}, marks).dump()


def test_a_card_whose_landing_waits_for_the_lock_says_queued():
    assert view()["landing"] == {"phase": "queued", "since": "2026-11-03T10:00:00Z"}


def test_a_running_landing_says_running():
    assert view(marks={SLUG: {"phase": "running", "since": "2026-11-03T10:01:00Z"}})["landing"]["phase"] == "running"


def test_no_marker_no_field():
    assert "landing" not in view(marks={})
    assert "landing" not in view(marks=None)
    assert "landing" not in view(marks={"improve-other": MARKS[SLUG]})


def test_the_marker_changes_the_cards_rev():
    assert view()["rev"] != view(marks={})["rev"]


def test_a_finished_card_never_shows_landing():
    assert "landing" not in view({**C, "stage": "landed", "done_at": "2026-11-03T11:00:00Z"})


def test_the_source_token_follows_the_markers():
    HOME = state.state_home()   # l'état factice du conftest
    before = Source().token()
    with _land_marker.Marker(HOME, SLUG):
        assert Source().token() != before
    assert Source().token() == before
