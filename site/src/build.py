"""Build Debussy's site into a folder that GitHub Pages serves as is: index.html, 404.html, the doc pages, the blog, og.png and media/.

Each page is one self-contained file (font, icons, logo, CSS, script inlined): it loads nothing from the network and opens from disk.
index.html  = head.html, a <style> of base.css + hero.css + seq.css + sections.css, body-1.html, body-2.html, then its script: the French
              dictionary (fr.json, only the keys the page uses), lang.js, copy.js and script.js, in one closure (see page_script).
A page is a Page (path, html, policy): POLICY says once what each page may and must contain, check(page) reads it, and
check_site(pages, fr) reads the pages together (links, anchors, the dictionary). A new page is a new line of POLICY.
docs/, blog/ = a fragment each (docs/<slug>.html, blog/<slug>.html) inside docs/frame.html: DOCS and POSTS list them (see framed).
404.html    = 404.html, with base.css and hero.css; GitHub Pages serves it for any missing address under the site.
og.png      = the share image (1200 x 630), drawn from og.html and committed; copied as is (see site/README.md).
media/      = the film of the console the home page plays, in MEDIA, made by site/tools/video/ and committed; copied as is (see check_film).
Placeholders: {{FONT}} {{SCENE}} {{SCENE_DEFS}} {{SCENE_CSS}} {{BAND}} {{PALETTE}} {{GLYPHS}} {{ICONS}} {{FAVICON}} {{CSS}} {{BASE_URL}} {{BASE_PATH}}
{{REPO}} {{PROMPT}} {{INSTALL}} {{DESCRIPTION}} {{OG_ALT}}, and <span class="pxt">: a text the build draws in the scene's pixel letters.
The logo comes from site/brand/logo/, the only copy: its SVGs become the page's symbols and its favicon.
The scene is the console's curtain (ADR 0114), read from its only copy in core/console: the drawing, its palette, its letters and
what moves it. Nothing of it is redrawn here.

Usage, from the repository root: python3 -I site/src/build.py            (writes site/_site/)
                                 python3 -I site/src/build.py <folder>   (the Pages workflow: _site)
"""
import base64, json, posixpath, re, shutil, struct, sys
from dataclasses import dataclass
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urlparse

# The one address of the site. Every absolute URL of the share tags, and the 404's way back, derive from it.
BASE_URL = "https://debussy.sh/"
BASE_PATH = urlparse(BASE_URL).path
REPO = "https://github.com/jcbianic/debussy"
# The install command, the same as the product's README: shown as text to copy, never fetched by the page.
INSTALL = "curl -fsSL https://raw.githubusercontent.com/jcbianic/debussy/main/install.sh | sh"
# The prompt the visitor pastes into their agent: English only, read in full on the page, copied exactly as shown. It carries the
# install command (one source, INSTALL) and cannot name the agent or its binary (see the guards).
PROMPT = f"""Set up Debussy on this machine for me. Speak to me in the language I write to you in.

1. Check this is macOS or Linux; otherwise stop and tell me.
2. Run: {INSTALL}
   If it lists things "still to install", tell me what they are and ask before installing each one.
   If node is older than 22, tell me and ask before upgrading it.
   If debussy is not found afterwards, run `uv tool update-shell` and use ~/.local/bin/debussy for now.
3. Ask me, and wait for my answer: do I start a new instance, or run an existing one (a repository that already holds an instance)?
4. If it is a new one: ask me, and wait for my answers: the instance's name, its Product (the GitHub repository it moves forward, owner/name), and the folder to create it in.
   Run: debussy init --name "<name>" --product <owner/name> --folder <folder> --language <fr if I write to you in French, en otherwise>
   It prints "created in <absolute path>". If it then says the code agent is not found by this shell, tell me: I have to install it before I start.
5. If it is an existing one: ask me, and wait for my answers: the instance's repository and the folder to clone it into.
   Run: git clone <repository> <folder>
6. Do not run `debussy start`. Tell me to run `cd <absolute path> && debussy start` in my own terminal (a new one if debussy was not found afterwards): it prints the console's address, where I create my login and password, which only I should type."""
DESCRIPTION = ("Control what matters. The rest runs itself: your code agents do the work and wait for your verdict at the steps you chose. "
               "Open source, Apache-2.0.")
OG_ALT = "Debussy: control what matters. The rest runs itself."
BLOG_DESCRIPTION = "Notes from building Debussy: the decisions behind it, why I took them, and what changed my mind."
# The scene alone weighs 98 KB: the page is one file that asks for nothing, and may weigh this much.
MAX_BYTES = 350 * 1024

here = Path(__file__).resolve().parent
logo = here.parent / "brand" / "logo"
read = lambda name: (here / name).read_text(encoding="utf-8")
console = here.parent.parent / "core" / "console" / "app"
curtain = lambda path: (console / path).read_text(encoding="utf-8")

# ============ The scene: the console's curtain, from its only copy ============
ROLES = ("night", "haze", "ink", "shine", "moon", "accent", "star", "sea")


