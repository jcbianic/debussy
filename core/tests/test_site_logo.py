"""The site's logo: `site/brand/logo/` is the only source, and the build turns each SVG into a page symbol coloured by the page
(`var(--moon)`, `var(--ink)`). A symbol that keeps a literal colour would not follow the theme, so the build refuses it."""

import importlib.util
import re
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parents[2] / "site"
LITERAL = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|(?:fill|stroke)=\"(?!none|var\()")


def build_module():
    spec = importlib.util.spec_from_file_location("site_build", SITE / "src" / "build.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_logo_symbol_of_the_page_follows_the_theme():
    symbols = build_module().logo_symbols()
    assert not LITERAL.findall(symbols)
    assert "var(--moon)" in symbols and "var(--ink)" in symbols


def test_the_build_refuses_a_symbol_that_keeps_a_literal_colour():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path class="moon" d="M0 0h1v1z"/><path fill="#2a3470" d="M2 2h1v1z"/></svg>'
    with pytest.raises(AssertionError, match="literal colour"):
        build_module().symbol(svg, "i-test")


def test_the_brand_folder_says_what_each_file_is_for():
    assert (SITE / "brand" / "logo" / "README.md").is_file()
    assert not (SITE / "brand" / "logo" / "debussy-mark-mask.svg").exists()
