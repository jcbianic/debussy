"""The site's build (site/src/build.py) refuses a page that is wrong, and does so on every pull request, not only at publication.

The build reasons in pages: each one has a policy (what it may and must contain), and `check_site` reads the pages together (links,
anchors, the French dictionary). Each guard is shown to bite on a seeded page. The words the guards refuse are built by
concatenation or reversed, so that the repository's own greps do not find them here.
"""

import importlib.util
import json
import re
from html import unescape
from pathlib import Path
from typing import Any

import pytest

SRC = Path(__file__).resolve().parents[2] / "site" / "src"
spec = importlib.util.spec_from_file_location("site_build", SRC / "build.py")
assert spec is not None
assert spec.loader is not None
build: Any = importlib.util.module_from_spec(spec)  # a script, not a package: loaded by its path
spec.loader.exec_module(build)

HOME = build.POLICY["index.html"]
NOT_FOUND = build.POLICY["404.html"]
BANNED_WORD = build.BANNED[0]  # a retired word, read from the page's own list (stored reversed there, so greps do not find it)


def home(body: str = "") -> Any:
    html = (
        f'<p>{body}</p><pre id="cmd-install"><code>{build.INSTALL}</code></pre>'
        f'<pre id="cmd-prompt"><code>{build.prompt_html(build.PROMPT)}</code></pre>' + "".join(build.SHARE)
    )
    return build.Page("index.html", html, HOME)


@pytest.mark.proves("324:C1")
def test_build_writes_the_home_page_the_404_the_doc_pages_and_the_share_image(tmp_path):
    build.build(tmp_path)
    assert {p.name for p in tmp_path.iterdir()} == {"index.html", "404.html", "og.png", "docs", "media"}


@pytest.mark.proves("324:C1")
def test_a_clean_seeded_page_passes():
    build.check(home("Hello."))


@pytest.mark.parametrize(
    ("what", "body"),
    [
        ("a request", "<script>fetch('x')</script>"),
        ("the agent's name", "Ask " + "Claude" + " Code."),
        ("a retired word", BANNED_WORD),
        ("a remote url", '<a href="https://example.org/x">x</a>'),
    ],
)
@pytest.mark.proves("324:C1")
def test_check_refuses_a_page_that_is_wrong(what, body):
    with pytest.raises(AssertionError):
        build.check(home(body))


@pytest.mark.proves("324:C1")
def test_check_refuses_a_page_over_350_kb():
    with pytest.raises(AssertionError):
        build.check(home("x" * (350 * 1024)))


def test_check_refuses_the_install_command_where_the_policy_gives_none():
    page = build.Page("docs/x/index.html", f"<p>{build.INSTALL}</p>", build.Policy())
    with pytest.raises(AssertionError):
        build.check(page)


def test_check_refuses_the_install_command_a_third_time_on_the_home_page():
    page = home()
    third = build.Page(page.path, page.html + build.INSTALL, page.policy)
    with pytest.raises(AssertionError):
        build.check(third)


@pytest.mark.proves("324:C1")
def test_the_agent_may_be_named_in_the_requirements_of_the_home_page_only():
    needs = '<section class="section needs-s" id="needs"><p>' + "Claude" + " Code</p></section>"
    build.check(home(needs))


@pytest.mark.proves("324:C2")
def test_the_404_may_link_by_absolute_path_and_must_not_carry_the_share_tags():
    page = build.Page("404.html", f'<a href="{build.BASE_PATH}">back</a>', NOT_FOUND)
    build.check(page)
    with pytest.raises(AssertionError):
        build.check(build.Page("404.html", page.html + build.SHARE[0], NOT_FOUND))


def doc(path: str, body: str) -> Any:
    return build.Page(path, body, build.Policy())


@pytest.mark.proves("324:C2")
def test_check_site_accepts_links_that_lead_to_a_page_and_an_anchor():
    a = doc("index.html", '<a href="docs/x/index.html#top">x</a><a href="#here" id="here">y</a>')
    b = doc("docs/x/index.html", '<h1 id="top">x</h1><a href="../../index.html#here">home</a>')
    build.check_site([a, b], {})


@pytest.mark.proves("324:C2")
def test_check_site_refuses_a_link_to_a_page_that_is_absent():
    a = doc("index.html", '<a href="docs/missing/index.html">x</a>')
    with pytest.raises(AssertionError, match="missing"):
        build.check_site([a], {})


@pytest.mark.proves("324:C2")
def test_check_site_refuses_an_anchor_that_is_absent():
    a = doc("index.html", '<a href="docs/x/index.html#nope">x</a>')
    b = doc("docs/x/index.html", '<h1 id="top">x</h1>')
    with pytest.raises(AssertionError, match="nope"):
        build.check_site([a, b], {})


@pytest.mark.proves("324:C2")
def test_check_site_refuses_a_same_page_anchor_that_is_absent():
    with pytest.raises(AssertionError, match="nope"):
        build.check_site([doc("index.html", '<a href="#nope">x</a>')], {})


@pytest.mark.proves("324:C2")
def test_check_site_reads_the_links_inside_french_values_too():
    a = doc("index.html", '<p data-t="k">x</p>')
    with pytest.raises(AssertionError, match="gone"):
        build.check_site([a], {"k": 'voir <a href="gone/index.html">ici</a>'})


@pytest.mark.proves("324:C2")
def test_check_site_refuses_an_absolute_path_link_except_on_the_404():
    with pytest.raises(AssertionError):
        build.check_site([doc("index.html", '<a href="/x">x</a>')], {})
    build.check_site([build.Page("404.html", '<a href="/debussy/">x</a>', NOT_FOUND)], {})


@pytest.mark.proves("324:C7")
def test_check_site_refuses_a_key_without_a_french_text():
    with pytest.raises(AssertionError, match="lonely"):
        build.check_site([doc("index.html", '<p data-t="lonely">x</p>')], {})
    with pytest.raises(AssertionError, match="lonely"):
        build.check_site([doc("index.html", '<p data-ta="title:lonely" title="x">x</p>')], {})


@pytest.mark.proves("324:C7")
def test_check_site_refuses_a_french_text_no_page_uses():
    with pytest.raises(AssertionError, match="orphan"):
        build.check_site([doc("index.html", "<p>x</p>")], {"orphan": "x"})


