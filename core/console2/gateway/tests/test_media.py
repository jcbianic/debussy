"""La route de médias des fiches de PR : GET /api/review/media?path=bridge/review/... bornée par une liste blanche stricte.
Chaque tentative de sortie (traversée, lien symbolique, extension, préfixe) répond 404, jamais un fichier hors de bridge/review."""
import os
import urllib.parse

import pytest
from conftest import HOME, put

from guildery_gateway import media

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


@pytest.fixture(scope="module", autouse=True)
def tree():
    for rel, data in {"bridge/review/pr-7-avant.png": PNG, "bridge/review/promo/pr-7.mp4": b"x" * 1000, "bridge/review/pr-7.webm": b"w" * 10,
                      "bridge/review/pr-7.html": b"<script>1</script>", "bridge/review/src-x/pr-7.png": PNG, "bridge/review/.hidden.png": PNG,
                      "bridge/review/pr-7.PNG": PNG}.items():
        p = HOME / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    put("secret.png", "hors de bridge/review")
    put("memory/journal/note.png", "hors de bridge/review")
    (HOME / "outside").mkdir(exist_ok=True)
    (HOME / "outside/leak.png").write_bytes(PNG)
    link = HOME / "bridge/review/leak.png"
    if not link.is_symlink():
        os.symlink(HOME / "outside/leak.png", link)
    dlink = HOME / "bridge/review/linkdir"
    if not dlink.is_symlink():
        os.symlink(HOME / "outside", dlink)
    inside = HOME / "bridge/review/alias.png"
    if not inside.is_symlink():
        os.symlink(HOME / "bridge/review/pr-7-avant.png", inside)


def get(client, path, **kw):
    return client.get("/api/review/media", params={"path": path}, **kw)


def test_served_with_fixed_types(client):
    r = get(client, "bridge/review/pr-7-avant.png")
    assert r.status_code == 200 and r.content == PNG
    assert r.headers["content-type"] == "image/png" and r.headers["x-content-type-options"] == "nosniff"
    v = get(client, "bridge/review/promo/pr-7.mp4")
    assert v.status_code == 200 and v.headers["content-type"] == "video/mp4"
    assert get(client, "bridge/review/pr-7.webm").headers["content-type"] == "video/webm"
    assert get(client, "bridge/review/pr-7.PNG").headers["content-type"] == "image/png"


def test_range_for_video(client):
    r = get(client, "bridge/review/promo/pr-7.mp4", headers={"Range": "bytes=0-9"})
    assert r.status_code == 206 and len(r.content) == 10 and r.headers["content-range"] == "bytes 0-9/1000"


@pytest.mark.parametrize("bad", [
    "", "bridge/review/", "bridge/review", "bridge/review/missing.png",
    "../secret.png", "bridge/review/../../secret.png", "bridge/review/../memory/journal/note.png", "bridge/review/promo/../../../secret.png",
    "bridge/review/%2e%2e/secret.png", "bridge/review/..%2fsecret.png", "bridge/review/promo/..", "bridge/review//pr-7.webm",
    "/etc/passwd", "/bridge/review/pr-7.webm", str(HOME / "bridge/review/pr-7.webm"), "bridge\\review\\pr-7.webm", "bridge/review/pr-7.webm\x00.png",
    "memory/journal/note.png", "secret.png", "bridge/reviews/pr-7.webm", "bridge/review.png", "Bridge/review/pr-7.webm",
    "bridge/review/pr-7.html", "bridge/review/pr-7.md", "bridge/review/pr-7", "bridge/review/.hidden.png", "bridge/review/src-x/pr-7.png",
    "bridge/review/leak.png", "bridge/review/linkdir/leak.png", "bridge/review/alias.png", "bridge/review/promo", "bridge/review/pr-7.webm/",
    "bridge/review/" + "a/" * 200 + "x.png", "bridge/review/" + "a" * 400 + ".png", "bridge/review/pr 7.webm", "bridge/review/pr-7.webm?x=1",
    "file:///etc/passwd", "bridge/review/pr-7.webm#x",
])
def test_everything_else_is_404(client, bad):
    r = get(client, bad)
    assert r.status_code == 404, bad
    assert b"PNG" not in r.content and b"root:" not in r.content


def test_encoded_traversal_in_raw_query_is_404(client):
    for raw in ("bridge/review/%2e%2e/%2e%2e/secret.png", "bridge%2Freview%2F..%2F..%2Fsecret.png", "bridge/review/..%252fsecret.png"):
        assert client.get("/api/review/media?path=" + raw).status_code == 404


def test_missing_param_and_post(client):
    assert client.get("/api/review/media").status_code == 404
    assert client.post("/api/review/media?path=" + urllib.parse.quote("bridge/review/pr-7-avant.png")).status_code in (404, 405)


def test_resolve_unit():
    assert media.resolve("bridge/review/pr-7-avant.png")[1] == "image/png"
    assert media.resolve("bridge/review/../x.png") is None and media.resolve(None) is None and media.resolve(5) is None
