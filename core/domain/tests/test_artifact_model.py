"""The module Artefact's rules of form, through its interface (ADR 0060): a questionnaire read and checked whole, which of its
questions are asked, what an image starts with, a link's address."""

import pytest

from debussy.artifact import applicable, checked_url, is_image, questionnaire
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
