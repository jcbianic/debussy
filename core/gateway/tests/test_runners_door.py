"""The door of the runners as a service of its own (card 300, 300-2.2, ADR 0106 D6): a second listen, in TLS, that serves `/runners/*`
(but `GET /runners`, the Director's) and `/cli`, and nothing else. The tests check what it serves, and once a real TLS handshake
whose certificate the client pins by its fingerprint."""

import hashlib
import json
import socket
import ssl
import subprocess
import threading
import time
import urllib.request

import pytest
import uvicorn
from fastapi.testclient import TestClient

from debussy.kernel.director import Directors
from debussy_gateway import director
from debussy_gateway.door import create_door


@pytest.fixture
def directors(tmp_path):
    (tmp_path / "director").mkdir()
    (tmp_path / "director" / "director.key").write_text("la-cle\n")
    kept = Directors(tmp_path / "director")
    kept.welcome(kept.invite("jc", "JC"), "un-mot-de-passe")
    return kept


def test_the_door_serves_the_runners_routes_and_cli_and_nothing_else(world, directors, monkeypatch):
    monkeypatch.setattr(director, "PAUSE", 0)
    with TestClient(create_door(world.debussy, directors=directors, watch_every=0)) as door:
        assert door.get("/health").json() == {"ok": True}
        joined = door.post("/runners/join", json={"login": "jc", "password": "un-mot-de-passe", "name": "m", "protocol": 1})
        assert joined.status_code == 200
        auth = {"authorization": f"Bearer {joined.json()['token']}"}
        assert door.get(f"/runners/{joined.json()['id']}/orders", headers=auth).json() == []
        assert (
            door.post("/cli", json={"argv": ["session", "list"], "cwd": "/", "env": {}}).status_code == 401
        )  # a run token, not a Director's
        # the Director's routes are not here, whatever badge is shown: the key's, the login's…
        for path in ("/runners", "/sessions", "/cards", "/director/session", "/changes", "/instance"):
            assert door.get(path, headers={"authorization": "Bearer la-cle"}).status_code == 404, path


def test_the_door_answers_in_tls_and_its_certificate_is_the_one_pinned_by_fingerprint(world, directors, tmp_path):
    cert, key = (
        tmp_path / "cert.pem",
        tmp_path / "key.pem",
    )  # made as `debussy start` makes it, which is the CLI's, and this edge names no other
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "ec",
            "-pkeyopt",
            "ec_paramgen_curve:prime256v1",
            "-nodes",
            "-subj",
            "/CN=door",
            "-keyout",
            str(key),
            "-out",
            str(cert),
        ],
        check=True,
        capture_output=True,
    )
    fingerprint = hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    config = uvicorn.Config(
        create_door(world.debussy, directors=directors, watch_every=0),
        host="127.0.0.1",
        port=port,
        ssl_certfile=str(cert),
        ssl_keyfile=str(key),
        log_level="warning",
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server.started
        with pytest.raises(
            OSError, match="CERTIFICATE_VERIFY_FAILED"
        ):  # a client that checks the chain refuses a self-signed certificate: it pins instead
            urllib.request.urlopen(f"https://127.0.0.1:{port}/health", timeout=3)
        with socket.create_connection(("127.0.0.1", port), timeout=3) as raw:
            pinned = ssl.create_default_context()
            pinned.check_hostname, pinned.verify_mode = False, ssl.CERT_NONE
            with pinned.wrap_socket(raw, server_hostname="127.0.0.1") as tls:
                assert hashlib.sha256(tls.getpeercert(binary_form=True) or b"").hexdigest() == fingerprint
        unverified = ssl._create_unverified_context()
        with urllib.request.urlopen(f"https://127.0.0.1:{port}/health", timeout=3, context=unverified) as r:
            assert json.load(r) == {"ok": True}
    finally:
        server.should_exit = True
        thread.join(10)