@pytest.mark.proves("324:C2", "324:C7")
def test_the_real_site_is_consistent(tmp_path):
    """Every page built, every key translated, no translation orphaned: `build()` raises otherwise."""
    build.build(tmp_path)
    fr = json.loads((SRC / "fr.json").read_text(encoding="utf-8"))
    assert "meta" in fr


def test_the_script_of_a_page_carries_only_the_keys_it_uses(tmp_path):
    page = build.Page("p.html", '<p data-t="a">x</p>', build.Policy())
    script = build.page_script(page, {"a": "A", "b": "B</script>"}, "")
    assert '"a"' in script
    assert '"b"' not in script
    escaped = build.page_script(build.Page("p.html", '<p data-t="b">x</p>', build.Policy()), {"b": "B</script>"}, "")
    assert "</script>" not in escaped
    assert "<\\/script>" in escaped


# ============ T2: the Concepts page and the doc guards ============

REPO_ROOT = SRC.parents[1]
CONCEPTS = "docs/concepts/index.html"
AVOIDED = "orches" + "trator"  # a word the glossary retires, built by concatenation so that the core's greps do not find it here


def built(tmp_path: Path) -> dict[str, str]:
    build.build(tmp_path)
    return {str(p.relative_to(tmp_path)): p.read_text(encoding="utf-8") for p in tmp_path.rglob("*.html")}


def concepts_page(body: str, **policy: Any) -> Any:
    return build.Page(CONCEPTS, f"<main>{body}</main>", build.Policy(translated=True, **policy))


@pytest.mark.proves("324:C1")
def test_build_writes_the_concepts_page(tmp_path):
    assert CONCEPTS in built(tmp_path)


@pytest.mark.proves("324:C4")
def test_concepts_has_its_anchored_concepts_each_with_a_definition_a_rubric_and_an_example(tmp_path):
    html = built(tmp_path)[CONCEPTS]
    assert {"board", "card", "agent"} <= set(build.IDS.findall(html))
    sections = re.findall(r'<section class="concept" id="(\w+)".*?</section>', html, re.S)
    assert {"board", "card", "agent"} <= set(sections)
    for m in re.finditer(r'<section class="concept" id="(\w+)".*?</section>', html, re.S):
        section = m.group(0)
        assert 'class="concept__def"' in section, m.group(1)
        assert "concept__do" in section, m.group(1)
        assert 'class="file"' in section or 'class="card"' in section, m.group(1)


@pytest.mark.proves("324:C3")
def test_the_home_page_links_to_concepts_and_concepts_links_back_home(tmp_path):
    pages = built(tmp_path)
    assert 'href="docs/concepts/index.html"' in pages["index.html"]
    assert 'href="../../index.html"' in pages[CONCEPTS]


@pytest.mark.proves("324:C3")
def test_the_doc_bar_marks_the_page_being_read_and_the_pager_leads_home(tmp_path):
    html = built(tmp_path)[CONCEPTS]
    assert re.search(
        r'<a [^>]*aria-current="page"[^>]*href="index.html"|<a [^>]*href="[^"]*concepts/index.html"[^>]*aria-current="page"', html
    )
    assert 'class="pager"' in html


@pytest.mark.proves("324:C7")
def test_a_doc_page_refuses_a_text_that_is_not_translated():
    with pytest.raises(AssertionError, match="translated"):
        build.check(concepts_page("<p>Hello there.</p>"))
    build.check(concepts_page('<p data-t="k">Hello there.</p>'))
    build.check(concepts_page('<pre translate="no">model = "x"</pre>'))


@pytest.mark.proves("324:C7")
def test_a_doc_page_refuses_a_label_that_is_not_translated():
    with pytest.raises(AssertionError, match="translated"):
        build.check(concepts_page('<a href="#x" aria-label="Go">.</a>'))
    with pytest.raises(AssertionError, match="translated"):
        build.check(concepts_page('<a href="#x" title="Go">.</a>'))
    build.check(concepts_page('<a href="#x" data-ta="aria-label:go" aria-label="Go">.</a>'))


@pytest.mark.proves("324:C5")
def test_a_doc_page_refuses_a_word_it_must_avoid_in_its_text_but_not_in_an_attribute():
    with pytest.raises(AssertionError, match="avoid"):
        build.check(concepts_page(f'<p data-t="k">The {AVOIDED}s work.</p>'))
    with pytest.raises(AssertionError, match="avoid"):
        build.check(concepts_page('<p data-t="k">A Ticket.</p>'))
    build.check(concepts_page('<div role="group" data-ta="aria-label:k" aria-label="A ticket"><p data-t="k">Clean.</p></div>'))
    build.check(concepts_page('<div role="group"><p data-t="k">Clean.</p></div>'))


@pytest.mark.proves("324:C5")
def test_check_site_refuses_a_word_to_avoid_in_the_french_text_of_a_doc_page():
    page = concepts_page('<p data-t="k">Clean.</p>')
    with pytest.raises(AssertionError, match="avoid"):
        build.check_site([page], {"k": "Une tâche"})
    with pytest.raises(AssertionError, match="avoid"):
        build.check_site([page], {"k": "Le rôle"})
    build.check_site([page], {"k": "Une carte"})


@pytest.mark.proves("324:C4")
def test_a_doc_page_is_capped_at_1000_english_words_pre_included():
    def page(n: int) -> Any:
        return concepts_page(f'<p data-t="k">{"w " * (n - 3)}</p><pre translate="no">a b c</pre>', max_words=1000)

    build.check(page(1000))
    with pytest.raises(AssertionError, match="words"):
        build.check(page(1001))


def excerpt_lines(html: str, section: str, fr: dict[str, str]) -> list[str]:
    """The lines of the <pre> of a section, rendered with the French values (the original labels), tags dropped."""
    block = re.search(rf'<section class="concept" id="{section}".*?</section>', html, re.S)
    assert block
    pre_match = re.search(r"<pre[^>]*>(.*?)</pre>", block.group(0), re.S)
    assert pre_match
    pre = pre_match.group(1)
    pre = re.sub(r'<span[^>]*data-t="([^"]+)"[^>]*>.*?</span>', lambda m: fr[m.group(1)], pre, flags=re.S)
    return unescape(re.sub(r"<[^>]+>", "", pre)).replace(chr(0x202F), " ").splitlines()


