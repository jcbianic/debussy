"""`HubHttp`, the Hub as a runner sees it across the network (card 300, 300-3.1, ADR 0106 D6): standard library only, a self-signed certificate
pinned by its fingerprint, compared before a single byte leaves. The doors here are real TLS listeners on 127.0.0.1."""

import contextlib
import hashlib
import socket
import ssl
import subprocess
import threading
import time
from contextlib import contextmanager

import pytest
import uvicorn

from debussy.kernel.director import Directors
from debussy.kernel.errors import DomainError
from debussy.runners import Hub, HubHttp, Report
from debussy_gateway.door import create_door

pytestmark = pytest.mark.slow


def certificate(folder):
    """A self-signed certificate and its key, as `debussy start` makes them (the CLI's, which this edge names not): the fingerprint."""
    cert, key = folder / "cert.pem", folder / "key.pem"
    argv = ["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-subj", "/CN=door"]
    subprocess.run([*argv, "-keyout", str(key), "-out", str(cert)], check=True, capture_output=True)
    return cert, key, hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@contextmanager
def listening(app, cert, key):
    port = free_port()
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, ssl_certfile=str(cert), ssl_keyfile=str(key), log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server.started
        yield f"https://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(10)


def test_the_runner_token_never_leaves_for_a_hub_whose_fingerprint_changed(tmp_path):
    cert, key, _ = certificate(tmp_path)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    heard: list[bytes] = []
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(10)

        def accept():
            try:
                raw, _ = listener.accept()
                with context.wrap_socket(raw, server_side=True) as tls:
                    tls.settimeout(2)
                    with contextlib.suppress(OSError):  # the client left at once: nothing was said
                        heard.append(tls.recv(65536))
            except OSError:
                pass

        thread = threading.Thread(target=accept, daemon=True)
        thread.start()
        url = f"https://127.0.0.1:{listener.getsockname()[1]}"
        hub = HubHttp(url, "0" * 64, "un-atelier", "le-jeton-secret")
        with pytest.raises(DomainError) as refused:
            hub.pending(0, 0)
        thread.join(10)
    assert refused.value.code == "FINGERPRINT"
    assert not any(heard), "bytes reached a hub that is not the one pinned"
    assert "le-jeton-secret" not in str(refused.value)


def test_hub_http_plays_the_scenario_of_the_in_memory_hub(world, tmp_path):
    cert, key, fingerprint = certificate(tmp_path)
    runtime = world.debussy.settings.runtime
    (runtime / "skills").mkdir(parents=True, exist_ok=True)
    (runtime / "skills" / "a.txt").write_text("le contenu du siège")
    runners = world.debussy.runners
    joined = runners.join("jc", "laptop")
    with listening(create_door(world.debussy, directors=Directors(tmp_path / "director"), watch_every=0), cert, key) as url:
        hub: Hub = HubHttp(url, fingerprint, joined.id, joined.token)
        assert hub.pending(0, 0) == []
        order = runners.order(joined.id, "probe.ping", "corps", "ref-1")
        (got,) = hub.pending(0, 5)
        assert (got.id, got.kind, got.body, got.ref) == (order.id, "probe.ping", "corps", "ref-1")
        assert hub.pending(order.id, 0) == []
        taken = hub.take(order.id)
        assert taken.secret and runners.taken_with(taken.secret).id == order.id
        with pytest.raises(DomainError) as again:
            hub.take(order.id, "pas-le-secret")  # a wrong former is still refused
        assert again.value.code == "TAKEN"
        first = taken.secret
        taken = hub.take(order.id)  # a take whose answer was lost: its own runner takes it again, secretless
        assert taken.secret != first and runners.taken_with(taken.secret).id == order.id and runners.taken_with(first) is None
        first, taken = taken.secret, hub.take(order.id, taken.secret)  # a runner back from a restart presents its former
        assert taken.secret != first and runners.taken_with(taken.secret).id == order.id
        assert hub.push(order.id, 0, b"abc") == 3
        assert hub.push(order.id, 0, b"abc") == 3  # again at the offset: kept once
        assert hub.push(order.id, 3, b"def") == 6
        with pytest.raises(DomainError) as gap:
            hub.push(order.id, 9, b"x")
        assert gap.value.code == "OFFSET" and "attendu 6" in gap.value.why
        assert runners.stream(order.id).read_bytes() == b"abcdef"
        hub.report(order.id, Report(code=0, why="fini", native="n-1", transcript="t-1"))
        assert runners.orders_of("ref-1")[0].report.native == "n-1"
        data, etag = hub.file("runtime:skills/a.txt")
        assert data == "le contenu du siège".encode() and etag == hashlib.sha256(data).hexdigest()
        with pytest.raises(DomainError) as outside:
            hub.file("runtime:debussy.sqlite")
        assert outside.value.code == "FILE"
    with pytest.raises(DomainError):  # a token that is not the runner's: the door answers 401
        HubHttp(url, fingerprint, joined.id, "faux").pending(0, 0)


def test_a_machine_sees_the_door_s_fingerprint_and_joins_pinned_to_it(world, tmp_path, monkeypatch):
    from debussy_gateway import director

    monkeypatch.setattr(director, "PAUSE", 0)
    cert, key, fingerprint = certificate(tmp_path)
    (tmp_path / "director").mkdir()
    (tmp_path / "director" / "director.key").write_text("la-cle\n")
    logins = Directors(tmp_path / "director")
    logins.welcome(logins.invite("jc", "JC"), "un-mot-de-passe")
    with listening(create_door(world.debussy, directors=logins, watch_every=0), cert, key) as url:
        assert HubHttp.fingerprint_of(url) == fingerprint
        first = HubHttp.join(url, fingerprint, login="jc", password="un-mot-de-passe", name="laptop")
        again = HubHttp.join(url, fingerprint, login="jc", password="un-mot-de-passe", name="laptop", id=first.id, token=first.token)
        assert again.id == first.id and again.token != first.token  # renewed from its own folder: the same runner, a new token
        assert HubHttp(url, fingerprint, again.id, again.token).pending(0, 0) == []
        with pytest.raises(DomainError) as wrong:
            HubHttp.join(url, fingerprint, login="jc", password="faux faux faux", name="laptop")
        assert wrong.value.code == "WRONG_LOGIN"
        with pytest.raises(DomainError) as unpinned:  # the password does not leave for another certificate
            HubHttp.join(url, "0" * 64, login="jc", password="un-mot-de-passe", name="laptop")
        assert unpinned.value.code == "FINGERPRINT"
