"""The module Artefact's rules of form, through its interface (ADR 0060): a questionnaire read and checked whole, which of its
questions are asked, what an image starts with, a link's address."""

import json

import pytest

from debussy.artifact import (
    BACKGROUND_MAX,
    CONTEXT_MAX,
    FORMS,
    Artifact,
    ArtifactType,
    ArtifactView,
    answers_kept,
    applicable,
    link_kind,
    shelves,
    undeclared,
    version_of,
    versions,
)
from debussy.artifact.model import (  # the forms' rules, behind `Artifacts.prepare`
    MERMAID_MAX,
    SVG_MAX,
    VIDEO_MAX,
    Deposit,
    checked_url,
    content,
    diagram,
    is_image,
    is_video,
    questionnaire,
    video,
)
from debussy.artifact.model import held as held_row
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError


@pytest.mark.parametrize(
    ("text", "where"),
    [
        ("titre = 'x'", "clé inconnue 'titre'"),
        ("questions = []", "au moins une question"),
        ("[[questions]]\nid = 'A'\ntext = 't'\ncontext = 'c'\noptions = [{id='a',label='A'},{id='b',label='B'}]", "questions[0].id"),
        ("[[questions]]\nid = 'a'\ntext = ''\noptions = [{id='a',label='A'},{id='b',label='B'}]", "questions[0].text"),
        ("[[questions]]\nid = 'a'\ntext = 't'\ncontext = 'c'\noptions = [{id='a',label='A'}]", "questions[0].options"),
        ("[[questions]]\nid = 'a'\ntext = 't'\ncontext = 'c'\noptions = [{id='a',label='A'},{id='b'}]", "questions[0].options[1]"),
        ("[[questions]]\nid = 'a'\ntext = 't'\ncontext = 'c'\noptions = [{id='a',label='A'},{id='a',label='B'}]", "même id"),
        (
            "[[questions]]\nid = 'a'\ntext = 't'\ncontext = 'c'\noptions = [{id='a',label='A'},{id='b',label='B'}]\nrecommend = 'c'",
            "recommend",
        ),
        (
            "[[questions]]\nid = 'a'\ntext = 't'\ncontext = 'c'\noptions = [{id='a',label='A'},{id='b',label='B'}]\nwhy = 3",
            "questions[0].why",
        ),
        ("[[questions]]\nid = 'a'\ntext = 't'\ncontext = 'c'\nvoir = 1\noptions = []", "questions[0].voir"),
        (
            "[[questions]]\nid = 'a'\ntext = 't'\ncontext = 'c'\noptions = [{id='a',label='A'},{id='b',label='B'}]\n" * 2,
            "a est posée deux fois",
        ),
        (
            "[[questions]]\nid = 'a'\ntext = 't'\ncontext = 'c'\noptions = [{id='a',label='A'},{id='b',label='B'}]\n" * 21,
            "20 questions au plus",
        ),
    ],
)
def test_a_questionnaire_mistake_is_refused_with_its_place(text, where):
    with pytest.raises(DomainError) as e:
        questionnaire(text)
    assert e.value.code == "QUESTIONNAIRE" and where in e.value.why


def test_a_question_says_its_options_label():
    [q] = questionnaire("[[questions]]\nid = 'a'\ntext = 't'\ncontext = 'c'\noptions = [{id='x',label='X'},{id='y',label='Y'}]")
    assert (q.option("y"), q.option("z"), q.context, q.recommend) == ("Y", None, "c", "")


def _plain(*lines):
    base = "[[questions]]\nid = '{0}'\ntext = 't'\ncontext = 'c'\noptions = [{{id='x',label='X'}},{{id='y',label='Y'}}]\n"
    return "".join(base.format(i) + extra for i, extra in lines)