@pytest.mark.parametrize(
    ("section", "source"),
    [
        ("board", "docs/examples/self.toml"),
        ("artifact", "docs/examples/self.toml"),
        ("agent", "core/domain/debussy/agent/templates/card-handler.toml"),
    ],
)
@pytest.mark.proves("324:C4")
def test_each_excerpt_is_the_real_file_line_for_line_in_order(tmp_path, section, source):
    html = built(tmp_path)[CONCEPTS]
    fr = json.loads((SRC / "fr.json").read_text(encoding="utf-8"))
    real = [line.rstrip() for line in (REPO_ROOT / source).read_text(encoding="utf-8").splitlines()]
    at = 0
    for line in excerpt_lines(html, section, fr):
        if not line.strip() or "…" in line:
            continue
        assert line.rstrip() in real[at:], f"{section}: not in {source}, after line {at}: {line!r}"
        at = real.index(line.rstrip(), at) + 1


@pytest.mark.proves("386:C1")
def test_the_share_image_says_the_home_pages_title_and_promise():
    body = (REPO_ROOT / "site/src/body-1.html").read_text(encoding="utf-8")
    og = (REPO_ROOT / "site/src/og.html").read_text(encoding="utf-8")
    for key in ("h1a", "h1b", "promise"):
        found = re.search(rf'data-t="{key}">(.*?)</', body, re.S)
        assert found, f"body-1.html has no {key}"
        text = found.group(1)
        assert text in og, f"og.html does not say the home page's {key}: {text!r}"


@pytest.mark.proves("386:C1")
def test_the_share_image_is_english_and_no_longer_says_the_old_slogan():
    og = (REPO_ROOT / "site/src/og.html").read_text(encoding="utf-8")
    fr = json.loads((REPO_ROOT / "site/src/fr.json").read_text(encoding="utf-8"))
    for key in ("h1a", "h1b", "promise"):
        assert fr[key] not in og, f"og.html carries the French {key}: the image is English"
    for old in ("Focus your attention", "on what matters.", "Direct a team of code agents"):
        assert old not in og, f"og.html still says the old slogan: {old!r}"
    assert "Concentrez" not in fr["h1a"]


def words(text: str) -> int:
    return len(re.sub(r"<[^>]+>", " ", text).replace("~", " ").split())


def home_texts() -> dict[str, dict[str, str]]:
    body = (REPO_ROOT / "site/src/body-1.html").read_text(encoding="utf-8")
    body += (REPO_ROOT / "site/src/body-2.html").read_text(encoding="utf-8")
    fr = json.loads((REPO_ROOT / "site/src/fr.json").read_text(encoding="utf-8"))
    en = dict(re.findall(r'data-t="(\w+)">(.*?)</', body, re.S))
    return {"en": en, "fr": fr}


@pytest.mark.proves("386:C1")
@pytest.mark.parametrize("lang", ["en", "fr"])
def test_the_top_of_the_page_is_short_a_two_line_title_and_a_one_sentence_sub_title(lang):
    texts = home_texts()[lang]
    assert words(texts["h1a"]) <= 5 and words(texts["h1b"]) <= 5
    promise = re.sub(r"<[^>]+>", "", texts["promise"]).strip()
    assert words(promise) <= 16, promise
    assert re.search(r"[.!?]", promise.rstrip(".!?")) is None, f"more than one sentence: {promise!r}"


@pytest.mark.proves("386:C1")
def test_the_french_title_fits_two_lines_of_the_pixel_font():
    fr = home_texts()["fr"]
    assert len(fr["h1a"]) <= 16 and len(fr["h1b"]) <= 16, (fr["h1a"], fr["h1b"])


@pytest.mark.proves("386:C3")
@pytest.mark.parametrize("lang", ["en", "fr"])
def test_each_pillar_is_short_a_promise_and_a_proof(lang):
    texts = home_texts()[lang]
    for n in PILLARS:
        assert words(texts[f"{n}_h"]) <= 9, texts[f"{n}_h"]
        assert words(texts[f"{n}_a"]) <= 22, texts[f"{n}_a"]
        assert words(texts[f"{n}_b"]) <= 26, texts[f"{n}_b"]
        assert "reproduc" not in " ".join(texts[f"{n}_{part}"] for part in "hab").lower()


@pytest.mark.proves("386:C3")
def test_the_french_pillars_use_no_jargon():
    fr = home_texts()["fr"]
    said = " ".join(fr[f"{n}_{part}"] for n in PILLARS for part in "hab")
    assert not re.search(r"handler|toml|template|quota pacing", said, re.I)


PILLARS = ["file", "drive", "gate", "view", "kept"]


def pillars_section(tmp_path: Path) -> str:
    html = built(tmp_path)["index.html"]
    found = re.search(r'<section class="section pillars" id="pillars".*?</section>', html, re.S)
    assert found, "the home page has no section #pillars"
    return found.group(0)


@pytest.mark.proves("386:C3")
def test_the_home_page_says_its_five_pillars_in_order(tmp_path):
    section = pillars_section(tmp_path)
    assert re.findall(r'<h2[^>]*>.*?data-t="(\w+)"', section, re.S) == ["pillars_h"]
    items = re.findall(r"<li class=\"pillar[^\"]*\">(.*?)</li>", section, re.S)
    assert [re.findall(r'data-t="(\w+)"', item) for item in items] == [[f"{n}_h", f"{n}_a", f"{n}_b"] for n in PILLARS]
    fr = json.loads((REPO_ROOT / "site/src/fr.json").read_text(encoding="utf-8"))
    texts = [re.sub(r"<[^>]+>", " ", section)] + [re.sub(r"<[^>]+>", " ", fr[k]) for k in build.page_keys(section)]
    assert not build.AVOID.findall(" ".join(texts))


@pytest.mark.proves("386:C6")
def test_every_key_of_the_pillars_is_cited_in_its_section_of_the_traceability(tmp_path):
    keys = build.page_keys(pillars_section(tmp_path))
    trace = (REPO_ROOT / "site" / "traceabilite.md").read_text(encoding="utf-8")
    section = re.search(r"^## Cinq piliers\n(.*?)(?=^## |\Z)", trace, re.S | re.M)
    assert section, "traceabilite.md has no section « Cinq piliers »"
    missing = sorted(k for k in keys if f"`{k}`" not in section.group(1))
    assert not missing, f"keys not cited in traceabilite.md: {missing}"


