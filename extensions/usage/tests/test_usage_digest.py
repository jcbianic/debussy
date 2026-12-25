"""The digest: what the lines of the last days say, in words of the code and numbers only (pure)."""

from datetime import date

from debussy_usage import digest as said
from debussy_usage.catalogue import Catalogue, Element
from debussy_usage.digest import markdown, tally

D1, D2 = date(2026, 11, 20), date(2026, 11, 21)
CATALOGUE = Catalogue(
    elements={
        "save": Element(files={"/x/core/console/layers/card/components/card/Rail.vue"}, interactive=True),
        "cancel": Element(files={"/x/core/console/layers/card/components/card/Rail.vue"}, interactive=True),
        "row": Element(files={"/x/core/console/app/pages/index.vue"}, interactive=False),
        "open": Element(files={"/x/core/console/app/pages/index.vue"}, interactive=True),
    },
    blocks={"rail-cost", "rail-metrics"},
)


def digest(days_of_lines, *of, **k):
    return said.digest([(day, tally(lines)) for day, lines in days_of_lines], *of, **k)


def click(el, page="cards-id", role="button"):
    return {"type": "click", "page": page, "el": el, "role": role}


def visit(page="cards-id", active=1000, depth=None, blocks=None, width="wide", rail="open", lang="fr"):
    line = {"type": "visit", "page": page, "active_ms": active, "width": width, "rail": rail, "lang": lang}
    if depth is not None:
        line["depth"] = depth
    if blocks is not None:
        line["blocks"] = blocks
    return line


def draft(surface="card-handler", outcome="sent", reword="none", active=2000, files=0):
    return {
        "type": "draft",
        "page": "cards-id",
        "surface": surface,
        "outcome": outcome,
        "reword": reword,
        "first_ms": 10,
        "active_ms": active,
        "files": files,
    }


def command(id="go.home", via="key"):
    return {"type": "command", "page": "index", "id": id, "via": via}


def test_a_page_counts_its_visits_its_time_and_the_median_depth():
    d = digest([(D1, [visit(active=1000, depth=2), visit(active=3000, depth=8), visit(active=500)])], CATALOGUE, 7)
    (page,) = d.pages
    assert (page.page, page.visits, page.active_ms, page.depth) == ("cards-id", 3, 4500, 5)


def test_lines_of_the_first_tickets_without_depth_are_read():
    d = digest([(D1, [visit(), click("save")])], CATALOGUE, 7)
    assert d.pages[0].depth is None and d.pages[0].visits == 1


def test_the_most_clicked_come_first_and_ten_at_most_and_unnamed_clicks_are_counted_by_role():
    words = {f"w{i:02}": i + 1 for i in range(12)}
    lines = [click(w) for w, n in words.items() for _ in range(n)] + [click(None, role="field")] * 3 + [click(None)]
    page = digest([(D1, lines)], CATALOGUE, 7).pages[0]
    assert [c for c, _ in page.clicked] == [f"w{i:02}" for i in range(11, 1, -1)]
    assert page.clicked[0] == ("w11", 12) and page.unnamed == {"field": 3, "button": 1}


def test_blocks_seen_have_their_time_and_visits_and_blocks_never_seen_are_listed():
    lines = [visit(blocks={"rail-cost": 2000, "rail-metrics": 0}), visit(blocks={"rail-cost": 1000, "rail-metrics": 0})]
    page = digest([(D1, lines)], CATALOGUE, 7).pages[0]
    assert page.blocks == [("rail-cost", 3000, 2)] and page.unseen == ["rail-metrics"]


def test_commands_are_split_between_the_key_and_the_palette():
    d = digest(
        [(D1, [command(via="key"), command(via="palette"), command(via="palette"), command("card.pause", via="palette")])], CATALOGUE, 7
    )
    assert d.commands == [("go.home", 1, 2), ("card.pause", 0, 1)]


def test_a_surface_counts_its_drafts_its_abandons_its_rewords_and_its_files():
    lines = [
        draft(),
        draft(outcome="abandoned", active=1000),
        draft(reword="asked"),
        draft(reword="accepted", files=2),
        draft("other-surface"),
    ]
    (surface, _) = digest([(D1, lines)], CATALOGUE, 7).surfaces
    assert (surface.surface, surface.drafts, surface.active_ms, surface.abandoned) == ("card-handler", 4, 7000, 1)
    assert (surface.asked, surface.accepted, surface.files) == (2, 1, 2)


def test_the_context_is_split_by_width_rail_and_language():
    lines = [visit(width="narrow", rail="none", lang="en"), visit(), visit()]
    d = digest([(D1, lines)], CATALOGUE, 7)
    assert d.widths == {"wide": 2, "narrow": 1} and d.rails == {"open": 2, "none": 1} and d.langs == {"fr": 2, "en": 1}


def test_never_clicked_are_the_interactive_words_not_clicked_grouped_by_source_file():
    d = digest([(D1, [click("save")])], CATALOGUE, 7)
    assert d.never == {"layers/card/components/card/Rail.vue": ["cancel"], "app/pages/index.vue": ["open"]}


def test_the_days_the_cap_was_reached_are_counted():
    d = digest([(D1, [{"type": "capped"}, visit()]), (D2, [visit()])], CATALOGUE, 7)
    assert (d.capped, d.first, d.last, d.events) == (1, D1, D2, 2)


def test_the_markdown_is_french_deterministic_and_holds_words_and_numbers_only():
    lines = [visit(depth=4, blocks={"rail-cost": 2000}), click("save"), command(), draft()]
    a, b = markdown(digest([(D1, lines)], CATALOGUE, 7)), markdown(digest([(D1, list(lines))], CATALOGUE, 7))
    assert a == b and a.encode() == b.encode()
    assert "cards-id" in a and "save" in a and "go.home" in a and "card-handler" in a and "visites" in a.lower()
    assert "/x/" not in a


def test_an_empty_digest_says_so():
    assert "aucun" in markdown(digest([], CATALOGUE, 7)).lower()


def test_by_day_gives_every_day_of_the_window_with_its_events_and_active_time_zeros_included():
    d = digest(
        [(D1, [visit(active=1500), click("save"), {"type": "capped"}]), (D2, [visit(active=500), visit(active=500)])],
        CATALOGUE,
        4,
        today=date(2026, 11, 22),
    )
    assert [(x.day, x.events, x.active_ms) for x in d.by_day] == [
        ("2026-11-19", 0, 0),
        ("2026-11-20", 2, 1500),
        ("2026-11-21", 2, 1000),
        ("2026-11-22", 0, 0),
    ]


def test_by_day_without_a_today_ends_on_the_last_day_read():
    d = digest([(D1, [visit()])], CATALOGUE, 1)
    assert [x.day for x in d.by_day] == ["2026-11-20"]


def test_the_markdown_has_a_section_by_day_one_line_each():
    text = markdown(digest([(D1, [visit(active=240_000), click("save")])], CATALOGUE, 2, today=D2))
    assert "## Par jour" in text
    assert "- 2026-11-20 : 2 événements, 4.0 min actif" in text and "- 2026-11-21 : 0 événements, 0 s actif" in text


def test_a_surface_says_its_abandon_rate_rounded_as_the_text_does():
    s = digest([(D1, [draft(), draft(outcome="abandoned"), draft(outcome="abandoned")])], CATALOGUE, 7).surfaces[0]
    assert s.abandoned_pct == 67