@pytest.mark.parametrize(
    ("text", "where"),
    [
        (_plain(("a", ""), ("b", "after = 3\n")), "questions[1].after"),
        (_plain(("a", ""), ("b", "after = { question = 'a' }\n")), "questions[1].after"),
        (_plain(("a", ""), ("b", "after = { question = 'a', option = 'x', plus = 1 }\n")), "questions[1].after"),
        (_plain(("a", ""), ("b", "after = { question = 'zz', option = 'x' }\n")), "questions[1].after.question : zz n'existe pas"),
        (_plain(("a", ""), ("b", "after = { question = 'a', option = 'z' }\n")), "questions[1].after.option : z n'est pas une option de a"),
        (_plain(("a", "after = { question = 'b', option = 'x' }\n"), ("b", "")), "questions[0].after.question : b vient après"),
        (_plain(("a", "after = { question = 'a', option = 'x' }\n")), "questions[0].after.question : a ne peut pas dépendre d'elle-même"),
    ],
)
def test_a_condition_is_refused_with_its_place(text, where):
    with pytest.raises(DomainError) as e:
        questionnaire(text)
    assert e.value.code == "QUESTIONNAIRE" and where in e.value.why


def test_a_question_that_follows_an_option_is_asked_only_when_it_was_chosen():
    mobile, default, why = questionnaire(
        _plain(("mobile", ""), ("default", ""), ("why", "after = { question = 'mobile', option = 'y' }\n"))
    )
    assert (mobile.after, why.after) == (None, ("mobile", "y"))
    assert [q.id for q in applicable((mobile, default, why), {})] == ["mobile", "default"]
    assert [q.id for q in applicable((mobile, default, why), {"mobile": "x"})] == ["mobile", "default"]
    assert [q.id for q in applicable((mobile, default, why), {"mobile": "y"})] == ["mobile", "default", "why"]


def test_a_condition_holds_down_a_chain():
    a, b, c = questionnaire(
        _plain(("a", ""), ("b", "after = { question = 'a', option = 'x' }\n"), ("c", "after = { question = 'b', option = 'y' }\n"))
    )
    assert [q.id for q in applicable((a, b, c), {"a": "y", "b": "y"})] == ["a"]  # b is not asked, so its answer says nothing
    assert [q.id for q in applicable((a, b, c), {"a": "x", "b": "y"})] == ["a", "b", "c"]


def test_an_image_is_told_by_its_first_bytes():
    assert all(is_image(h) for h in (b"\x89PNG\r\n\x1a\n" + b"0" * 8, b"\xff\xd8\xff\xe0", b"GIF89a", b"RIFF\0\0\0\0WEBP"))
    assert not is_image(b"RIFF\0\0\0\0WAVE") and not is_image(b"<svg")


@pytest.mark.parametrize("text", ["http://example.org", "https://", "https://a b.org", "ftp://x.org", "https://x.org/" + "a" * 2000])
def test_a_link_is_an_https_address(text):
    with pytest.raises(DomainError) as e:
        checked_url(text)
    assert e.value.code == "URL"
    assert checked_url("  https://github.com/o/r/pull/1 ") == "https://github.com/o/r/pull/1"
    assert checked_url("https://github.com/o/r/pull/1/#issuecomment-4") == "https://github.com/o/r/pull/1"


@pytest.mark.parametrize(
    ("url", "kind"),
    [
        ("https://notion.so/x", "notion"),
        ("https://www.notion.so/x", "notion"),
        ("https://acme.notion.site/p", "notion"),
        ("https://claude.ai/public/artifacts/a", "claude"),
        ("https://claude.site/x", "claude"),
        ("https://x.claude.site/y", "claude"),
        ("https://claude.ai/chat/1", "link"),  # a conversation is no published page
        ("https://notion.so.evil.org/x", "link"),  # the host's end decides, not its start
        ("https://evilnotion.so/x", "link"),
        ("https://example.org", "link"),
    ],
)
def test_a_link_s_source_is_read_from_its_address_alone(url, kind):
    assert link_kind(url) == kind


# ---- versions: one rule, on the places of the owner's journal


def held(place, type="shots", token="", commit="", url=""):
    return Artifact(
        place, "t", Caller("engine", "x"), f"f{place}", Deposit(type, "" if url else f"f{place}", set=token, commit=commit, url=url)
    )


def shape(found):
    return {t: [([a.place for a in v.artifacts], v.closed) for v in vs] for t, vs in found.items()}


def test_a_version_is_one_token_and_a_seal_closes_it():
    found = versions([held(2, token="a"), held(3, token="a"), held(5, token="b"), held(7, token="b")], {6: ("shots",)})
    assert shape(found) == {"shots": [([2, 3], 0), ([5], 6), ([7], 0)]}