@pytest.mark.proves("324:C8")
def test_every_key_of_the_concepts_page_is_cited_in_its_section_of_the_traceability(tmp_path):
    html = built(tmp_path)[CONCEPTS]
    keys = build.page_keys(html)
    trace = (REPO_ROOT / "site" / "traceabilite.md").read_text(encoding="utf-8")
    section = re.search(r"^## Docs · Concepts\n(.*?)(?=^## |\Z)", trace, re.S | re.M)
    assert section, "traceabilite.md has no section « Docs · Concepts »"
    missing = sorted(k for k in keys if f"`{k}`" not in section.group(1))
    assert not missing, f"keys not cited in traceabilite.md: {missing}"


def concepts_section(html: str, name: str) -> str:
    m = re.search(rf'<section class="concept" id="{name}".*?</section>', html, re.S)
    assert m, name
    return m.group(0)


@pytest.mark.proves("384:C3")
def test_concepts_reads_agent_card_artifact_board_in_its_toc_and_its_body(tmp_path):
    html = built(tmp_path)[CONCEPTS]
    order = ["agent", "card", "artifact", "board"]
    assert re.findall(r'<section class="concept" id="(\w+)"', html) == order
    toc = re.search(r'<nav class="toc".*?</nav>', html, re.S)
    assert toc
    assert re.findall(r'href="(#\w+)"', toc.group(0)) == [f"#{n}" for n in order]


@pytest.mark.proves("384:C1")
def test_the_artifact_section_is_whole_and_the_page_keeps_under_1000_words(tmp_path):
    html = built(tmp_path)[CONCEPTS]
    section = concepts_section(html, "artifact")
    assert 'class="concept__def"' in section
    assert "concept__do" in section
    assert 'class="file"' in section
    assert build.Reader(html).words <= 1000


@pytest.mark.proves("384:C5")
def test_concepts_points_to_a_concept_by_its_anchor_never_above_or_below(tmp_path):
    html = built(tmp_path)[CONCEPTS]
    fr = json.loads((SRC / "fr.json").read_text(encoding="utf-8"))
    main = re.search(r"<main.*?</main>", html, re.S)
    assert main
    assert not re.search(r"\b(above|below)\b", re.sub(r"<[^>]+>", " ", main.group(0)))
    for key in build.page_keys(html):
        assert not re.search(r"ci-dessus|ci-dessous", fr.get(key, "")), key


@pytest.mark.proves("384:C5")
def test_no_concepts_text_points_back_to_an_example_by_calling_it_the_same_file(tmp_path):
    html = built(tmp_path)[CONCEPTS]
    fr = json.loads((SRC / "fr.json").read_text(encoding="utf-8"))
    main = re.search(r"<main.*?</main>", html, re.S)
    assert main
    assert not re.search(r"\bthe same (file|example)\b", re.sub(r"<[^>]+>", " ", main.group(0)), re.I)
    for key in build.page_keys(html):
        assert not re.search(r"\bl[ea] m[êe]me (fichier|exemple)\b", fr.get(key, ""), re.I), key


@pytest.mark.proves("384:C6")
def test_the_card_and_the_board_lead_to_the_artifact_in_both_languages(tmp_path):
    html = built(tmp_path)[CONCEPTS]
    fr = json.loads((SRC / "fr.json").read_text(encoding="utf-8"))
    for key in ("k_has2", "b_do2"):
        span = re.search(rf'<span data-t="{key}">(.*?)</span>', html, re.S)
        assert span and 'href="#artifact"' in span.group(1), key
        assert 'href="#artifact"' in fr[key], key


@pytest.mark.proves("384:C7")
def test_each_key_card_384_wrote_on_concepts_is_traced_held_with_its_source(tmp_path):
    html = built(tmp_path)[CONCEPTS]
    trace = (REPO_ROOT / "site" / "traceabilite.md").read_text(encoding="utf-8")
    section = re.search(r"^## Docs · Concepts\n(.*?)(?=^## |\Z)", trace, re.S | re.M)
    assert section
    d_keys = [k for k in build.page_keys(html) if k.startswith("d_")]
    assert len(d_keys) >= 10
    keys = [*d_keys, "c_artifact", "anchor_artifact", "c_lede", "doc_concepts_meta", "k_has2", "b_do2", "a_ex_read"]
    for key in keys:
        row = next((r for r in section.group(1).splitlines() if r.startswith(f"| `{key}` ")), None)
        assert row, key
        cells = [c.strip() for c in row.strip("|").split("|")]
        assert "Gloss." in cells[2] or "ADR" in cells[2] or "self.toml" in cells[2], key
        assert cells[3] == "tenue", key


# ============ T3: Get started, and the home page's way to it ============

GET_STARTED = "docs/get-started/index.html"


@pytest.mark.proves("324:C1")
def test_build_writes_the_get_started_page(tmp_path):
    assert GET_STARTED in built(tmp_path)


def test_get_started_shows_the_install_command_once(tmp_path):
    assert built(tmp_path)[GET_STARTED].count(build.INSTALL) == 1


def test_get_started_has_seven_steps_in_order(tmp_path):
    html = built(tmp_path)[GET_STARTED]
    assert re.findall(r'<li class="step" id="(step-\d)"', html) == [f"step-{n}" for n in range(1, 8)]


@pytest.mark.proves("324:C3")
def test_the_home_page_leads_to_get_started_with_a_primary_button_beside_the_readme(tmp_path):
    html = built(tmp_path)["index.html"]
    assert re.search(r'<a class="btn btn--primary" href="docs/get-started/index\.html"[^>]*>', html)
    assert re.search(
        r'<a class="btn btn--ghost" href="[^"]*#start-a-new-instance"[^>]*><span data-t="call_readme">Read the README</span></a>', html
    )


@pytest.mark.proves("324:C3")
def test_the_two_doc_pages_lead_to_each_other_and_home(tmp_path):
    pages = built(tmp_path)
    assert 'href="../get-started/index.html"' in pages[CONCEPTS]
    assert 'href="../concepts/index.html"' in pages[GET_STARTED]
    assert 'href="../../index.html"' in pages[GET_STARTED]
    assert 'href="../../index.html#needs"' in pages[GET_STARTED]  # step 1 points to the requirements, it does not copy them


