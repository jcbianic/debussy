"""The module Artefact's rules of form, through its interface (ADR 0060): a questionnaire read and checked whole, which of its
questions are asked, what an image starts with, a link's address."""

import pytest

from debussy.artifact import Artifact, ArtifactType, applicable, shelves, versions
from debussy.artifact.model import (
    MERMAID_MAX,
    SVG_MAX,
    Deposit,
    checked_url,
    diagram,
    is_image,
    questionnaire,
)  # the forms' rules, behind `Artifacts.prepare`
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError


@pytest.mark.parametrize(
    ("text", "where"),
    [
        ("titre = 'x'", "clé inconnue 'titre'"),
        ("questions = []", "au moins une question"),
        ("[[questions]]\nid = 'A'\ntext = 't'\noptions = [{id='a',label='A'},{id='b',label='B'}]", "questions[0].id"),
        ("[[questions]]\nid = 'a'\ntext = ''\noptions = [{id='a',label='A'},{id='b',label='B'}]", "questions[0].text"),
        ("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='a',label='A'}]", "questions[0].options"),
        ("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='a',label='A'},{id='b'}]", "questions[0].options[1]"),
        ("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='a',label='A'},{id='a',label='B'}]", "même id"),
        ("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='a',label='A'},{id='b',label='B'}]\nrecommend = 'c'", "recommend"),
        ("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='a',label='A'},{id='b',label='B'}]\nwhy = 3", "questions[0].why"),
        ("[[questions]]\nid = 'a'\ntext = 't'\nvoir = 1\noptions = []", "questions[0].voir"),
        ("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='a',label='A'},{id='b',label='B'}]\n" * 2, "a est posée deux fois"),
        ("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='a',label='A'},{id='b',label='B'}]\n" * 21, "20 questions au plus"),
    ],
)
def test_a_questionnaire_mistake_is_refused_with_its_place(text, where):
    with pytest.raises(DomainError) as e:
        questionnaire(text)
    assert e.value.code == "QUESTIONNAIRE" and where in e.value.why


def test_a_question_says_its_options_label():
    [q] = questionnaire("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='x',label='X'},{id='y',label='Y'}]")
    assert (q.option("y"), q.option("z"), q.context, q.recommend) == ("Y", None, "", "")


def _plain(*lines):
    base = "[[questions]]\nid = '{0}'\ntext = 't'\noptions = [{{id='x',label='X'}},{{id='y',label='Y'}}]\n"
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


# ---- versions: one rule, on the places of the owner's journal


def held(place, type="shots", token="", commit=""):
    return Artifact(place, "t", Caller("engine", "x"), f"f{place}", Deposit(type, f"f{place}", set=token, commit=commit))


def shape(found):
    return {t: [([a.place for a in v.artifacts], v.closed) for v in vs] for t, vs in found.items()}


def test_a_version_is_one_token_and_a_seal_closes_it():
    found = versions([held(2, token="a"), held(3, token="a"), held(5, token="b"), held(7, token="b")], {6: ("shots",)})
    assert shape(found) == {"shots": [([2, 3], 0), ([5], 6), ([7], 0)]}


def test_captures_at_one_commit_are_one_version_whatever_their_tokens():
    found = versions([held(2, token="a", commit="c1"), held(3, token="b", commit="c1"), held(4, token="c", commit="c2")], {})
    assert shape(found) == {"shots": [([2, 3], 0), ([4], 0)]}


def test_a_deposit_from_before_the_tokens_joins_the_open_version():
    assert shape(versions([held(2, token="a"), held(3), held(4)], {})) == {"shots": [([2, 3, 4], 0)]}


def test_a_seal_closes_only_its_types_and_again_a_closed_version_at_its_own_place():
    found = versions([held(2, "a"), held(3, "b")], {1: ("a",), 4: ("a",), 5: ("a", "c")})
    assert shape(found) == {"a": [([2], 5)], "b": [([3], 0)]}  # a seal before any deposit closes nothing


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
