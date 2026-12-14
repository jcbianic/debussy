"""curtain: the scene of the instance's waiting screen, a file of its repository that `[instance] curtain` names (ADR 0114, card 317), pure.

    read(text)        the `Scene` of a file, checked line by line and rewritten; INVALID `BAD_CURTAIN`, with the line and the reason, for the file
                      that is not wholly of the language (nothing is ever cleaned: a refused file is refused whole, the console draws the lake)
    Scene             `text` (the rewriting: what is served, never the file's own bytes), `layers`, `bytes`
    declared(toml)    the path `[instance] curtain` names, or None: read at each ask, as `shortcuts.read`
    CurtainView       what `Keeper.curtain` says: the file, the rewritten scene (None: the lake), its layers and its weight

The language is a list of lines, each of which must match a known form in full; so the two readings of the text, the console's (`v-html`,
an HTML parser) and any other, cannot differ: there is nothing left to read but layers of pixel paths.

    <svg class="curtain__layer[ curtain__layer--MOD]*" viewBox="X Y W H" style="--sk-x:X;--sk-y:Y;--sk-w:W;--sk-h:H[;--sk-period:Ss][;--sk-at:Ss]" aria-hidden="true">PATH*</svg>
    PATH := <path class="curtain__ROLE" d="D"/> | <path style="fill:url(#curtain-dROLE-L)" d="D"/>      D := [Mmhvz0-9 .-]+, L := 1..15
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Callable
from decimal import Decimal, InvalidOperation

from debussy.kernel.errors import DomainError, invalid
from debussy.kernel.views import View

MOST_BYTES = 512 * 1024
MOST_LAYERS = 32
WORLD = (480, 432)  # the scene's world; a `drift` layer is wider (it slides): 960
ROLES = ("night", "haze", "ink", "shine", "moon", "accent", "star", "sea")
ENTRIES = ("rise", "fade")
LOOPS = ("frame", "rest", "twinkle", "drift", "shoot", "bob")
FLAGS = ("life",)  # not a motion: the layer is part of the scene's life, hidden when the console shows the lake empty

_ROLE = "|".join(ROLES)
_PATH = rf'<path (?:class="curtain__(?P<role>{_ROLE})"|style="fill:url\(#curtain-d(?P<drole>{_ROLE})-(?P<level>[1-9]|1[0-5])\)") d="(?P<d>[Mmhvz0-9 .-]+)"/>'
_LINE = re.compile(rf'<svg class="([^"<>&]*)" viewBox="([^"<>&]*)" style="([^"<>&]*)" aria-hidden="true">((?:{_PATH})*)</svg>')
_INT = re.compile(r"\d{1,4}")
_SECONDS = re.compile(r"(\d{1,2}(?:\.\d{1,3})?)s")

_No = Callable[[str], DomainError]  # a refusal of the line being read


class Scene:
    """A scene read: `text` is its rewriting, one layer per line."""

    def __init__(self, layers: list[str]):
        self.text = "".join(line + "\n" for line in layers)
        self.layers = len(layers)
        self.bytes = len(self.text.encode())


class CurtainView(View):
    file: str | None = None  # the path `[instance] curtain` names; None: it names none
    scene: str | None = None  # the scene as rewritten; None: the lake
    layers: int = 0
    bytes: int = 0


def declared(toml_text: str) -> str | None:
    try:
        section = tomllib.loads(toml_text).get("instance")
    except tomllib.TOMLDecodeError:
        return None
    line = section.get("curtain") if isinstance(section, dict) else None
    return line if isinstance(line, str) else None


def fits(size: int) -> None:
    if size > MOST_BYTES:
        raise _refused(f"{-(-size // 1024)} Kio : {MOST_BYTES // 1024} Kio au plus")


def read(text: str) -> Scene:
    fits(len(text.encode()))
    if not text.isascii():
        raise _refused("ligne 1 : le rideau est de l'ASCII")
    layers = [_layer(n, line) for n, line in enumerate(text.split("\n"), 1) if line]
    if len(layers) > MOST_LAYERS:
        raise _refused(f"{len(layers)} calques : {MOST_LAYERS} au plus")
    scene = Scene(layers)
    fits(scene.bytes)  # the rewriting adds a line end per layer: the same ceiling as the console's `sceneOr`
    return scene


def _refused(why: str) -> DomainError:
    return invalid("BAD_CURTAIN", why)


def _layer(n: int, line: str) -> str:
    def no(why: str) -> DomainError:
        return _refused(f"ligne {n} : {why}")

    found = _LINE.fullmatch(line)
    if found is None:
        raise no(_fault(line))
    classes, view_box, style, paths = (found[i] for i in (1, 2, 3, 4))
    mods = _modifiers(classes, no)
    x, y, w, h = _box(view_box, no)
    sk = _style(style, no)
    if sk["x"] != x or sk["y"] != y or sk["w"] != w or sk["h"] != h:
        raise no("--sk-x, --sk-y, --sk-w et --sk-h ne reprennent pas le viewBox")
    loop = next((m for m in mods if m in LOOPS and m != "rest"), None)
    if "rest" in mods and loop != "frame":
        raise no("rest sans frame")
    if not (w and h and x >= 0 and y >= 0 and x + w <= (WORLD[0] * 2 if loop == "drift" else WORLD[0]) and y + h <= WORLD[1]):
        raise no(f"le calque ({x} {y} {w} {h}) est hors du monde {WORLD[0]}x{WORLD[1]}")
    needs = {"frame": ("period", "at"), "twinkle": ("period",)}.get(loop or "", ())
    given = tuple(k for k in ("period", "at") if k in sk)
    if given != needs:
        raise no(f"{loop or 'un calque sans boucle'} demande {' et '.join('--sk-' + k for k in needs) or 'aucune durée'}")
    parts = "".join(_path(p) for p in re.finditer(_PATH, paths))
    cls = " ".join(["curtain__layer", *(f"curtain__layer--{m}" for m in mods)])
    props = [f"--sk-x:{x}", f"--sk-y:{y}", f"--sk-w:{w}", f"--sk-h:{h}"]
    props += [f"--sk-{k}:{sk[k]}s" for k in ("period", "at") if k in sk]
    return f'<svg class="{cls}" viewBox="{x} {y} {w} {h}" style="{";".join(props)}" aria-hidden="true">{parts}</svg>'


def _path(p: re.Match[str]) -> str:
    if p["role"]:
        return f'<path class="curtain__{p["role"]}" d="{p["d"]}"/>'
    return f'<path style="fill:url(#curtain-d{p["drole"]}-{p["level"]})" d="{p["d"]}"/>'


def _modifiers(classes: str, no: _No) -> list[str]:
    tokens = classes.split(" ")
    if tokens[0] != "curtain__layer":
        raise no("la classe d'un calque commence par curtain__layer")
    mods: list[str] = []
    for t in tokens[1:]:
        m = t.removeprefix("curtain__layer--") if t.startswith("curtain__layer--") else None
        if m is None or m not in ENTRIES + LOOPS + FLAGS:
            raise no(f"mouvement inconnu : {t}")
        if m in mods:
            raise no(f"{m} deux fois")
        mods.append(m)
    loops = [m for m in mods if m in LOOPS and m != "rest"]
    if len(loops) > 1:
        raise no("une seule boucle par calque : " + ", ".join(loops))
    entries = [m for m in mods if m in ENTRIES]
    if len(entries) > 1:
        raise no("une seule entrée par calque : " + ", ".join(entries))
    if entries and loops and (entries[0], loops[0]) != ("fade", "frame"):
        raise no(f"{entries[0]} ne se combine pas avec {loops[0]} (seul fade avec frame)")
    return mods


def _box(view_box: str, no: _No) -> tuple[int, int, int, int]:
    nums = view_box.split(" ")
    if len(nums) != 4:
        raise no("viewBox : quatre entiers")
    for v in nums:
        if not _INT.fullmatch(v):
            raise no(f"viewBox : {v} non entier")
    x, y, w, h = (int(v) for v in nums)
    return x, y, w, h


def _style(style: str, no: _No) -> dict[str, int | str]:
    out: dict[str, int | str] = {}
    order = ["x", "y", "w", "h", "period", "at"]
    keys: list[str] = []
    for item in style.split(";"):
        name, _, value = item.partition(":")
        key = name.removeprefix("--sk-") if name.startswith("--sk-") else None
        if key not in order:
            raise no(f"propriété de style inconnue : {name or item}")
        if key in out:
            raise no(f"{name} deux fois")
        keys.append(key)
        if key in ("period", "at"):
            m = _SECONDS.fullmatch(value)
            if m is None:
                raise no(f"{name} : des secondes (3.1s)")
            sec = _decimal(m[1])
            if not (Decimal("0.2") if key == "period" else Decimal(0)) <= sec <= 60:
                raise no(f"{name} : {'0.2' if key == 'period' else '0'} à 60 s")
            out[key] = f"{sec:f}"
        else:
            if not _INT.fullmatch(value):
                raise no(f"{name} : {value} non entier")
            out[key] = int(value)
    if keys != sorted(keys, key=order.index) or keys[:4] != order[:4]:
        raise no("style : --sk-x, --sk-y, --sk-w, --sk-h, puis --sk-period et --sk-at")
    return out


def _decimal(text: str) -> Decimal:
    try:
        return Decimal(text).normalize()
    except InvalidOperation:  # unreachable: the pattern admits numbers only
        raise _refused("durée illisible") from None


def _fault(line: str) -> str:
    """Why a line is not a layer: the first thing in it the language does not have, named."""
    if "&" in line:
        return "& (entité) n'est pas du rideau"
    if "<!" in line:
        return "<! (doctype, entité, commentaire, CDATA) n'est pas du rideau"
    tags = re.findall(r"<([A-Za-z?][\w:.-]*)", line)
    if not tags or tags[0] != "svg":
        return f"<{tags[0] if tags else line[:20]}> n'est pas un calque"
    for t in tags[1:]:
        if t != "path":
            return f"<{t}> n'est pas un calque"
    if (m := re.search(r"(?i)\b(?:xlink:)?href\b", line)) is not None:
        return f"{m.group(0)} n'est pas du rideau"
    if (m := re.search(r"(?i)\bon[a-z]+\s*=", line)) is not None:
        return f"{m.group(0).rstrip('= ')} (attribut d'événement) n'est pas du rideau"
    if re.search(r"(?i)url\(", line.replace("url(#curtain-d", "")):
        return "url() hors des motifs du rideau"
    if (m := re.search(r'<path class="curtain__(\w*)"', line)) is not None and m[1] not in ROLES:
        return f"rôle inconnu : {m[1]}"
    if (m := re.search(r'style="(?!--sk-|fill:url\(#curtain-d)([^"]*)"', line)) is not None:
        return f"propriété de style inconnue : {m[1]}"
    return "ne suit aucune forme du rideau"