def test_each_concept_reference_of_get_started_aims_at_a_concept_that_exists(tmp_path):
    pages = built(tmp_path)
    anchors = set(re.findall(r'href="\.\./concepts/index\.html#(\w+)"', pages[GET_STARTED]))
    assert anchors == {"board", "card", "agent"}
    assert anchors <= set(build.IDS.findall(pages[CONCEPTS]))


def test_the_step_titles_of_the_install_section_keep_their_text_in_one_span(tmp_path):
    """At 360 px a `code` in a flex title must not be split from its words: the text sits in one span, as in Get started."""
    html = built(tmp_path)["index.html"]
    assert re.search(r'<h3 class="step__h"><span data-t="s1h">', html)
    assert re.search(r'<h3 class="step__h"><span data-t="s2h">', html)
    assert re.search(r'<h3 class="step__h"><span data-t="s3h">', html)


def test_the_hero_offers_install_and_the_demo_as_buttons_and_an_existing_instance_as_a_link(tmp_path):
    """Card 519, variant A: Install stays the one filled button, Try the demo takes the outlined one, an existing instance a link."""
    pages = built(tmp_path)
    html = pages["index.html"]
    hero = re.search(r'<div class="title__actions" id="hero-cta">(.*?)</div>', html, re.S)
    assert hero
    actions = hero.group(1)
    buttons = re.findall(r'<a class="btn ([^"]*)" href="([^"]*)"><span data-t="(\w+)">', actions)
    assert buttons == [("btn--primary", "#install", "cta_new"), ("btn--ghost", "docs/try-the-demo/index.html", "cta_demo")]
    assert '<a href="#install" data-t="cta_existing">I already have an instance</a>' in actions
    assert "docs/try-the-demo/index.html" in pages
    assert 'href="#install" data-t="cta_top">Install<' in html
    assert re.search(r'<div class="dock" id="dock"><a [^>]*href="#install" data-t="cta_install">Install<', html)


def test_the_prompt_forks_and_draws_its_two_branches_bold_yet_copies_them_as_written():
    assert "do I start a new instance, or run an existing one" in build.PROMPT
    drawn = build.prompt_html(build.PROMPT)
    assert re.findall(r'<span class="pl__b">([^<]*)</span>', drawn) == ["If it is a new one:", "If it is an existing one:"]
    build.check(home())


def test_an_existing_instance_is_cloned_from_its_own_repository_never_the_products(tmp_path):
    """The instance lives in its own repository (debussy.toml, boards, agents); the product's repository is what Debussy develops."""
    product = build.REPO.removeprefix("https://")
    clones = re.findall(r"git clone ([^\n]*)", unescape(re.sub(r"<[^>]+>", "", built(tmp_path)["index.html"])))
    assert len(clones) == 2  # the prompt's branch, and the step by hand
    assert all(product not in line for line in clones)


def test_step_6_says_where_the_question_arrives(tmp_path):
    """The console's Home lists what waits for the Director under « To deal with » (`awaiting` of its catalogues)."""
    fr = json.loads((SRC / "fr.json").read_text(encoding="utf-8"))
    assert "To deal with" in built(tmp_path)[GET_STARTED]
    assert "À traiter" in fr["g6do"]


@pytest.mark.proves("324:C8")
def test_every_key_of_get_started_is_cited_in_its_section_of_the_traceability(tmp_path):
    keys = build.page_keys(built(tmp_path)[GET_STARTED])
    trace = (REPO_ROOT / "site" / "traceabilite.md").read_text(encoding="utf-8")
    section = re.search(r"^## Docs · Prise en main\n(.*?)(?=^## |\Z)", trace, re.S | re.M)
    assert section, "traceabilite.md has no section « Docs · Prise en main »"
    missing = sorted(k for k in keys if f"`{k}`" not in section.group(1))
    assert not missing, f"keys not cited in traceabilite.md: {missing}"


GET_STARTED = "docs/get-started/index.html"


@pytest.mark.proves("324:C3")
def test_a_command_block_of_a_doc_page_has_the_home_pages_shape(tmp_path):
    """Same blocks as the home page: the command, then its Copy button, side by side; no header row of its own to be squeezed."""
    html = built(tmp_path)[GET_STARTED]
    blocks = re.findall(r'<div class="cmd">(.*?)\n\s*</div>', html, re.S)
    assert blocks
    for block in blocks:
        assert "cmd__bar" not in block
        assert re.match(r"\s*<pre\b.*</pre>\s*<button class=\"cmd__copy\"", block, re.S)


@pytest.mark.proves("324:C3")
def test_the_doc_header_sits_above_the_doc_bar_instead_of_over_it(tmp_path):
    """The home page's header floats over its sky; on a doc page it would cover the doc bar's first tab at 360 px."""
    html = built(tmp_path)[GET_STARTED]
    assert re.search(r"\.top\s*\{[^}]*position:\s*relative", html.split("/* The doc pages")[1])


# ============ Card 327: the film of the console, on the home page ============


def film(body: str) -> Any:
    """A home page that plays the film: its one language swap, and what `body` adds."""
    return home(f'<video poster="media/console-en.jpg"><source src="media/console-en.mp4"></video><script>{build.SWAP}</script>{body}')


def test_the_home_page_may_name_the_films_files_and_swap_their_language():
    build.check(film(""))


@pytest.mark.parametrize(
    ("what", "body"),
    [
        ("a file outside the closed list", '<img src="media/other.png">'),
        ("a second swap", f"<script>{build.SWAP}</script>"),
        ("a source set from a script", "<script>v.setAttribute('src', 'x.mp4')</script>"),
        ("a source set as a property", "<script>v.src = 'x.mp4'</script>"),
    ],
)
def test_the_home_page_refuses_any_other_media(what, body):
    with pytest.raises(AssertionError):
        build.check(film(body))


def test_a_page_whose_policy_has_no_media_may_not_name_the_film():
    page = build.Page("docs/x/index.html", '<video src="media/console-en.mp4"></video>', build.Policy())
    with pytest.raises(AssertionError):
        build.check(page)


