"""icon: the instance's icon, a file of its repository that `icon` in its `debussy.toml` names, as the console changes it, and the
favicon drawn from it.

    kind(content)           the image's file suffix, read from its first bytes (PNG, JPEG, GIF, WebP, ICO, SVG), or None
    target(icon, suffix)    where a new icon is written: the declared one's path with the new suffix, else `icon<suffix>`
    with_icon(text, icon)   the definition's text with `icon` set in its [instance] table; the rest of the file as it was
    favicon(content)        an SVG favicon: the icon fitted on a white rounded tile, as Debussy's own

The file stays the truth: the console writes it, a restart applies a definition that changed (an icon written over the declared one
is served at once)."""

from __future__ import annotations

import base64
import json
import re
from pathlib import PurePosixPath

from debussy.kernel.errors import invalid

ICON_BYTES = 512 * 1024  # the most an icon may weigh: the favicon carries it whole
MEDIA = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".svg": "image/svg+xml",
}
TABLE = re.compile(r"\s*\[\s*instance\s*\]\s*(#.*)?")
HEADER = re.compile(r"\s*\[")
ICON_KEY = re.compile(r"\s*icon\s*=")


def kind(content: bytes) -> str | None:
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if content.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ".webp"
    if content.startswith(b"\x00\x00\x01\x00"):
        return ".ico"
    head = content[:4096].removeprefix(b"\xef\xbb\xbf").lstrip().lower()
    if head.startswith((b"<?xml", b"<svg", b"<!--", b"<!doctype svg")) and b"<svg" in head:
        return ".svg"
    return None


def checked(content: bytes, *, most: int | None = ICON_BYTES) -> str:
    """The suffix of an image of a known kind, no heavier than `most` (None: any weight); else INVALID."""
    if most is not None and len(content) > most:
        raise invalid("BAD_ICON", f"une icône de {most // 1024} Kio au plus (celle-ci : {len(content) // 1024} Kio)")
    suffix = kind(content)
    if suffix is None:
        raise invalid("BAD_ICON", "une image PNG, JPEG, GIF, WebP, ICO ou SVG est attendue")
    return suffix


def target(icon: str | None, suffix: str) -> str:
    return str(PurePosixPath(icon).with_suffix(suffix)) if icon else f"icon{suffix}"


def with_icon(text: str, icon: str) -> str:
    """Its `icon` line replaced, or one added after the table's last key; INVALID when the file has no [instance] table to edit."""
    lines = text.splitlines(keepends=True)
    start = next((n for n, line in enumerate(lines) if TABLE.fullmatch(line.rstrip("\r\n"))), None)
    if start is None:
        raise invalid("BAD_INSTANCE", "pas de table [instance] où écrire l'icône")
    end = next((n for n in range(start + 1, len(lines)) if HEADER.match(lines[n])), len(lines))
    line = f"icon = {json.dumps(icon)}\n"  # a TOML basic string
    for n in range(start + 1, end):
        if ICON_KEY.match(lines[n]):
            lines[n] = line
            return "".join(lines)
    keys = [n for n in range(start + 1, end) if lines[n].strip() and not lines[n].lstrip().startswith("#")]
    at = (keys[-1] if keys else start) + 1
    if not lines[at - 1].endswith("\n"):
        lines[at - 1] += "\n"
    lines.insert(at, line)
    return "".join(lines)


def favicon(content: bytes) -> str:
    """The icon must be of a known kind (`kind`), whatever its weight: a browser draws it inside the SVG, which loads nothing else."""
    suffix = checked(content, most=None)
    data = f"data:{MEDIA[suffix]};base64,{base64.b64encode(content).decode()}"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" fill="#fff"/>'
        f'<image href="{data}" x="6" y="6" width="52" height="52" preserveAspectRatio="xMidYMid meet"/></svg>'
    )