def bayer() -> list[list[int]]:
    """The Bayer 8 x 8 matrix of utils/curtain.ts: level L (1..15) lights the cells whose threshold is under 4L."""
    m = [[0]]
    for _ in range(3):
        n = len(m)
        m = [[m[y % n][x % n] * 4 + ((0, 2), (3, 1))[y // n][x // n] for x in range(2 * n)] for y in range(2 * n)]
    return m


def runs(y: int, cells) -> str:
    """The runs of lit cells of one row, as `M<x> <y>.5h<n>`: a 1-pixel stroke on the row's middle (the scene's own form)."""
    d, x, cells = "", 0, list(cells)
    while x < len(cells):
        if not cells[x]:
            x += 1
            continue
        n = 1
        while x + n < len(cells) and cells[x + n]:
            n += 1
        d += f"M{x} {y}.5h{n}"
        x += n
    return d


def pattern(role: str, level: int) -> str:
    b = bayer()
    d = "".join(runs(y, (b[y][x] < level * 4 for x in range(8))) for y in range(8))
    return (f'<pattern id="curtain-d{role}-{level}" width="8" height="8" patternUnits="userSpaceOnUse">'
            f'<path class="curtain__{role}" d="{d}"/></pattern>')


def scene() -> str:
    text = curtain("assets/brand/clair-de-lune.svg.txt")
    assert text.count("<svg ") == text.count("</svg>") >= 10 and "<script" not in text and "http" not in text, "the scene changed form"
    return text


def scene_defs(*pages: str) -> str:
    """The dithering patterns the pages fill with (the scene's, and the bands'), drawn as utils/curtain.ts draws them."""
    used = sorted({(r, int(n)) for page in pages for r, n in re.findall(r"#curtain-d([a-z]+)-(\d+)", page)},
                  key=lambda u: (ROLES.index(u[0]), u[1]))
    return ('<svg class="curtain__defs" aria-hidden="true"><defs>' + "".join(pattern(r, n) for r, n in used) + "</defs></svg>")


def band(levels=(11, 8, 6, 4, 3, 2, 1), rows: int = 3) -> str:
    """A band between two parts of the page: a layer in the scene's form (ADR 0114), the haze thinning down into the night."""
    fills = "".join(f'<path style="fill:url(#curtain-dhaze-{level})" d="M0 {i * rows}h480v{rows}h-480z"/>' for i, level in enumerate(levels))
    h = len(levels) * rows
    return (f'<div class="band" style="--rows:{h}" aria-hidden="true"><svg class="curtain__layer" viewBox="0 0 480 {h}" '
            f'style="--sk-x:0;--sk-y:0;--sk-w:480;--sk-h:{h}" aria-hidden="true">{fills}</svg></div>')


def scene_css() -> str:
    """What draws and moves the scene's layers, cut from the console's sheet: from the layers down to the end of the motion."""
    css = curtain("assets/css/components/curtain.css")
    start, end = css.index(".curtain__defs {"), css.index("/* Bare:")
    return re.sub(r"/\*.*?\*/", "", css[start:end], flags=re.S).strip()


def palette() -> str:
    """The curtain's nocturne (its dark palette), as declarations."""
    dark = re.search(r"html\.dark \.curtain[^{]*\{[^\n]*\n(.*?)\}", curtain("assets/css/theme/curtain.css"), re.S).group(1)
    found = re.findall(r"--sk-curtain-[a-z]+: #[0-9a-f]{6};", dark)
    assert len(found) == 12, "the curtain's palette changed"
    return " ".join(found)


def glyphs() -> dict[str, list[str]]:
    """The pixel letters of the word (utils/curtain.ts), and the three signs the page's titles add to them."""
    block = re.search(r"const GLYPH: [^=]+= \{(.*?)\n\};", curtain("utils/curtain.ts"), re.S).group(1)
    font = {(k or q): re.findall(r'"([.#]+)"', rows) for k, q, rows in re.findall(r'(?:(\w)|"(.)"): \[([^\]]*)\]', block)}
    assert len(font) == 28 and all(len(g) == 8 for g in font.values()), "the curtain's letters changed"
    font["."] = [".", ".", ".", ".", ".", ".", "#", "."]
    font["’"] = ["#", "#", ".", ".", ".", ".", ".", "."]
    return font


def word(text: str) -> str:
    """One word in pixel letters: an <svg> on the scene's grid, 8 rows high."""
    font, d, x = glyphs(), "", 0
    for c in text.lower():
        g = font[c]
        d += "".join(re.sub(r"M(\d+)", lambda m: f"M{int(m.group(1)) + x}", runs(y, (cell == "#" for cell in row))) for y, row in enumerate(g))
        x += len(g[0]) + 1
    return f'<svg class="pxw" viewBox="0 0 {x - 1} 8" style="--w:{x - 1}"><path d="{d}"/></svg>'


def pixel_titles(html: str) -> str:
    """<span class="pxt" data-t="k">Text</span>: the text stays for who reads it, and is drawn beside it, word by word (script.js draws it again in French)."""
    def draw(m):
        return (f'<span class="pxt"><span class="sr-only"{m.group(1)}>{m.group(2)}</span>'
                f'<span class="pxl" aria-hidden="true">{"".join(word(w) for w in m.group(2).split())}</span></span>')
    return re.sub(r'<span class="pxt"([^>]*)>([^<]*)</span>', draw, html)


# A colour written in a symbol: a hex, a function, or a fill/stroke that is neither none nor a variable.
LITERAL_COLOUR = re.compile(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgb|hsl)a?\(|\b(?:fill|stroke)\s*[=:]\s*[\"']?(?!none|var\()")


def symbol(svg: str, id_: str) -> str:
    """An SVG file of the logo as a <symbol>: same viewBox, same drawing, coloured by the page.
    The file's <title> and <style> go; the moon (class "moon") takes var(--moon), the horizon and the word (class "ink") var(--ink).
    A colour still written in the result would ignore the theme, so it fails the build."""
    view = re.search(r'viewBox="([^"]+)"', svg).group(1)
    inner = svg[svg.index(">", svg.index("<svg")) + 1: svg.rindex("</svg>")]
    inner = re.sub(r"<(title|style)>.*?</\1>", "", inner, flags=re.S)
    for name, var in (("moon", "--moon"), ("ink", "--ink")):
        inner = inner.replace(f'class="{name}"', f'style="fill:var({var})"')
    literal = LITERAL_COLOUR.findall(inner)
    assert not literal, f"{id_}: a literal colour is left in the symbol ({literal[0]!r}); use class moon or ink"
    return f'<symbol id="{id_}" viewBox="{view}">{" ".join(inner.split())}</symbol>'


def logo_symbols() -> str:
    marks = [symbol((logo / f).read_text(encoding="utf-8"), id_) for f, id_ in
             (("debussy-mark.svg", "i-mark"), ("debussy-mark-16.svg", "i-mark-16"), ("debussy-mark-32.svg", "i-mark-32"))]
    return "\n".join(marks)


def favicon() -> str:
    """The 16 px mark as a data: URI, as the file is: its own <style> follows the system's scheme."""
    svg = (logo / "debussy-mark-16.svg").read_text(encoding="utf-8")
    svg = re.sub(r"<title>.*?</title>", "", svg)
    return "data:image/svg+xml," + quote(" ".join(svg.replace('"', "'").split()), safe=" =:/'<>(),.;{}-")


def prompt_html(prompt: str) -> str:
    """The prompt as one block per line, for the page only: text, in order, with a newline closing each line but the last, so the
    <code>'s textContent is PROMPT. A numbered line (or an indented one) wraps under its text; flags and `| sh` stay whole."""
    out = []
    lines = prompt.split("\n")
    for i, line in enumerate(lines):
        text = escape(line, quote=False)
        for keep in ("--name", "--product", "--folder", "--language", "| sh"):
            text = text.replace(keep, f'<span class="nw">{keep}</span>')
        numbered = re.match(r"(\d+\.)( .*)", text, re.S)
        if numbered:
            branch = re.match(r"( If [^:]+:)(.*)", numbered.group(2), re.S)
            rest = f'<span class="pl__b">{branch.group(1)[1:]}</span>{branch.group(2)}' if branch else numbered.group(2)[1:]
            text = f'<span class="pl__n">{numbered.group(1)}</span> {rest}'
        kind = "pl pl--gap" if not line else "pl pl--item" if numbered or line.startswith(" ") else "pl"
        out.append(f'<span class="{kind}">{text}{"" if i == len(lines) - 1 else chr(10)}</span>')
    return "".join(out)


def fill(html: str) -> str:
    import json
    html = pixel_titles(html)
    font = lambda name: base64.b64encode((here / name).read_bytes()).decode()
    for key, value in (("SCENE", scene()), ("BAND", band()), ("SCENE_CSS", scene_css()), ("PALETTE", palette()),
                       ("GLYPHS", json.dumps(glyphs(), ensure_ascii=False, separators=(",", ":"))),
                       ("FONT", font("jetbrains-mono-latin.woff2")),
                       ("ICONS", read("icons.svg") + logo_symbols()), ("FAVICON", favicon()),
                       ("BASE_URL", BASE_URL), ("BASE_PATH", BASE_PATH), ("REPO", REPO), ("PROMPT", prompt_html(PROMPT)), ("INSTALL", INSTALL),
                       ("DESCRIPTION", DESCRIPTION), ("OG_ALT", OG_ALT)):
        html = html.replace("{{" + key + "}}", value)
    html = html.replace("{{SCENE_DEFS}}", scene_defs(html))
    assert "{{" not in html, html[html.index("{{") - 80: html.index("{{") + 80]
    return html


@dataclass(frozen=True)
class Policy:
    """What a page may and must contain. The default is the plainest page: no install command, no share tags, no agent, no absolute link."""
    install: int = 0            # how many times the install command appears, verbatim
    prompt: bool = False        # carries the agent prompt (#cmd-prompt), checked against PROMPT
    share: bool = False         # carries the canonical link and the og:/twitter: tags
    agent_in_needs: bool = False  # may name the agent, inside <section id="needs"> only
    absolute_links: bool = False  # may link by absolute path (the 404's way back)
    translated: bool = False    # a doc page: every text and label is translated, and none says a word the glossary retires
    media: bool = False         # plays the film: may name the files of MEDIA, in a src= or poster=, and swap their language (SWAP)
    max_words: int = 0          # at most this many English words in <main>, <pre> included (0: no cap)


@dataclass(frozen=True)
class Page:
    path: str     # where it is written, relative to the output folder: "docs/concepts/index.html"
    html: str
    policy: Policy


# One line per page; the guards read it instead of guessing the page from its name.
POLICY = {
    "index.html": Policy(install=2, prompt=True, share=True, agent_in_needs=True, media=True),
    "404.html": Policy(absolute_links=True),
    "docs/concepts/index.html": Policy(translated=True, max_words=1000),
    "docs/get-started/index.html": Policy(install=1, translated=True),
    "docs/review/index.html": Policy(translated=True, max_words=1000),
    "docs/board-file/index.html": Policy(translated=True, max_words=1000),
    "docs/agents/index.html": Policy(translated=True, max_words=1000),
    "docs/day-to-day/index.html": Policy(translated=True, max_words=1000),
    "docs/limits/index.html": Policy(translated=True, max_words=1000),
    "blog/index.html": Policy(translated=True),
}


@dataclass(frozen=True)
class Doc:
    slug: str
    title: str        # EN; the French is the key doc_<slug> of fr.json
    description: str  # EN; the French is the key doc_<slug>_meta


# The doc pages, in reading order: the doc bar, the pager and the footer's navigation follow it. A new doc page is a new line here,
# a fragment docs/<slug>.html, its French keys, and a line of POLICY.
DOCS = [
    Doc("concepts", "Concepts", "The four words that carry Debussy: the agent, the card, the artifact and the board, and what you do with each."),
    Doc("get-started", "Get started", "From installing Debussy to the first question an agent asks you, in seven steps."),
    Doc("review", "Review and decide", "How to answer, mark, send back and decide on what your agents file, on one card followed from start to end."),
    Doc("board-file", "Your board’s file", "A board’s TOML file, key by key: its states, conditions, card types, decisions and routines, and how a change takes effect."),
    Doc("agents", "Your agents", "What an agent is in Debussy: a file of your instance, the posts it holds, where it comes from, how to change it, what it keeps and how it learns."),
    Doc("day-to-day", "Day to day", "Running an instance that works: the quota your agents spend, how many runs go at once, what to do when a run fails, updates, other Directors and where your data lives."),
    Doc("limits", "Limits and trust", "What Debussy costs you, what its agents may do on your machine, what leaves it, and where each of its rules stops."),
]


@dataclass(frozen=True)
class Post:
    slug: str
    date: str         # YYYY-MM-DD, the day it is published
    title: str        # EN; the French is the key blog_<slug> of fr.json
    description: str  # EN; the French is the key blog_<slug>_meta


# The blog's posts, newest first: the blog's index lists them in this order. A new post is a new line here, a fragment
# blog/<slug>.html, its French keys and a section of traceabilite.md; its policy follows from this list (POST_POLICY).
POSTS = [
    Post("core-no-git", "2026-12-14", "Eleven places where the engine did an agent’s job", "Why Debussy’s core runs git in one module only, what stayed there, what came back, and what it changes for you."),
]
POST_POLICY = Policy(translated=True, max_words=1200)


def page_keys(html: str) -> set[str]:
    """The keys of the French dictionary a page uses: its data-t texts and the key of each data-ta attribute."""
    return set(re.findall(r'\bdata-t="([^"]+)"', html)) | set(re.findall(r'\bdata-ta="[^":]+:([^"]+)"', html))


def page_script(page: Page, fr: dict, own: str) -> str:
    """The script of a page, in one closure: the dictionary (only the keys the page uses), lang.js, copy.js, then its own."""
    keys = page_keys(page.html)
    used = json.dumps({k: v for k, v in fr.items() if k in keys}, ensure_ascii=False, indent=1).replace("</", "<\\/")
    own = own.replace("{{GLYPHS}}", json.dumps(glyphs(), ensure_ascii=False, separators=(",", ":")))  # the pixel titles' letters
    return "(() => {\nconst FR = " + used + ";\n" + read("lang.js") + read("copy.js") + own + "})();"


CSS = ("base.css", "hero.css", "seq.css", "sections.css")


def index_html(fr: dict) -> Page:
    css = "\n".join(read(n) for n in CSS)
    html = fill(read("head.html") + "<style>\n" + css + "\n</style>\n</head>\n" + read("body-1.html") + read("body-2.html"))
    page = Page("index.html", html, POLICY["index.html"])
    return Page(page.path, html + "<script>\n" + page_script(page, fr, read("script.js")) + "\n</script>\n</body>\n</html>\n", page.policy)


def not_found_html() -> Page:
    return Page("404.html", fill(read("404.html").replace("{{CSS}}", read("base.css") + "\n" + read("hero.css"))), POLICY["404.html"])


def doc_key(slug: str, suffix: str = "") -> str:
    return "doc_" + slug.replace("-", "_") + suffix


def docs_nav(slug: str | None, nav: str, base: str = "../") -> str:
    """The doc bar (nav="bar", the page being read marked), or the footer's list of pages (nav="foot"); `base` leads to docs/."""
    items = [(d, f"{base}{d.slug}/index.html") for d in DOCS]
    if nav == "foot":
        return "".join(f'<a href="{href}" data-t="{doc_key(d.slug)}">{d.title}</a>\n        ' for d, href in items)
    current = ' aria-current="page"'
    return "".join(
        f'<li><a href="{href}" data-n="{i}"{current if d.slug == slug else ""} data-t="{doc_key(d.slug)}">{d.title}</a></li>\n      '
        for i, (d, href) in enumerate(items, 1))


def pager(slug: str) -> str:
    """The way on: the next doc page, else the way back; the home page ends the line."""
    i = next(n for n, d in enumerate(DOCS) if d.slug == slug)
    arrow = '<svg class="px" aria-hidden="true"><use href="#i-arrow"/></svg>'
    prev = (f'<a class="prev" href="../{DOCS[i - 1].slug}/index.html"><small data-t="pg_prev">Previous</small>'
            f'<b>{arrow}<span data-t="{doc_key(DOCS[i - 1].slug)}">{DOCS[i - 1].title}</span></b></a>') if i else ""
    if i + 1 < len(DOCS):
        nxt = DOCS[i + 1]
        way = (f'<a class="next" href="../{nxt.slug}/index.html"><small data-t="pg_next">Next</small>'
               f'<b><span data-t="{doc_key(nxt.slug)}">{nxt.title}</span>{arrow}</b></a>')
    else:
        way = ('<a class="next" href="../../index.html"><small data-t="pg_home">Back to</small>'
               f'<b><span data-t="pg_home_t">The home page</span>{arrow}</b></a>')
    label, key = ("Other pages", "pager_label2") if prev else ("Next page", "pager_label")
    return f'<nav class="pager" data-ta="aria-label:{key}" aria-label="{label}">{prev}{way}</nav>'


def framed(path: str, title: str, key: str, description: str, main: str, fr: dict, current: str | None, policy: Policy) -> Page:
    """A page in the common frame (header, doc bar, footer), with base, sections and docs CSS: a doc page or a page of the blog.
    `key` names its French title and description (key + "_tab", key + "_meta"); `current` is the doc the bar marks, if any."""
    root = "../" * path.count("/")
    base = "../" if path.startswith("docs/") else root + "docs/"
    css = "\n".join(read(n) for n in ("base.css", "sections.css", "docs/docs.css"))
    html = read("docs/frame.html")
    for k, value in (("DOC_TITLE", title + " · Debussy"), ("DOC_TITLE_KEY", key + "_tab"), ("DOC_DESCRIPTION", description),
                     ("DOC_DESCRIPTION_KEY", key + "_meta"), ("CSS", css), ("DOCBAR", docs_nav(current, "bar", base)),
                     ("FOOTNAV", docs_nav(current, "foot", base)), ("MAIN", main), ("ROOT", root)):
        html = html.replace("{{" + k + "}}", value)
    page = Page(path, fill(html), policy)
    return Page(path, page.html + "<script>\n" + page_script(page, fr, "") + "\n</script>\n</body>\n</html>\n", page.policy)


def doc_html(slug: str, fr: dict) -> Page:
    """A doc page: the fragment docs/<slug>.html in the frame, its pager at the end."""
    doc = next(d for d in DOCS if d.slug == slug)
    path = f"docs/{slug}/index.html"
    main = read(f"docs/{slug}.html").replace("{{PAGER}}", pager(slug))
    return framed(path, doc.title, doc_key(slug), doc.description, main, fr, slug, POLICY[path])


def blog_back() -> str:
    arrow = '<svg class="px" aria-hidden="true"><use href="#i-arrow"/></svg>'
    return ('<nav class="pager" data-ta="aria-label:pager_label" aria-label="Next page"><a class="next" href="../index.html">'
            f'<small data-t="pg_home">Back to</small><b><span data-t="nav_blog">Blog</span>{arrow}</b></a></nav>')


def post_html(post: Post, fr: dict) -> Page:
    """A post: the fragment blog/<slug>.html in the frame, its date and author above its title, the way back to the blog at its end."""
    main = read(f"blog/{post.slug}.html").replace("{{DATE}}", post.date).replace("{{PAGER}}", blog_back())
    return framed(f"blog/{post.slug}/index.html", post.title, f"blog_{post.slug.replace('-', '_')}", post.description, main, fr, None,
                  POST_POLICY)


def blog_html(fr: dict) -> Page:
    """The blog's index: its posts, newest first, each by its date, its title and its description (the keys the post itself says)."""
    items = "".join(
        f'<li class="post"><time datetime="{p.date}" translate="no">{p.date}</time>'
        f'<a href="{p.slug}/index.html" data-t="blog_{p.slug.replace("-", "_")}">{p.title}</a>'
        f'<p data-t="blog_{p.slug.replace("-", "_")}_meta">{p.description}</p></li>\n        ' for p in POSTS)
    main = read("blog/index.html").replace("{{POSTS}}", items)
    return framed("blog/index.html", "Blog", "blog", BLOG_DESCRIPTION, main, fr, None, POLICY["blog/index.html"])


# ============ Guards ============
#
# A page loads nothing from anywhere: no remote script, style sheet, font, image, frame, fetch or import. Only these http(s) URLs
# may appear, each where it is listed, and the list is kept narrow on purpose:
#   1. LINK: the href of an <a> to the product's repository, REPO, alone or with an #anchor. A link only leaves the page when
#      clicked; it loads nothing.
#   2. INSTALL: the install command, shown as text for the reader to copy, verbatim, as many times as the page's policy says; on the
#      home page only in its two places: its own block (#cmd-install) and the prompt (#cmd-prompt, built from PROMPT, which carries it).
#   3. SHARE: on the home page, the canonical link and the og:url, og:image and twitter:image tags, on BASE_URL only. Read by the
#      sites a link is shared on, never by the page.
#   4. MEDIA: on a page whose policy says media (the home page), the film of the console, a closed list of files of this site that sit
#      beside the page (media/): a src= or poster= naming exactly one of them, and the one line of script.js that swaps -en for -fr.
#      They are not remote: the page still asks nothing of anyone else, and MAX_BYTES counts the page alone (MEDIA_MAX_BYTES, each file).
#   (And the SVG namespace inside the favicon's data: URI, a name that is never fetched.)
# Every other http(s) or protocol-relative URL fails the build, as do the loading constructs below, even with a relative address.
# HTML comments are dropped before checking: they load nothing.
LINK = re.compile(r"""(<a\s[^>]*?\bhref=\\?["'])""" + re.escape(REPO) + r"""(?:#[\w-]+)?(\\?["'])""")
SHARE = [f'<link rel="canonical" href="{BASE_URL}">', f'<meta property="og:url" content="{BASE_URL}">',
         f'<meta property="og:image" content="{BASE_URL}og.png">', f'<meta name="twitter:image" content="{BASE_URL}og.png">']
SVG_NS = "xmlns='http://www.w3.org/2000/svg'"
LOADS = [
    r"<(?:iframe|frame|object|embed|portal|base)\b",       # frames and embeds; <base> would re-home every link
    r"<script\b[^>]*\bsrc\s*=",                           # an external script
    r"<link\b(?![^>]*\bhref=[\"']data:)",                   # a <link> other than the inline data: favicon (canonical is cut first)
    r"\b(?:src|srcset|poster|action|formaction)\s*=\s*[\"']?(?!data:)",  # img, video, audio, form targets
    r"\.setAttribute\(\s*[\"'](?:src|srcset|poster|action|formaction)[\"']",  # the same, set from a script
    r"\.(?:src|srcset|poster)\s*=(?!=)",                   # the same, as a property
    r"url\(\s*(?![\"']?(?:data:|#))",                      # CSS url() other than data: and fragments, quoted or not
    r"@import\b", r"\bimport\s*\(",                         # CSS and JS imports
    r"\b(?:fetch|sendBeacon)\s*\(", r"\bnew\s+(?:XMLHttpRequest|WebSocket|EventSource|Worker|SharedWorker)\b",  # JS requests
]
# Words the page never says, stored reversed so that a grep of the repository for them finds only the page's own lines.
# The first is the agent's name: it is said once, as "Claude Code", in the requirements (the <section id="needs">), and nowhere else.
BANNED = [w[::-1] for w in ("edualc", "ebiv", "lues tuot", "uqitamotua", "citamotua",
                            "tsiltiaw", "etnetta'd etsil", "etnetta’d etsil", "ssecca daer", "pu ngis", "noitpircsni")]
AGENT = "Claude Code"
# The film's files (site/media/, made by site/tools/video/tourner.mjs), and the one line of script.js that gives the film the page's language.
MEDIA = tuple(f"media/console-{lang}.{ext}" for lang in ("en", "fr") for ext in ("mp4", "jpg", "vtt"))
MEDIA_MAX_BYTES = 10 * 1024 * 1024  # each: the film plays on a phone's connection, and the public repository keeps every version of it
SWAP = "el.setAttribute(a, el.getAttribute(a).replace(/-(?:en|fr)\\./, `-${l}.`))"
NEEDS = re.compile(r'<section class="section needs-s" id="needs".*?</section>', re.S)


# Words the glossary retires for these concepts, in both languages, whole words, plural included (role="group" is an attribute, not text).
AVOID = re.compile(r"\b(?:tickets?|tasks?|workflows?|pipelines?|kanbans?|roles?|orchestrat(?:or|eur)s?|workers?|tâches?|rôles?|orchestrateurs?)\b", re.I)


class Reader(HTMLParser):
    """What a doc page says: its text (script, style and svg excluded), the text no translation covers, the attributes read aloud that
    no data-ta covers, and the English words of <main>. A text is covered by a data-t or translate="no" ancestor; text with no
    letter (a number, a #) says nothing to translate."""
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
    SKIP = {"script", "style", "svg"}

    def __init__(self, html: str):
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, bool, bool]] = []  # tag, covers its text, silent
        self.text: list[str] = []
        self.untranslated: list[str] = []
        self.words = 0
        self.in_main = 0
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        covered = "data-t" in a or a.get("translate") == "no"
        ta = a.get("data-ta", "").partition(":")[0]
        for attr in ("aria-label", "title", "alt"):
            if attr in a and attr != ta:
                self.untranslated.append(f"<{tag} {attr}=\"{a[attr]}\">")
        if tag == "main":
            self.in_main += 1
        if tag not in self.VOID:
            self.stack.append((tag, covered, tag in self.SKIP))

    def handle_endtag(self, tag):
        while self.stack:
            top = self.stack.pop()[0]
            if top == tag:
                break
        if tag == "main":
            self.in_main -= 1

    def handle_data(self, data):
        if any(silent for _, _, silent in self.stack):
            return
        self.text.append(data)
        if self.in_main:
            self.words += sum(1 for w in data.split() if re.search(r"\w", w))
        if re.search(r"[^\W\d_]", data) and not any(covered for _, covered, _ in self.stack):
            self.untranslated.append(data.strip())


# The prompt is drawn line by line (a numbered line wraps under its text, `--language` and `| sh` are never cut), so its <code> holds
# <span>s. Only these spans may appear, and the text under them, entities decoded, must be PROMPT exactly: "Copy" copies the
# <code>'s textContent, so what is copied is what is shown.
PROMPT_BLOCK = re.compile(r'(<pre id="cmd-prompt"[^>]*><code>)(.*?)(</code></pre>)', re.S)
SPAN = re.compile(r'</span>|<span class="(?:pl(?: pl--gap| pl--item)?|pl__n|pl__b|nw)">')


def check_prompt(checked: str, page: str) -> str:
    """Check #cmd-prompt, and return the page with that block reduced to its plain text, for the guards that follow."""
    block = PROMPT_BLOCK.search(checked)
    assert block, f"{page}: #cmd-prompt must be one <pre><code> holding the prompt"
    inner = block.group(2)
    plain = SPAN.sub("", inner)
    assert "<" not in plain, f"{page}: #cmd-prompt may hold only the <span>s of the prompt's lines, no other tag"
    assert unescape(plain) == PROMPT, f"{page}: the prompt shown differs from PROMPT, so \"Copy\" would copy something else"
    lines = PROMPT.split("\n")
    assert len(re.findall(r'<span class="pl(?: pl--gap| pl--item)?">', inner)) == len(lines), f"{page}: each line of the prompt must be its own span"
    assert inner.count('<span class="pl__n">') == sum(bool(re.match(r"\d+\. ", l)) for l in lines), f"{page}: each numbered line must colour its number"
    for kept in ("--name", "--product", "--folder", "--language", "| sh"):
        assert f'<span class="nw">{kept}</span>' in inner, f"{page}: {kept} must never be cut across two lines"
    return checked[:block.start(2)] + plain + checked[block.end(2):]


def check(page: Page) -> None:
    """Refuse a page that loads anything, links outside the list, or says a banned word, as its policy says. Raises AssertionError."""
    html, policy, name = page.html, page.policy, page.path
    checked = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    if policy.prompt:
        checked = check_prompt(checked, name)
    assert checked.count(INSTALL) == policy.install, f"{name}: the install command must appear {policy.install} time(s), verbatim"
    for id_ in (("cmd-install", "cmd-prompt") if policy.prompt else ()):
        block = re.search(rf'<pre id="{id_}"[^>]*>(.*?)</pre>', checked, re.S)
        assert block and block.group(1).count(INSTALL) == 1, f"{name}: the install command must appear once in #{id_}"
    for tag in SHARE:
        assert checked.count(tag) == int(policy.share), f"{name}: share tag {tag}: {int(policy.share)} time(s) on this page"
        checked = checked.replace(tag, "")
    if policy.media:
        named = set(re.findall(r"media/[\w./-]*", checked))
        assert named <= set(MEDIA), f"{name}: media outside the closed list MEDIA: {sorted(named - set(MEDIA))}"
        assert checked.count(SWAP) <= 1, f"{name}: the film's language swap may appear once, verbatim (SWAP)"
        checked = re.sub(r'\b(?:src|poster)="(media/[\w.-]+)"', lambda m: "" if m.group(1) in MEDIA else m.group(0), checked.replace(SWAP, ""))
    loads = [m.group(0) for rx in LOADS for m in re.finditer(rx, checked, re.I)]
    assert not loads, (name, loads)
    stripped = LINK.sub(r"\1#\2", checked).replace(INSTALL, "").replace(SVG_NS, "")
    remote = re.findall(r"(?:https?:)?//[\w.-]+\.[a-z]{2,}[^\s\"'<)]*", stripped, re.I)
    assert not remote, (name, remote)
    said = NEEDS.sub(lambda m: m.group(0).replace(AGENT, ""), checked) if policy.agent_in_needs else checked
    banned = re.findall("|".join(map(re.escape, BANNED)), said, re.I)
    assert not banned, (name, banned)
    size = len(html.encode("utf-8"))
    assert size <= MAX_BYTES, (name, size)
    if policy.translated or policy.max_words:
        read_ = Reader(html)
        if policy.translated:
            assert not read_.untranslated, f"{name}: not translated (put data-t, data-ta or translate=\"no\"): {read_.untranslated[:5]}"
            avoid = AVOID.findall(" ".join(read_.text))
            assert not avoid, f"{name}: words to avoid: {avoid}"
        if policy.max_words:
            assert read_.words <= policy.max_words, f"{name}: {read_.words} words, at most {policy.max_words}"


LINKS = re.compile(r"""<a\s[^>]*?\bhref=\\?["']([^"'\\]*)""")
IDS = re.compile(r"""\bid=["']([^"']+)["']""")
SCHEME = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.I)


def check_site(pages: list[Page], fr: dict) -> None:
    """Read the pages together: every relative link leads to a built page and an id of it, no absolute-path link (but the 404's),
    every key a page uses has its French text, and no French text is orphaned. Raises AssertionError."""
    by_path = {p.path: p for p in pages}
    used: set[str] = set()
    for page in pages:
        keys = page_keys(page.html)
        used |= keys
        if page.policy.translated:
            avoid = [(k, w) for k in sorted(keys) if k in fr for w in AVOID.findall(re.sub(r"<[^>]+>", " ", fr[k]))]
            assert not avoid, f"{page.path}: words to avoid in the French text: {avoid}"
        # The links of the page and those inside the French texts it uses (a text can hold a link).
        hrefs = LINKS.findall(page.html) + [h for k in keys if k in fr for h in LINKS.findall(fr[k])]
        for href in hrefs:
            if SCHEME.match(href):
                continue
            if href.startswith("/"):
                assert page.policy.absolute_links, f"{page.path}: link by absolute path {href}: the page would break under a sub-path"
                continue
            target, _, anchor = href.partition("#")
            target = target.partition("?")[0]
            dest = posixpath.normpath(posixpath.join(posixpath.dirname(page.path), target)) if target else page.path
            assert dest in by_path, f"{page.path}: link {href} leads to a page that is not built ({dest})"
            assert not anchor or anchor in IDS.findall(by_path[dest].html), f"{page.path}: link {href}: no id {anchor} in {dest}"
    missing = sorted(used - fr.keys())
    assert not missing, f"keys with no French text in fr.json: {missing}"
    orphans = sorted(fr.keys() - used)
    assert not orphans, f"orphan French texts in fr.json, used by no page: {orphans}"


def cues(vtt: str) -> list[tuple[float, float, str]]:
    """The cues of a WebVTT file: (start, end, text), in seconds."""
    sec = lambda s: sum(float(x) * 60 ** i for i, x in enumerate(reversed(s.split(":"))))
    return [(sec(a), sec(b), text.strip()) for a, b, text in re.findall(r"^([\d:.]+) --> ([\d:.]+)\n(.+)$", vtt, re.M)]


def check_film(page: Page, fr: dict, script: str, media: Path) -> None:
    """The film the page plays is whole and says what the page says: its files are there and light enough, each language's captions are
    the page's (English in the page, French in fr.json), at the times its chapters start (START and TOTAL in script.js), one chapter a
    cue. Raises AssertionError."""
    for m in MEDIA:
        f = media.parent / m
        assert f.is_file(), f"the film's file {m} is missing"
        assert f.stat().st_size <= MEDIA_MAX_BYTES, f"{m}: {f.stat().st_size} bytes, at most {MEDIA_MAX_BYTES}"
    assert script.count(SWAP) == 1, "script.js must give the film the page's language once, verbatim (SWAP)"
    start = [float(x) for x in re.search(r"const START = \[([^\]]*)\];", script).group(1).split(",")]
    total = float(re.search(r"const TOTAL = ([\d.]+);", script).group(1))
    assert len(re.findall(r'data-ch="\d+"', page.html)) == len(start), "one chapter button per shot"
    english = dict(re.findall(r'<li data-t="(cap\d+)">(.*?)</li>', page.html))
    for lang, said in (("en", english), ("fr", {k: v.replace("~", "\u202f") for k, v in fr.items()})):
        c = cues((media / f"console-{lang}.vtt").read_text(encoding="utf-8"))
        assert [round(a, 2) for a, _, _ in c] == start and round(c[-1][1], 2) == total, f"{lang}: the cues start at {[a for a, _, _ in c]}, the chapters at {start}"
        assert [text for _, _, text in c] == [said.get(f"cap{i}") for i in range(1, len(c) + 1)], f"{lang}: the film's captions are not the page's"


def check_og(png: bytes) -> None:
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and png[12:16] == b"IHDR", "og.png is not a PNG"
    assert struct.unpack(">II", png[16:24]) == (1200, 630), "og.png must be 1200 x 630"


def build(out: Path) -> None:
    fr = json.loads(read("fr.json"))
    pages = [index_html(fr), not_found_html()] + [doc_html(d.slug, fr) for d in DOCS] + [blog_html(fr)] + [post_html(p, fr) for p in POSTS]
    for page in pages:
        check(page)
    check_site(pages, fr)
    check_film(pages[0], fr, read("script.js"), here.parent / "media")
    og = (here / "og.png").read_bytes()
    check_og(og)
    for page in pages:
        dest = out / page.path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page.html, encoding="utf-8")
        print(dest, len(page.html.encode("utf-8")), "bytes")
    shutil.copyfile(here / "og.png", out / "og.png")
    print(out / "og.png", len(og), "bytes")
    (out / "media").mkdir(exist_ok=True)
    for m in MEDIA:
        shutil.copyfile(here.parent / m, out / m)
        print(out / m, (out / m).stat().st_size, "bytes")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else here.parent / "_site")
