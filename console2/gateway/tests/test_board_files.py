"""Les fichiers qui définissent le board « self », en lecture seule : GET /api/board/{kind}/files et /file?path=. Une liste fermée (domain/board_files.py) ;
tout le reste (traversée, absolu, hors liste, lien symbolique, trop gros, secret, autre board) répond 404, jamais un fichier hors de la liste."""
import os
from pathlib import Path

import pytest
from conftest import HOME

PIPELINE = '{"columns": ["todo", "done"]}\n'
YAML = "board: self\nmode: orchestrated\n"
FLOW_YAML = (Path(__file__).resolve().parents[3] / "operating/board-self.yaml").read_text()
FILES = {"operating/board-self.yaml": YAML, "operating/pipeline.json": PIPELINE, "operating/workflows.json": '{"flows": []}\n', "operating/proofs.json": "{}\n",
         "operating/improvement-themes.json": '{"themes": []}\n'}
EXTRA = ("operating/budget.json", "guildery.conf", "outside.json")


@pytest.fixture(scope="module", autouse=True)
def tree():
    """Écrit les fichiers d'operating dans le HOME factice, puis rend leur état d'avant : d'autres modules lisent pipeline.json et workflows.json."""
    before = {rel: (HOME / rel).read_bytes() if (HOME / rel).is_file() else None for rel in (*FILES, *EXTRA)}
    for rel, text in {**FILES, "operating/budget.json": '{"budget": 1}\n', "guildery.conf": "SECRET=1\n", "outside.json": "{}\n"}.items():
        (HOME / rel).parent.mkdir(parents=True, exist_ok=True)
        (HOME / rel).write_text(text)
    yield
    for rel, data in before.items():
        (HOME / rel).unlink(missing_ok=True)
        if data is not None:
            (HOME / rel).write_bytes(data)


def get(client, path, **kw):
    return client.get("/api/board/self/file", params={"path": path}, **kw)


def test_listing(client):
    r = client.get("/api/board/self/files")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    body = r.json()
    assert body["kind"] == "self"
    assert [f["path"] for f in body["files"]] == ["operating/board-self.yaml", "operating/improvement-themes.json", "operating/pipeline.json", "operating/workflows.json", "operating/proofs.json"]
    first = body["files"][0]
    assert set(first) == {"path", "label", "format", "bytes"} and first["format"] == "yaml" and first["bytes"] == len(YAML)
    assert all(f["format"] == "json" for f in body["files"][1:])


def test_content_is_raw_text_json(client):
    r = get(client, "operating/pipeline.json")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store" and r.headers["content-type"].startswith("application/json")
    assert r.json() == {"kind": "self", "path": "operating/pipeline.json", "format": "json", "bytes": len(PIPELINE), "text": PIPELINE}


def test_an_absent_file_is_left_out_of_the_listing_and_404(client):
    (HOME / "operating/proofs.json").rename(HOME / "operating/proofs.json.away")
    try:
        assert "operating/proofs.json" not in [f["path"] for f in client.get("/api/board/self/files").json()["files"]]
        assert get(client, "operating/proofs.json").status_code == 404
    finally:
        (HOME / "operating/proofs.json.away").rename(HOME / "operating/proofs.json")


def _link_in_operating():
    link = HOME / "operating/workflows.json"
    os.replace(link, HOME / "operating/workflows.json.real")
    os.symlink(HOME / "outside.json", link)


def test_a_symlink_in_operating_is_404(client):
    _link_in_operating()
    try:
        assert get(client, "operating/workflows.json").status_code == 404
        assert "operating/workflows.json" not in [f["path"] for f in client.get("/api/board/self/files").json()["files"]]
    finally:
        (HOME / "operating/workflows.json").unlink()
        os.replace(HOME / "operating/workflows.json.real", HOME / "operating/workflows.json")


def test_a_file_over_the_ceiling_is_404(client):
    p = HOME / "operating/proofs.json"
    p.write_text('{"x": "' + "a" * 262144 + '"}')
    try:
        assert get(client, "operating/proofs.json").status_code == 404
    finally:
        p.write_text(FILES["operating/proofs.json"])


def test_a_secret_is_404(client):
    p = HOME / "operating/proofs.json"
    p.write_text('{"k": "-----BEGIN PRIVATE KEY"}')
    try:
        r = get(client, "operating/proofs.json")
        assert r.status_code == 404 and b"PRIVATE KEY" not in r.content
    finally:
        p.write_text(FILES["operating/proofs.json"])