def test_the_version_of_an_artifact_is_its_rank_in_its_type_and_zero_when_absent():  # 460
    one, two = held(2, token="a"), held(5, token="b")
    assert version_of(one, [one, two], {4: ("shots",)}) == 1
    assert version_of(two, [one, two], {4: ("shots",)}) == 2
    assert version_of(held(9, token="c"), [one, two], {4: ("shots",)}) == 0


def test_captures_at_one_commit_are_one_version_whatever_their_tokens():
    found = versions([held(2, token="a", commit="c1"), held(3, token="b", commit="c1"), held(4, token="c", commit="c2")], {})
    assert shape(found) == {"shots": [([2, 3], 0), ([4], 0)]}


def test_a_deposit_from_before_the_tokens_joins_the_open_version():
    assert shape(versions([held(2, token="a"), held(3), held(4)], {})) == {"shots": [([2, 3, 4], 0)]}


def test_a_seal_closes_only_its_types_and_again_a_closed_version_at_its_own_place():
    found = versions([held(2, "a"), held(3, "b")], {1: ("a",), 4: ("a",), 5: ("a", "c")})
    assert shape(found) == {"a": [([2], 5)], "b": [([3], 0)]}  # a seal before any deposit closes nothing


def test_a_link_is_a_version_by_its_address_a_fragment_and_a_trailing_slash_left_out():
    a, b = "https://github.com/o/r/pull/1", "https://github.com/o/r/pull/2"
    found = versions(
        [
            held(2, "pr", "t1", url=a),
            held(3, "pr", "t2", url=b),
            held(4, "pr", "t3", url=a + "/"),
            held(5, "pr", "t4", url=b + "#issuecomment-9"),
        ],
        {},
    )
    assert shape(found) == {"pr": [([2, 4], 0), ([3, 5], 0)]}  # one element per address, in the order of the first deposit


def test_the_same_address_deposited_again_keeps_the_last_title_and_other_types_do_not_mix():
    a = "https://github.com/o/r/pull/1"
    found = versions([held(2, "pr", "t1", url=a), held(3, "ticket", "t2", url=a), held(4, "pr", "t3", url=a)], {})
    assert shape(found) == {"pr": [([2, 4], 0)], "ticket": [([3], 0)]}


def test_a_seal_still_closes_a_link_s_version():
    a, b = "https://github.com/o/r/pull/1", "https://github.com/o/r/pull/2"
    found = versions([held(2, "pr", "t1", url=a), held(3, "pr", "t2", url=b), held(5, "pr", "t3", url=a)], {4: ("pr",)})
    assert shape(found) == {"pr": [([2], 4), ([3], 4), ([5], 0)]}  # a closed address, deposited again, opens a new element


def test_shelves_follow_the_declared_types_by_category_an_optional_one_from_its_first_deposit():
    declared = [
        ArtifactType("plan", "Plan", group="framing"),
        ArtifactType("extra", "Extra", group="framing", optional=True),
        ArtifactType("shots", "Shots", group="proof"),
        ArtifactType("notes", "Notes"),
    ]
    found = shelves([held(4, "gone"), held(2, "shots"), held(3, "gone")], {}, declared)
    assert {g: [(t, len(vs)) for t, vs in ts] for g, ts in found.items()} == {
        "framing": [("plan", 0)],
        "proof": [("shots", 1)],
        "": [("notes", 0), ("gone", 1)],
    }  # every type declared, but the optional one with nothing yet; one no longer declared after, with no category
    assert [t for t, _ in shelves([held(5, "extra")], {}, declared)["framing"]] == ["plan", "extra"]


def test_536_shelves_an_optional_type_is_shelved_with_no_version_once_a_demand_names_it():
    declared = [ArtifactType("plan", "Plan", group="framing"), ArtifactType("extra", "Extra", group="framing", optional=True)]
    assert [t for t, _ in shelves([], {}, declared)["framing"]] == ["plan"]
    assert shelves([], {}, declared, named=["extra"])["framing"] == [("plan", []), ("extra", [])]
    assert [t for t, _ in shelves([], {}, declared, named=["gone"])["framing"]] == ["plan"]  # a name no type declares shelves nothing


