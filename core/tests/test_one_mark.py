"""One mark: `site/brand/logo/` is the only source, and the console keeps two copies of it (the favicon follows the system's theme, the
sidebar's disc is light in every palette). A copy that drifts is the evil card 326 corrects, so each stays identical to its source."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
COPIES = {
    "core/console/public/debussy.svg": "site/brand/logo/debussy-mark-16.svg",  # the favicon
    "core/console/public/debussy-mark.svg": "site/brand/logo/debussy-mark.svg",  # the sidebar's fallback image
}


@pytest.mark.proves("326:C1")
@pytest.mark.parametrize("copy", COPIES)
def test_the_console_draws_the_site_s_mark(copy: str):
    assert (ROOT / copy).read_bytes() == (ROOT / COPIES[copy]).read_bytes()
