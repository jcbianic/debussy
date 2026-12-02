"""Build Debussy's site into a folder that GitHub Pages serves as is: index.html, 404.html, og.png.

Each page is one self-contained file (font, icons, logo, CSS, script inlined): it loads nothing from the network and opens from disk.
index.html  = head.html, a <style> of base.css + seq.css + sections.css, body-1.html, body-2.html, then script.js.
404.html    = 404.html, with base.css; GitHub Pages serves it for any missing address under the site.
og.png      = the share image (1200 x 630), drawn from og.html and committed; copied as is (see site/README.md).
Placeholders: {{FONT}} {{ICONS}} {{FAVICON}} {{CSS}} {{BASE_URL}} {{BASE_PATH}} {{REPO}} {{INSTALL}} {{DESCRIPTION}} {{OG_ALT}}.
The logo comes from site/brand/logo/, the only copy: its SVGs become the page's symbols and its favicon.

Usage, from the repository root: python3 -I site/src/build.py            (writes site/_site/)
                                 python3 -I site/src/build.py <folder>   (the Pages workflow: _site)
"""
import base64, re, shutil, struct, sys
from pathlib import Path
from urllib.parse import quote, urlparse

# The one address of the site. Every absolute URL of the share tags, and the 404's way back, derive from it.
BASE_URL = "https://jcbianic.github.io/debussy/"
BASE_PATH = urlparse(BASE_URL).path
REPO = "https://github.com/jcbianic/debussy"
# The install command, the same as the product's README: shown as text to copy, never fetched by the page.
INSTALL = "curl -fsSL https://raw.githubusercontent.com/jcbianic/debussy/main/install.sh | sh"
DESCRIPTION = ("Debussy lets one person direct a team of code agents and answer only the questions that need them. "
               "Open source, Apache-2.0.")
OG_ALT = "Debussy: direct a team of code agents. Answer only the questions that need you."
MAX_BYTES = 200 * 1024

here = Path(__file__).resolve().parent
logo = here.parent / "brand" / "logo"
read = lambda name: (here / name).read_text(encoding="utf-8")


def symbol(svg: str, id_: str) -> str:
    """An SVG file of the logo as a <symbol>: same viewBox, same drawing, no <title>."""
    view = re.search(r'viewBox="([^"]+)"', svg).group(1)
    inner = re.sub(r"<title>.*?</title>", "", svg[svg.index(">", svg.index("<svg")) + 1: svg.rindex("</svg>")], flags=re.S)
    return f'<symbol id="{id_}" viewBox="{view}">{" ".join(inner.split())}</symbol>'


def logo_symbols() -> str:
    marks = [symbol((logo / f).read_text(encoding="utf-8"), id_) for f, id_ in
             (("debussy-mark.svg", "i-mark"), ("debussy-mark-16.svg", "i-mark-16"), ("debussy-mark-32.svg", "i-mark-32"))]
    # The lockup, coloured by the page: the sign takes the accent, the word the ink (the light lockup's two fills).
    lockup = (logo / "debussy-lockup.svg").read_text(encoding="utf-8")
    assert lockup.count('fill="#2a3470"') == 1 and lockup.count('fill="#1a1c3a"') == 1, "the lockup's two fills changed"
    lockup = lockup.replace('fill="#2a3470"', 'style="fill:var(--accent)"').replace('fill="#1a1c3a"', 'style="fill:var(--ink)"')
    return "\n".join(marks + [symbol(lockup, "i-lockup")])


def favicon() -> str:
    """The 16 px mark, in the accent of each scheme, as a data: URI."""
    svg = (logo / "debussy-mark-16.svg").read_text(encoding="utf-8")
    svg = re.sub(r"<title>.*?</title>", "", svg).replace(
        '<g fill="currentColor">',
        "<style>g{fill:#2a3470}@media (prefers-color-scheme:dark){g{fill:#ffc96b}}</style><g>")
    return "data:image/svg+xml," + quote(" ".join(svg.replace('"', "'").split()), safe=" =:/'<>(),.;{}-")


def fill(html: str) -> str:
    for key, value in (("FONT", base64.b64encode((here / "jetbrains-mono-latin.woff2").read_bytes()).decode()),
                       ("ICONS", read("icons.svg") + logo_symbols()), ("FAVICON", favicon()),
                       ("BASE_URL", BASE_URL), ("BASE_PATH", BASE_PATH), ("REPO", REPO), ("INSTALL", INSTALL),
                       ("DESCRIPTION", DESCRIPTION), ("OG_ALT", OG_ALT)):
        html = html.replace("{{" + key + "}}", value)
    assert "{{" not in html, html[html.index("{{") - 80: html.index("{{") + 80]
    return html


def index_html() -> str:
    css = "\n".join(read(n) for n in ("base.css", "seq.css", "sections.css"))
    return fill(read("head.html") + "<style>\n" + css + "\n</style>\n</head>\n" + read("body-1.html") + read("body-2.html")
                + "<script>\n" + read("script.js") + "\n</script>\n</body>\n</html>\n")


def not_found_html() -> str:
    return fill(read("404.html").replace("{{CSS}}", read("base.css")))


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
    r"url\(\s*[\"']?(?!data:|#)",                          # CSS url() other than data: and fragments
    r"@import\b", r"\bimport\s*\(",                         # CSS and JS imports
    r"\b(?:fetch|sendBeacon)\s*\(", r"\bnew\s+(?:XMLHttpRequest|WebSocket|EventSource|Worker|SharedWorker)\b",  # JS requests
]
# Words the page never says, stored reversed so that a grep of the repository for them finds only the page's own lines.
# The first is the agent's name: it is said once, as "Claude Code", in the requirements (the <section id="needs">), and nowhere else.
BANNED = [w[::-1] for w in ("edualc", "ebiv", "lues tuot", "uqitamotua", "citamotua",
                            "tsiltiaw", "etnetta'd etsil", "etnetta’d etsil", "ssecca daer", "pu ngis", "noitpircsni")]
AGENT = "Claude Code"
NEEDS = re.compile(r'<section class="section" id="needs".*?</section>', re.S)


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