def media_copy(tmp_path: Path) -> Path:
    """The film's files, copied where check_film may spoil them."""
    media = tmp_path / "site" / "media"
    media.mkdir(parents=True)
    for m in build.MEDIA:
        (media / Path(m).name).write_bytes((SRC.parent / m).read_bytes())
    return media


def real_home() -> Any:
    fr = json.loads((SRC / "fr.json").read_text(encoding="utf-8"))
    return build.index_html(fr), fr, (SRC / "script.js").read_text(encoding="utf-8")


def test_the_films_captions_are_the_pages_at_its_chapters_times(tmp_path):
    page, fr, script = real_home()
    build.check_film(page, fr, script, media_copy(tmp_path))


def test_check_film_refuses_a_missing_file(tmp_path):
    page, fr, script = real_home()
    media = media_copy(tmp_path)
    (media / "console-fr.jpg").unlink()
    with pytest.raises(AssertionError, match="missing"):
        build.check_film(page, fr, script, media)


def test_check_film_refuses_a_caption_the_page_does_not_say(tmp_path):
    page, fr, script = real_home()
    with pytest.raises(AssertionError, match="captions"):
        build.check_film(page, {**fr, "cap3": "Autre chose"}, script, media_copy(tmp_path))


def test_check_film_refuses_a_script_without_the_swap_or_chapters_off_the_cues(tmp_path):
    page, fr, script = real_home()
    with pytest.raises(AssertionError, match="SWAP"):
        build.check_film(page, fr, script.replace(build.SWAP, ""), media_copy(tmp_path / "a"))
    moved = re.sub(r"const TOTAL = [\d.]+;", "const TOTAL = 99;", script)
    with pytest.raises(AssertionError, match="chapters"):
        build.check_film(page, fr, moved, media_copy(tmp_path))


def test_check_film_refuses_a_file_over_its_weight(tmp_path, monkeypatch):
    page, fr, script = real_home()
    monkeypatch.setattr(build, "MEDIA_MAX_BYTES", 1000)
    with pytest.raises(AssertionError, match="at most"):
        build.check_film(page, fr, script, media_copy(tmp_path))


# The doc pages after the first two: each page's keys are traced in its own section of traceabilite.md.
TRACED = {
    "docs/try-the-demo/index.html": "Docs · Essayer la démo",
    "docs/review/index.html": "Docs · Relire et décider",
    "docs/board-file/index.html": "Docs · Le fichier du board",
    "docs/artifacts/index.html": "Docs · Artefacts",
    "docs/agents/index.html": "Docs · Vos agents",
    "docs/day-to-day/index.html": "Docs · Au quotidien",
    "docs/limits/index.html": "Docs · Limites et confiance",
}


@pytest.mark.parametrize("path", sorted(TRACED))
def test_every_key_of_a_later_page_is_cited_in_its_section_of_the_traceability(tmp_path, path):
    keys = build.page_keys(built(tmp_path)[path])
    trace = (REPO_ROOT / "site" / "traceabilite.md").read_text(encoding="utf-8")
    section = re.search(rf"^## {re.escape(TRACED[path])}\n(.*?)(?=^## |\Z)", trace, re.S | re.M)
    assert section, f"traceabilite.md has no section « {TRACED[path]} »"
    missing = sorted(k for k in keys if f"`{k}`" not in section.group(1))
    assert not missing, f"keys not cited in traceabilite.md: {missing}"


def test_every_doc_page_is_traced():
    first_two = {"concepts", "get-started"}  # traced by their own tests, above
    assert set(TRACED) == {f"docs/{d.slug}/index.html" for d in build.DOCS if d.slug not in first_two}


# The buttons, verdicts and pages of the console that the doc pages tell the Director to use, in both languages: each must be a label of the console.
CONSOLE_LABELS = {
    "docs/review/index.html": [
        ("To deal with", "À traiter"),
        ("Answer", "Répondre"),
        ("Decide", "Trancher"),
        ("Freeze the card", "Geler la carte"),
        ("Consequences", "Conséquences"),
        ("Note required", "Note requise"),
        ("nothing sent", "rien envoyé"),
        ("note kept", "note gardée"),
        ("Ask for artifacts", "Demander des artefacts"),
        ("Tell the handler", "Dire au handler"),
        ("Talk", "Échange"),
    ],
    "docs/board-file/index.html": [
        ("Boards", "Boards"),
        ("New board", "Nouveau board"),
        ("Name", "Nom"),
        ("What it must do", "Ce qu'il doit faire"),
        ("Ask", "Demander"),
        ("View", "Vue"),
        ("File", "Fichier"),
        ("Save", "Enregistrer"),
        ("The file does not read", "Le fichier ne se lit pas"),
        ("Ask it for a change", "Lui demander un changement"),
        ("Publish", "Publier"),
        ("Switch off", "Couper"),
        ("Routines", "Routines"),
    ],
    "docs/agents/index.html": [
        ("Library", "Bibliothèque"),
        ("Agents", "Agents"),
        ("Plug in a source", "Brancher une source"),
        ("Pull the agent", "Tirer l'agent"),
        ("Cast a persona on it", "Lui associer une persona"),
        ("Change persona", "Changer de persona"),
        ("Edit the instructions", "Modifier les instructions"),
        ("Learn from its missions", "Apprendre de ses missions"),
        ("The missions to read again", "Les missions à relire"),
        ("How many", "Combien"),
        ("Open", "Ouvrir"),
        ("Costs", "Coûts"),
        ("Missions", "Missions"),
        ("Versions", "Versions"),
        ("Documents", "Documents"),
        ("Account", "Compte"),
    ],
    "docs/day-to-day/index.html": [
        ("Account", "Compte"),
        ("Consumption mode", "Mode de consommation"),
        ("Burn it all", "Tout brûler"),
        ("Follow the target", "Suivre la cible"),
        ("One session more at once", "Une session de plus à la fois"),
        ("One session fewer at once", "Une session de moins à la fois"),
        ("Ceilings", "Plafonds"),
        ("Board capacity", "Capacité du board"),
        ("Pause the board", "Mettre le board en pause"),
        ("Resume the board", "Reprendre le board"),
        ("Relaunch", "Relancer"),
        ("Conversations", "Conversations"),
        ("Sessions", "Sessions"),
        ("Switch off", "Couper"),
        ("Switch back on", "Réactiver"),
        ("Run now", "Lancer maintenant"),
        ("Check now", "Vérifier maintenant"),
        ("Update Debussy", "Mettre à jour Debussy"),
        ("Confirm the update and the restart", "Confirmer la mise à jour et le redémarrage"),
        ("Invite a Director", "Inviter un Directeur"),
        ("Revoke", "Révoquer"),
        ("Restart", "Redémarrer"),
        ("Instance", "Instance"),
    ],
    "docs/limits/index.html": [
        ("Instance", "Instance"),
        ("Invite a Director", "Inviter un Directeur"),
        ("Burn it all", "Tout brûler"),
        ("Follow the target", "Suivre la cible"),
        ("Consumption mode", "Mode de consommation"),
        ("Switch off", "Couper"),
    ],
}


