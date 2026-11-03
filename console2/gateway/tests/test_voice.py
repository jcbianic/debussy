"""L'extension Voix par la passerelle : /api/voice/transcribe, /warm, /speak. Le code est celui de guildery.service.voice (testé seul dans
tests/guildery/test_voice.py) : ici le transport, ses gardes (les mêmes que /api/command) et l'annonce `features: voice`. Un faux
bin/voice dont les workers ne sont pas installés (sortie 2) : les chemins « un seul coup », comme sur une machine sans GPU."""
import stat

import pytest
from conftest import AUTH_FILE, signed_cookie, write_credentials
from fastapi.testclient import TestClient

from guildery.service.talk import Message
from guildery_gateway import auth, voice
from guildery_gateway.app import app

FAKE = """#!/bin/sh
case "$1" in
  serve|speak-serve) echo "voice: pas installé" >&2; exit 2 ;;
  transcribe) echo '{"text": "bonjour la passerelle", "audio_s": 1.0}' ;;
  speak) cat >/dev/null; printf 'RIFFun'; printf 'deux' ;;
esac
"""
COOKIE = {}


@pytest.fixture(autouse=True)
def fake_voice(tmp_path, monkeypatch):
    fake = tmp_path / "voice"
    fake.write_text(FAKE)
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setattr(voice, "_voice", voice.Voice(fake, tmp_path / "lexicon.tsv"))   # le service de ce processus, sur le faux bin/voice
    COOKIE["v"] = signed_cookie(write_credentials())
    monkeypatch.setattr(auth, "_bind", "0.0.0.0")
    yield
    AUTH_FILE.unlink(missing_ok=True)


def gw(session=True, host="127.0.0.1:8910", headers=None):
    h = {"x-guildery-session": COOKIE["v"]} if session else {}
    return TestClient(app, base_url=f"http://{host}", client=("127.0.0.1", 50000), headers={**h, **(headers or {})})


def test_the_snapshot_announces_the_extension():
    assert "voice" in gw().get("/api/state").json()["features"]


def test_transcribe_returns_the_text_of_the_recording():
    r = gw().post("/api/voice/transcribe", content=b"webm", headers={"content-type": "audio/webm"})
    assert (r.status_code, r.json()) == (200, {"text": "bonjour la passerelle"})


def test_partial_needs_the_resident_worker():
    r = gw().post("/api/voice/transcribe?partial=1&from=2", content=b"webm", headers={"content-type": "audio/webm"})
    assert r.status_code == 503 and "pas installé" in r.json()["error"]


@pytest.mark.parametrize("query, body, status", [("", b"", 400), ("?partial=1&from=abc", b"x", 400), ("?partial=1&from=301", b"x", 400),
                                                 ("", b"x" * (4 * 1024 * 1024 + 1), 413)])
def test_transcribe_refuses_before_any_work(query, body, status):
    r = gw().post(f"/api/voice/transcribe{query}", content=body, headers={"content-type": "audio/webm"})
    assert r.status_code == status and "error" in r.json()


@pytest.mark.parametrize("path", ["/api/voice/transcribe", "/api/voice/warm", "/api/voice/speak"])
def test_the_writes_guards_are_the_commands_own(path):
    kw = {"content": b"{}", "headers": {"content-type": "application/json"}}
    assert gw(session=False).post(path, **kw).status_code == 401   # login revérifié à chaque écriture
    assert gw(headers={"origin": "http://evil.example"}).post(path, **kw).status_code == 403   # un navigateur direct
    assert gw(host="evil.example").post(path, **kw).status_code == 403   # DNS rebinding


def test_speak_streams_a_sample_as_wav():
    r = gw().post("/api/voice/speak", json={"sample": True, "voice": "fr_FR-upmc-medium"})
    assert (r.status_code, r.headers["content-type"], r.content) == (200, "audio/wav", b"RIFFundeux")
    assert r.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("body, status", [({"sample": True, "voice": "nope"}, 400), ({"thread": "t", "message": "absent.md"}, 404)])
def test_speak_refuses_before_any_audio(body, status):
    r = gw().post("/api/voice/speak", json=body)
    assert r.status_code == status and "error" in r.json()


def test_speak_reads_the_guildery_message_on_disk_never_the_pages_text(monkeypatch):
    def msg(file, who, body):
        return Message(file=file, who=who, handled=True, inbound=who == "director", mtime=0.0, at="", thread="t", to="", sender="", body=body, attachments=())
    msgs = [msg("m.md", "guildery", "# Titre\n\nBonjour **Jean**."), msg("d.md", "director", "pas de lui")]
    monkeypatch.setattr(voice, "talk_service", lambda: type("T", (), {"messages": lambda self: msgs})())
    assert voice.message_body("t", "m.md") == msgs[0].body
    assert voice.message_body("t", "d.md") is None   # un message du Directeur n'est pas lu
    assert voice.message_body("autre", "m.md") is None
    r = gw().post("/api/voice/speak", json={"thread": "t", "message": "m.md", "text": "ignoré"})
    assert (r.status_code, r.content) == (200, b"RIFFundeux")


def test_warm_never_waits_and_refuses_an_unknown_voice():
    assert gw().post("/api/voice/warm", json={}).status_code == 204
    assert gw().post("/api/voice/warm", json={"voice": "nope"}).status_code == 400