@pytest.mark.parametrize(
    ("name", "limit", "said"), [("a.mmd", MERMAID_MAX, "Mermaid"), ("a.svg", SVG_MAX, "SVG"), ("A.SVG", SVG_MAX, "SVG")]
)
def test_a_diagram_is_bounded_to_the_byte(name, limit, said):
    diagram(name, limit)
    with pytest.raises(DomainError) as e:
        diagram(name, limit + 1)
    assert (e.value.code, name in e.value.why, said in e.value.why) == ("DIAGRAM", True, True)


def test_a_file_that_is_no_diagram_has_no_limit():
    diagram("a.png", 2_000_000)
    diagram("notes.md", 2_000_000)
    diagram("mmd", 2_000_000)  # a name with no extension


_ASK = "[[questions]]\nid = 'a'\ntext = 't'\ncontext = 'c'\noptions = [{id='x',label='X'},{id='y',label='Y'}]\n"


def test_a_background_is_kept_as_markdown_and_stripped():
    [q] = questionnaire(_ASK + 'background = """\n# Titre\n\nUn paragraphe.\n\n- un\n- deux\n"""')
    assert q.background == "# Titre\n\nUn paragraphe.\n\n- un\n- deux"


def test_a_question_has_no_background_unless_it_is_given():
    [q] = questionnaire(_ASK)
    assert q.background == ""


def test_a_background_is_bounded_and_refused_with_its_place():
    [q] = questionnaire(_ASK + f"background = '{'x' * BACKGROUND_MAX}'")
    assert len(q.background) == BACKGROUND_MAX
    with pytest.raises(DomainError) as e:
        questionnaire(_ASK + f"background = '{'x' * (BACKGROUND_MAX + 1)}'")
    assert e.value.code == "QUESTIONNAIRE" and "questions[0].background" in e.value.why


def test_a_background_that_is_not_text_is_refused():
    with pytest.raises(DomainError) as e:
        questionnaire(_ASK + "background = 3")
    assert e.value.code == "QUESTIONNAIRE" and "questions[0].background" in e.value.why


def test_an_unknown_key_lists_background_among_the_known_ones():
    with pytest.raises(DomainError) as e:
        questionnaire(_ASK + "voir = 1")
    assert "background" in e.value.why


def test_a_background_is_held_as_it_was_deposited_and_a_line_from_before_reads_without_one():
    [q] = questionnaire(_ASK + "background = '# Plus large'")
    d = held_row("questions", "q.toml", "", "", True, content(Deposit("questions", "q.toml", (q,))), "", "")
    assert d.questions[0].background == "# Plus large"
    old = json.dumps({"questions": [{"id": "a", "text": "t", "options": [["x", "X"], ["y", "Y"]], "context": "c"}]})
    [r] = held_row("questions", "q.toml", "", "", True, old, "", "").questions
    assert (r.background, r.context) == ("", "c")


def test_a_view_of_a_questionnaire_carries_the_background_of_each_question():
    wide, plain = questionnaire(_ASK + "background = '# Plus large'\n" + _ASK.replace("'a'", "'b'"))
    a = Artifact(2, "t", Caller("engine", "x"), "q.toml", Deposit("questions", "q.toml", (wide, plain), interactive=True))
    view = ArtifactView.of(a, "Questions", {}, {}, [])
    assert [q.background for q in view.questions] == ["# Plus large", ""]


# ---- the context: required, and bounded


@pytest.mark.parametrize("context", [None, "   ", "x" * (CONTEXT_MAX + 1)], ids=["absent", "blank", "too-long"])
def test_a_question_without_a_usable_context_is_refused_with_its_place(ask, context):
    with pytest.raises(DomainError) as e:
        questionnaire(ask() + ask("b", context=context))
    assert e.value.code == "QUESTIONNAIRE" and "questions[1].context" in e.value.why


def test_a_context_of_the_bound_exactly_is_kept(ask):
    [q] = questionnaire(ask(context="x" * CONTEXT_MAX))
    assert len(q.context) == CONTEXT_MAX


def test_a_line_from_before_reads_with_a_blank_or_a_long_context(ask):
    for context in ("", "x" * (CONTEXT_MAX + 1)):
        old = json.dumps({"questions": [{"id": "a", "text": "t", "options": [["x", "X"], ["y", "Y"]], "context": context}]})
        [r] = held_row("questions", "q.toml", "", "", True, old, "", "").questions
        assert r.context == context


# ---- the title reads alone: no number in front of it