def console_labels(lang: str) -> list[str]:
    """Every string the console says in a language: its own locale files and those of each layer."""
    console = REPO_ROOT / "core" / "console"
    values: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for v in node.values():
                walk(v)
        elif isinstance(node, str):
            values.append(node.replace("\u2019", "'").replace("\u00a0", " ").replace("\u202f", " "))

    for path in [console / "i18n" / "locales" / f"{lang}.json", *sorted((console / "layers").glob(f"*/i18n/locales/{lang}.json"))]:
        walk(json.loads(path.read_text(encoding="utf-8")))
    return values


def said_by_console(label: str, values: list[str]) -> bool:
    label = label.replace("\u2019", "'")
    return any(v.rstrip(".") == label or v.startswith((label + ":", label + " :", label + " ·", label + " (")) for v in values)


@pytest.mark.parametrize("path", sorted(CONSOLE_LABELS))
def test_each_console_button_a_doc_page_names_is_a_label_of_the_console_in_both_languages(tmp_path, path):
    pages = built(tmp_path)
    keys = build.page_keys(pages[path])
    fr = json.loads((SRC / "fr.json").read_text(encoding="utf-8"))
    english, french = pages[path], " ".join(fr[k] for k in keys if k in fr)
    en_values, fr_values = console_labels("en"), console_labels("fr")
    for en, fr_label in CONSOLE_LABELS[path]:
        assert f"<b>{en}</b>" in english, f"{path}: <b>{en}</b> is not on the page"
        assert f"<b>{fr_label}</b>" in french.replace("\u2019", "'"), f"{path}: <b>{fr_label}</b> is not in its French"
        assert said_by_console(en, en_values), f"{path}: the console has no « {en} »"
        assert said_by_console(fr_label, fr_values), f"{path}: the console has no « {fr_label} » in French"


def test_the_review_page_tells_what_the_console_shows_of_a_stale_verdict_not_a_cli_exit_code(tmp_path):
    html = built(tmp_path)["docs/review/index.html"]
    assert "STALE" in html and "exit code" not in html and "--seen" not in html and "card show" not in html


# Card 528 (T1): the Artifacts page. It pins the seven forms by name on purpose: reading FORMS would be the drift guard the card left out.
ARTIFACTS = "docs/artifacts/index.html"
SEVEN_FORMS = ["file", "link", "questionnaire", "captures", "prototype", "dag", "server"]


@pytest.mark.proves("528:C1")
def test_the_artifacts_page_follows_your_boards_file_in_the_bar_the_pager_and_the_foot(tmp_path):
    pages = built(tmp_path)
    slugs = [d.slug for d in build.DOCS]
    assert slugs.index("artifacts") == slugs.index("board-file") + 1
    assert 'class="next" href="../artifacts/index.html"' in pages["docs/board-file/index.html"]
    assert re.search(
        r'href="[^"]*artifacts/index.html[^"]*"[^>]*aria-current="page"|aria-current="page"[^>]*href="[^"]*artifacts/index.html',
        pages[ARTIFACTS],
    )
    foot = re.search(r"<footer.*?</footer>", pages[ARTIFACTS], re.S)
    assert foot and "artifacts/index.html" in foot.group(0)


@pytest.mark.proves("528:C2")
def test_the_artifacts_page_names_the_seven_forms_each_with_its_deposit_and_your_part(tmp_path):
    html = built(tmp_path)[ARTIFACTS]
    assert re.findall(r'<li id="form-(\w+)"', html) == SEVEN_FORMS
    for form in SEVEN_FORMS:
        item = re.search(rf'<li id="form-{form}".*?</li>', html, re.S)
        assert item and f'data-t="ar_{form}_in"' in item.group(0) and f'data-t="ar_{form}_do"' in item.group(0)


@pytest.mark.proves("528:C3")
def test_the_artifacts_page_gives_debussy_no_type_of_its_own(tmp_path):
    html = built(tmp_path)[ARTIFACTS]
    example = re.search(r'<section class="concept" id="example".*?</section>', html, re.S)
    assert example and "debussy-product" in example.group(0)
    rest = html.replace(example.group(0), "")
    words = r"(framing|architecture|questions|demo|pr)"
    assert not re.search(rf"<code>{words}</code>|[\"“]{words}[\"”]", rest)


@pytest.mark.proves("528:C4")
def test_the_artifacts_page_is_held_to_the_doc_pages_policy():
    assert build.POLICY[ARTIFACTS] == build.Policy(translated=True, max_words=1000)


@pytest.mark.proves("528:C6")
def test_each_sentence_of_the_artifacts_page_is_traced_to_its_source(tmp_path):
    html = built(tmp_path)[ARTIFACTS]
    trace = (REPO_ROOT / "site" / "traceabilite.md").read_text(encoding="utf-8")
    section = re.search(r"^## Docs · Artefacts\n(.*?)(?=^## |\Z)", trace, re.S | re.M)
    assert section
    rows = {m.group(1): m.group(0) for m in re.finditer(r"^\| `(\w+)` .*$", section.group(1), re.M)}
    for key in sorted(k for k in build.page_keys(html) if k.startswith("ar_")):
        assert key in rows, key
        if rows[key].rstrip().endswith("| tenue |"):
            assert re.search(r"\.py:|ADR|Gloss\.|debussy-product", rows[key]), key