@pytest.mark.parametrize("bad", [
    "", "operating/", "operating", "operating/missing.json", "operating/budget.json", "guildery.conf", "outside.json", "operating/modules.json",
    "../outside.json", "operating/../outside.json", "operating/../guildery.conf", "operating/%2e%2e/guildery.conf", "operating%2Fbudget.json",
    "operating/..%2fguildery.conf", "operating/pipeline.json/", "operating//pipeline.json", "./operating/pipeline.json", "operating/./pipeline.json",
    "/operating/pipeline.json", "/etc/passwd", str(HOME / "operating/pipeline.json"), "operating\\pipeline.json", "operating/pipeline.json\x00.md",
    "Operating/pipeline.json", "operating/Pipeline.json", "operating/pipeline.json?x=1", "operating/pipeline.json#x", "file:///etc/passwd",
])
def test_everything_else_is_404(client, bad):
    r = get(client, bad)
    assert r.status_code == 404, bad
    assert b"SECRET" not in r.content and b"columns" not in r.content


def test_encoded_traversal_in_raw_query_is_404(client):
    for raw in ("operating/%2e%2e/guildery.conf", "operating%2F..%2Fguildery.conf", "operating/..%252fguildery.conf"):
        assert client.get("/api/board/self/file?path=" + raw).status_code == 404


def test_missing_param_is_404(client):
    assert client.get("/api/board/self/file").status_code == 404


@pytest.mark.parametrize("kind", ["production", "x", "SELF", "self%2f.."])
def test_other_boards_are_404(client, kind):
    assert client.get(f"/api/board/{kind}/files").status_code == 404
    assert client.get(f"/api/board/{kind}/file", params={"path": "operating/pipeline.json"}).status_code == 404


def test_write_methods_are_405(client):
    for route in ("/api/board/self/files", "/api/board/self/file?path=operating/pipeline.json"):
        for method in ("post", "put", "patch", "delete"):
            assert getattr(client, method)(route).status_code == 405, (route, method)


# ------------------------------------------------------------------ /api/board/{kind}/flow : le board décrit par operating/board-self.yaml

@pytest.fixture
def flow_file():
    """Le vrai operating/board-self.yaml dans le HOME factice, retiré ensuite (le module écrit un YAML court pour les autres tests)."""
    p = HOME / "operating/board-self.yaml"
    before = p.read_text()
    p.write_text(FLOW_YAML)
    yield p
    p.write_text(before)


def test_flow_is_the_described_board(client, flow_file):
    r = client.get("/api/board/self/flow")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    body = r.json()
    assert set(body) == {"kind", "mode", "columns", "steps"} and body["kind"] == "self" and body["mode"] == "orchestrated"
    assert body["columns"][0] == {"id": "frame", "label": "Cadrage", "steps": ["framing", "awaiting-verdict"]}
    by_id = {s["id"]: s for s in body["steps"]}
    framing = by_id["framing"]
    assert set(framing) == {"id", "label", "column", "optional", "enters", "exits"} and framing["column"] == "frame" and framing["optional"] is False
    assert set(framing["enters"][0]) == {"from", "when"} and framing["enters"][0]["from"] == "start"
    assert [set(x) for x in framing["exits"]] == [{"to", "when"}, {"to", "when", "verdict"}]
    assert framing["exits"][0]["to"] == "awaiting-verdict" and "verdict" not in framing["exits"][0]
    assert framing["exits"][1]["verdict"] == "close"
    assert by_id["validation"]["optional"] is True and by_id["go-sent"]["optional"] is True and by_id["landing"]["optional"] is False


def test_flow_steps_agree_with_the_console_steps(client, flow_file):
    """Les étapes du board décrit sont celles de la passerelle (steps.STEPS, « En atterrissage » comprise), dans l'ordre."""
    from guildery_gateway.steps import STEPS
    got = [(s["id"], s["label"]) for s in client.get("/api/board/self/flow").json()["steps"]]
    assert got == [(s.id, s.label) for s in STEPS]


@pytest.mark.parametrize("kind", ["production", "x", "SELF", "self%2f.."])
def test_flow_of_another_board_is_404(client, flow_file, kind):
    assert client.get(f"/api/board/{kind}/flow").status_code == 404


def test_flow_without_its_file_is_404(client, flow_file):
    flow_file.rename(flow_file.with_suffix(".away"))
    try:
        assert client.get("/api/board/self/flow").status_code == 404
    finally:
        flow_file.with_suffix(".away").rename(flow_file)


def test_flow_with_invalid_yaml_is_404(client, flow_file):
    flow_file.write_text("board: self\nmode: orchestrated\ncolumns: [a, b\n")
    assert client.get("/api/board/self/flow").status_code == 404
    flow_file.write_text("board: self\nmode: orchestrated\n")   # lisible, mais pas un flux (ni colonnes ni étapes)
    assert client.get("/api/board/self/flow").status_code == 404


def test_flow_write_methods_are_405(client):
    for method in ("post", "put", "patch", "delete"):
        assert getattr(client, method)("/api/board/self/flow").status_code == 405, method
