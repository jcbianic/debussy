"""Build Debussy's site into a folder that GitHub Pages serves as is: index.html, 404.html, og.png.

Each page is one self-contained file (font, icons, logo, CSS, script inlined): it loads nothing from the network and opens from disk.
index.html  = head.html, a <style> of base.css + hero.css + seq.css + sections.css, body-1.html, body-2.html, then script.js.
404.html    = 404.html, with base.css and hero.css; GitHub Pages serves it for any missing address under the site.
og.png      = the share image (1200 x 630), drawn from og.html and committed; copied as is (see site/README.md).
Placeholders: {{FONT}} {{SCENE}} {{SCENE_DEFS}} {{SCENE_CSS}} {{BAND}} {{PALETTE}} {{GLYPHS}} {{ICONS}} {{FAVICON}} {{CSS}} {{BASE_URL}} {{BASE_PATH}}
{{REPO}} {{INSTALL}} {{DESCRIPTION}} {{OG_ALT}}, and <span class="pxt">: a text the build draws in the scene's pixel letters.
The logo comes from site/brand/logo/, the only copy: its SVGs become the page's symbols and its favicon.
The scene is the console's curtain (ADR 0114), read from its only copy in core/console: the drawing, its palette, its letters and
what moves it. Nothing of it is redrawn here.

Usage, from the repository root: python3 -I site/src/build.py            (writes site/_site/)
                                 python3 -I site/src/build.py <folder>   (the Pages workflow: _site)
"""
import base64, re, shutil, struct, sys
from pathlib import Path
from urllib.parse import quote, urlparse

# The one address of the site. Every absolute URL of the share tags, and the 404's way back, derive from it.
BASE_URL = "https://debussy.sh/"
BASE_PATH = urlparse(BASE_URL).path
REPO = "https://github.com/jcbianic/debussy"
# The install command, the same as the product's README: shown as text to copy, never fetched by the page.
INSTALL = "curl -fsSL https://raw.githubusercontent.com/jcbianic/debussy/main/install.sh | sh"
DESCRIPTION = ("Debussy lets one person direct a team of code agents and answer only the questions that need them. "
               "Open source, Apache-2.0.")
OG_ALT = "Debussy: direct a team of code agents. Answer only the questions that need you."
# The scene alone weighs 137 KB: the page is one file that asks for nothing, and may weigh this much.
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


def fill(html: str) -> str:
    import json
    html = pixel_titles(html)
    font = lambda name: base64.b64encode((here / name).read_bytes()).decode()
    for key, value in (("SCENE", scene()), ("BAND", band()), ("SCENE_CSS", scene_css()), ("PALETTE", palette()),
                       ("GLYPHS", json.dumps(glyphs(), ensure_ascii=False, separators=(",", ":"))),
                       ("FONT", font("jetbrains-mono-latin.woff2")),
                       ("ICONS", read("icons.svg") + logo_symbols()), ("FAVICON", favicon()),
                       ("BASE_URL", BASE_URL), ("BASE_PATH", BASE_PATH), ("REPO", REPO), ("INSTALL", INSTALL),
                       ("DESCRIPTION", DESCRIPTION), ("OG_ALT", OG_ALT)):
        html = html.replace("{{" + key + "}}", value)
    html = html.replace("{{SCENE_DEFS}}", scene_defs(html))
    assert "{{" not in html, html[html.index("{{") - 80: html.index("{{") + 80]
    return html


CSS = ("base.css", "hero.css", "seq.css", "sections.css")


def index_html() -> str:
    css = "\n".join(read(n) for n in CSS)
    return fill(read("head.html") + "<style>\n" + css + "\n</style>\n</head>\n" + read("body-1.html") + read("body-2.html")
                + "<script>\n" + read("script.js") + "\n</script>\n</body>\n</html>\n")


def not_found_html() -> str:
    return fill(read("404.html").replace("{{CSS}}", read("base.css") + "\n" + read("hero.css")))


# ============ Guards ============
#
# A page loads nothing from anywhere: no remote script, style sheet, font, image, frame, fetch or import. Only these http(s) URLs
# may appear, each where it is listed, and the list is kept narrow on purpose:
#   1. LINK: the href of an <a> to the product's repository, REPO, alone or with an #anchor. A link only leaves the page when
#      clicked; it loads nothing.
#   2. INSTALL: the install command, shown as text for the reader to copy, verbatim and exactly once on the home page.
#   3. SHARE: on the home page, the canonical link and the og:url, og:image and twitter:image tags, on BASE_URL only. Read by the
#      sites a link is shared on, never by the page.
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
    r"url\(\s*(?![\"']?(?:data:|#))",                      # CSS url() other than data: and fragments, quoted or not
    r"@import\b", r"\bimport\s*\(",                         # CSS and JS imports
    r"\b(?:fetch|sendBeacon)\s*\(", r"\bnew\s+(?:XMLHttpRequest|WebSocket|EventSource|Worker|SharedWorker)\b",  # JS requests
]
# Words the page never says, stored reversed so that a grep of the repository for them finds only the page's own lines.
# The first is the agent's name: it is said once, as "Claude Code", in the requirements (the <section id="needs">), and nowhere else.
BANNED = [w[::-1] for w in ("edualc", "ebiv", "lues tuot", "uqitamotua", "citamotua",
                            "tsiltiaw", "etnetta'd etsil", "etnetta’d etsil", "ssecca daer", "pu ngis", "noitpircsni")]
AGENT = "Claude Code"
NEEDS = re.compile(r'<section class="section needs-s" id="needs".*?</section>', re.S)


def check(html: str, page: str) -> None:
    """Refuse a page that loads anything, links outside the list, or says a banned word. Raises AssertionError."""
    checked = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    home = page == "index.html"
    assert checked.count(INSTALL) == (1 if home else 0), f"{page}: the install command must appear once, verbatim, on the home page"
    for tag in SHARE:
        assert checked.count(tag) == (1 if home else 0), f"{page}: share tag {tag}: once on the home page, nowhere else"
        checked = checked.replace(tag, "")
    loads = [m.group(0) for rx in LOADS for m in re.finditer(rx, checked, re.I)]
    assert not loads, (page, loads)
    stripped = LINK.sub(r"\1#\2", checked).replace(INSTALL, "").replace(SVG_NS, "")
    remote = re.findall(r"(?:https?:)?//[\w.-]+\.[a-z]{2,}[^\s\"'<)]*", stripped, re.I)
    assert not remote, (page, remote)
    said = NEEDS.sub(lambda m: m.group(0).replace(AGENT, ""), checked) if home else checked
    banned = re.findall("|".join(map(re.escape, BANNED)), said, re.I)
    assert not banned, (page, banned)
    size = len(html.encode("utf-8"))
    assert size <= MAX_BYTES, (page, size)


def check_og(png: bytes) -> None:
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and png[12:16] == b"IHDR", "og.png is not a PNG"
    assert struct.unpack(">II", png[16:24]) == (1200, 630), "og.png must be 1200 x 630"


def build(out: Path) -> None:
    pages = {"index.html": index_html(), "404.html": not_found_html()}
    for name, html in pages.items():
        check(html, name)
    og = (here / "og.png").read_bytes()
    check_og(og)
    out.mkdir(parents=True, exist_ok=True)
    for name, html in pages.items():
        (out / name).write_text(html, encoding="utf-8")
        print(out / name, len(html.encode("utf-8")), "bytes")
    shutil.copyfile(here / "og.png", out / "og.png")
    print(out / "og.png", len(og), "bytes")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else here.parent / "_site")