# Card 528 (T2): the two pages that spoke of forms now lead to the Artifacts page, in both languages.
@pytest.mark.proves("528:C5")
def test_concepts_and_your_boards_file_lead_to_the_artifacts_page_in_both_languages(tmp_path):
    pages = built(tmp_path)
    fr = json.loads((REPO_ROOT / "site/src/fr.json").read_text(encoding="utf-8"))
    link = 'href="../artifacts/index.html#forms"'
    for path, key in ((CONCEPTS, "d_form4"), ("docs/board-file/index.html", "bf_s6")):
        span = re.search(rf'<span[^>]*data-t="{key}"[^>]*>(.*?)</span>', pages[path], re.S)
        assert span and link in span.group(1), f"{path}: EN"
        assert link in fr[key], f"{path}: FR"


@pytest.mark.proves("528:C3")
def test_the_artifacts_example_says_which_artifact_types_each_card_type_of_debussy_product_carries(tmp_path):
    found = re.search(r'<section class="concept" id="example".*?</section>', built(tmp_path)[ARTIFACTS], re.S)
    assert found
    example = found.group(0)
    for card_type, kept in (("quick", ["framing", "questions", "demo", "pr"]), ("large", ["framing", "plan", "architecture", "questions"])):
        item = next(li for li in re.findall(r"<li>.*?</li>", example, re.S) if f"<code>{card_type}</code>:" in li)
        assert re.findall(r"<code>(\w+)</code>", item)[1:] == kept


# ============ Card 519: Try the demo ============

TRY = "docs/try-the-demo/index.html"
AGENT = "Claude" + " Code"


def demo_page(html: str, path: str = TRY) -> Any:
    return build.Page(path, html, build.POLICY.get(path, build.Policy(translated=True)))


def with_french(main: str, fr: dict[str, str]) -> str:
    """A page as the build writes it: <main>, then its script with the French of the keys it uses, one line each."""
    return f"<main>{main}</main><script>{build.page_script(build.Page('p', main, build.Policy()), fr, '')}</script>"


def test_try_the_demo_comes_second_in_the_docs_between_concepts_and_get_started():
    assert [d.slug for d in build.DOCS][:3] == ["concepts", "try-the-demo", "get-started"]


def test_only_try_the_demo_may_name_the_agent_in_its_main_and_the_demos_repositories():
    assert [p for p, pol in build.POLICY.items() if pol.agent_in_main] == [TRY]
    assert [p for p, pol in build.POLICY.items() if pol.demo] == [TRY]


def test_try_the_demo_may_name_the_agent_in_its_main_and_in_the_french_of_its_keys():
    build.check(demo_page(with_french(f'<p data-t="a">Run {AGENT}.</p>', {"a": f"Lancez {AGENT}."})))


@pytest.mark.parametrize(
    "html",
    [
        f'<main><p data-t="a">Run it.</p></main><p data-t="b">{AGENT}</p>',  # outside <main>
        f'<main><p data-t="a">Ask {"Claude"}.</p></main>',  # the first word alone is still banned
        f'<main><p data-t="a">Run it.</p></main><p data-t="b">B</p><script>\nconst FR = {{\n "a": "x",\n "b": "{AGENT}"\n}};</script>',
        # the French of a key that <main> does not use
    ],
)
def test_try_the_demo_names_the_agent_nowhere_else(html):
    with pytest.raises(AssertionError):
        build.check(demo_page(html))


def test_another_doc_page_may_not_name_the_agent_in_its_main():
    with pytest.raises(AssertionError):
        build.check(demo_page(f'<main><p data-t="a">Run {AGENT}.</p></main>', CONCEPTS))


def test_try_the_demo_may_link_to_and_clone_the_demo_and_its_product():
    main = (
        f'<pre translate="no"><code>git clone {build.DEMO} &amp;&amp; cd lumignon</code></pre>'
        f'<pre translate="no"><code>git clone {build.GAME}</code></pre><a href="{build.GAME}" translate="no">x</a>'
    )
    build.check(demo_page(f"<main>{main}</main>"))


@pytest.mark.parametrize(
    "url", [build.DEMO + "/commit/abc", build.GAME + ".evil.example", build.DEMO + "#x", "https://github.com/jcbianic/other"]
)
def test_try_the_demo_refuses_any_other_address(url):
    with pytest.raises(AssertionError):
        build.check(demo_page(f'<main><a href="{url}" translate="no">x</a></main>'))


@pytest.mark.parametrize("url", [build.DEMO, build.GAME])
def test_another_page_may_not_name_the_demos_repositories(url):
    with pytest.raises(AssertionError):
        build.check(demo_page(f'<main><a href="{url}" translate="no">x</a></main>', CONCEPTS))


def test_try_the_demo_and_get_started_lead_to_each_other(tmp_path):
    pages = built(tmp_path)
    assert 'href="../get-started/index.html"' in pages[TRY]
    assert 'href="../try-the-demo/index.html"' in pages[GET_STARTED]


def test_try_the_demo_opens_on_the_account_and_the_quota_its_agents_spend(tmp_path):
    html = built(tmp_path)[TRY]
    head = re.search(r'<div class="dochead">.*?<p class="dochead__lede".*?</p>\s*(<div class="alert" role="note">.*?</ul>)', html, re.S)
    assert head, "the page opens on its warning, under its lede"
    for said in ("under your account", "use your quota", "your fork", "signed in for this instance"):
        assert said in head.group(1), said
    assert not re.search(r"\d+\.\d+\.\d+-nightly", html), "the page gives no nightly's number"


def test_try_the_demo_runs_the_users_own_agents_only(tmp_path):
    """The Director's note on card 519: own alone. No replayed demo, and reset, which seeds it again, is never a gesture."""
    main = re.search(r"<main.*?</main>", built(tmp_path)[TRY], re.S)
    assert main
    commands = re.findall(r"<code>(\./lumignon[^<]*)</code>", main.group(0))
    assert set(commands) == {"./lumignon own", "./lumignon reset"}
    assert not re.search(r"<pre[^>]*>(?:(?!</pre>).)*\./lumignon (?:play|reset)", main.group(0), re.S), "no block to copy but own's"
    warns = re.findall(r'<p class="warn">.*?</p>', main.group(0), re.S)
    assert [w for w in warns if "./lumignon reset" in w and "Do not run" in w], "reset is named only to say not to run it"