@pytest.mark.parametrize(
    ("title", "refused"),
    [
        ("Q1. Faut-il garder la colonne ?", True),
        ("2) Faut-il garder la colonne ?", True),
        ("S1 \u2013 on garde ?", True),
        ("Q12: Quelle borne ?", True),
        ("v2 : quelle borne ?", True),  # the pattern does not tell a version from a number: accepted as it is
        ("2026 : quelle borne ?", False),
        ("Faut-il garder la colonne ?", False),
    ],
)
def test_a_title_with_a_number_in_front_is_refused_with_its_place(ask, title, refused):
    text = ask() + ask("b") + ask("c", text=title)
    if not refused:
        assert questionnaire(text)[2].text == title
        return
    with pytest.raises(DomainError) as e:
        questionnaire(text)
    assert e.value.code == "QUESTIONNAIRE" and "questions[2].text" in e.value.why and "pas de numéro en tête" in e.value.why


@pytest.mark.proves("507:C4")
def test_a_video_is_told_by_its_first_bytes():
    assert all(
        is_video(h) for h in (b"\0\0\0\x18ftypisom", b"\0\0\0\x18ftypmp42", b"\x1a\x45\xdf\xa3" + b"\0" * 8)
    )  # an MP4 of any brand but QuickTime's, a WebM (EBML)
    assert not any(
        is_video(h) for h in (b"\0\0\0\x14ftypqt  ", b"\x89PNG\r\n\x1a\n" + b"0" * 8, b"RIFF\0\0\0\0AVI LIST", b"ftyp", b"")
    )  # a MOV, a PNG, an AVI, a head too short


@pytest.mark.proves("507:C5")
@pytest.mark.parametrize("name", ["a.webm", "a.mp4", "A.MP4", "a.mov", "a.m4v", "a.ogv"])
def test_a_video_is_bounded_to_the_byte(name):
    video(name, VIDEO_MAX)
    assert VIDEO_MAX == 50_000_000
    with pytest.raises(DomainError) as e:
        video(name, VIDEO_MAX + 1)
    assert (e.value.code, name in e.value.why, "50 Mo" in e.value.why) == ("VIDEO", True, True)


@pytest.mark.proves("507:C5")
def test_a_file_that_is_no_video_has_no_video_limit():
    video("a.png", 60_000_000)
    video("webm", 60_000_000)  # a name with no extension


@pytest.mark.proves("518:C4")
def test_a_form_says_what_it_allows_and_a_recipe_use_is_written_once():
    uses = {name: f.recipe for name, f in FORMS.items()}
    assert uses == {
        "file": "produces",
        "questionnaire": "",
        "link": "merges",
        "captures": "produces",
        "prototype": "",
        "dag": "",
        "server": "serves",
    }
    assert [n for n, f in FORMS.items() if f.deposit == "address"] == ["link"]
    assert [n for n, f in FORMS.items() if f.deposit == "commit"] == ["server"]
    assert [n for n, f in FORMS.items() if f.shots] == ["captures"]
    assert [n for n, f in FORMS.items() if f.text] == ["file"]
    assert [n for n, f in FORMS.items() if not f.commented] == ["questionnaire"]
    assert undeclared(True) == "link"
    assert undeclared(False) == "file"


def test_an_answer_is_kept_while_its_question_s_print_does_not_change():
    from debussy.artifact.model import Question

    def ask(text="Quel tri ?", after=None, context=""):
        return Question("sort", text, (("a", "A"), ("b", "B")), context=context, after=after)

    one, same, helped, reworded, branched = [ask()], [ask()], [ask(context="Autre.")], [ask("Quel ordre ?")], [ask(after=("x", "y"))]
    given = {"sort": (1, "a", "ANSWER")}
    assert answers_kept([(1, one), (2, same)], given) == {"sort": "ANSWER"}
    assert answers_kept([(1, one), (2, helped)], given) == {"sort": "ANSWER"}  # its helps are not in its print
    assert answers_kept([(1, one), (2, reworded)], given) == {}
    assert answers_kept([(1, one), (2, branched)], given) == {}
    assert answers_kept([(1, one), (2, same), (3, reworded)], {"sort": (2, "a", "LAST")}) == {}
    assert answers_kept([(1, one), (2, same), (3, helped)], {"sort": (2, "a", "LAST")}) == {"sort": "LAST"}  # the last one stands
    assert answers_kept([], given) == {}
