"""L'extension Voix par la passerelle : /api/voice/transcribe, /warm, /speak. Le code est celui de guildery.service.voice (testé seul dans
tests/guildery/test_voice.py) : ici le transport, ses gardes (les mêmes que /api/command) et l'annonce `features: voice`. Un faux
bin/voice dont les workers ne sont pas installés (sortie 2) : les chemins « un seul coup », comme sur une machine sans GPU."""
import stat

import pytest
from conftest import AUTH_FILE, signed_cookie, write_credentials
from fastapi.testclient import TestClient

from guildery.service.switches import Switches
from guildery.service.talk import Message
from guildery_gateway import auth, voice
from guildery_gateway.app import app

FAKE = """#!/bin/sh
case "$1" in
  serve|speak-serve) echo "voice: pas installé" >&2; exit 2 ;;
  status) echo '{"dir": "/v", "dictation": false, "reading": false, "gpu": ""}' ;;
  setup) echo "installation"; exit 0 ;;
  remove) echo '{"dir": "/v", "removed": ["hf", "venv"]}' ;;
  transcribe) echo '{"text": "bonjour la passerelle", "audio_s": 1.0}' ;;
  speak) cat >/dev/null; printf 'RIFFun'; printf 'deux' ;;
esac
"""
COOKIE = {}


def state_home():
    from guildery_gateway.paths import state_home as home
    return home()


def voice_flag():
    return state_home() / "operating/VOICE_OFF"


@pytest.fixture(autouse=True)
def fake_voice(tmp_path, monkeypatch):
    fake = tmp_path / "voice"
    fake.write_text(FAKE)
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setattr(voice, "_voice", voice.Voice(fake, tmp_path / "lexicon.tsv", setup_log=tmp_path / "setup.log",
                                                     off=lambda: Switches(state_home()).on("VOICE_OFF")))   # le service de ce processus, sur le faux bin/voice
    COOKIE["v"] = signed_cookie(write_credentials())
    monkeypatch.setattr(auth, "_bind", "0.0.0.0")
    voice_flag().unlink(missing_ok=True)
    yield
    voice_flag().unlink(missing_ok=True)   # le state home est celui de toute la session : le drapeau ne survit pas au test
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


@pytest.mark.parametrize("path", ["/api/voice/transcribe", "/api/voice/warm", "/api/voice/speak", "/api/voice/state", "/api/voice/remove"])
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


def test_the_extensions_page_lists_the_modules_and_the_voice_state():
    d = gw().get("/api/extensions").json()
    rows = {e["id"]: e for e in d["extensions"]}
    assert {"voix", "discord", "vpn"} <= set(rows)
    assert rows["voix"]["on"] and rows["voix"]["switchable"] and rows["voix"]["cut"] is None
    assert rows["voix"]["voice"] == {"dir": "/v", "dictation": False, "reading": False, "gpu": "", "setup": {"state": "idle", "tail": []}}
    assert "voice" not in rows["discord"] and d["commands"] == ["voice-setup", "voice-state", "voice-remove", "switch-set"] and d["rev"]
    assert "extensions-registry" in gw().get("/api/state").json()["features"]


def test_a_module_with_a_switch_is_off_when_guildery_conf_says_so(monkeypatch):
    from guildery_gateway import extensions
    monkeypatch.setattr(extensions, "settings", lambda: type("S", (), {"words": lambda self, k: ["discord"]})())
    rows = {e["id"]: e for e in extensions.view()["extensions"]}
    assert (rows["discord"]["on"], rows["discord"]["switchable"], rows["vpn"]["on"]) == (False, True, True)


def _discord_row(monkeypatch, conf_off=()):
    from guildery_gateway import extensions
    monkeypatch.setattr(extensions, "settings", lambda: type("S", (), {"words": lambda self, k: list(conf_off)})())
    d = extensions.view()
    return {e["id"]: e for e in d["extensions"]}["discord"], d


def test_discord_is_cut_by_the_flag_or_by_the_conf_and_the_row_says_which(monkeypatch):
    from guildery_gateway.paths import state_home
    flag = state_home() / "operating/DISCORD_OFF"
    row, d = _discord_row(monkeypatch)
    assert (row["on"], row.get("cut")) == (True, None) and "switch-set" in d["commands"]
    flag.parent.mkdir(parents=True, exist_ok=True)
    flag.write_text("discord off by Director via console\n")
    try:
        assert (lambda r: (r["on"], r["cut"]))(_discord_row(monkeypatch)[0]) == (False, "flag")
        assert (lambda r: (r["on"], r["cut"]))(_discord_row(monkeypatch, ["discord"])[0]) == (False, "conf")   # les deux : seul guildery.conf rallume
    finally:
        flag.unlink(missing_ok=True)
    assert (lambda r: (r["on"], r["cut"]))(_discord_row(monkeypatch, ["discord"])[0]) == (False, "conf")


def test_the_vpn_row_is_cut_by_remote_hold_or_by_the_conf(monkeypatch):
    from guildery_gateway import extensions
    from guildery_gateway.paths import state_home

    def vpn(conf_off=()):
        monkeypatch.setattr(extensions, "settings", lambda: type("S", (), {"words": lambda self, k: list(conf_off)})())
        return {e["id"]: e for e in extensions.view()["extensions"]}["vpn"]
    hold = state_home() / "operating/REMOTE_HOLD"
    row = vpn()
    assert (row["on"], row["switchable"], row.get("cut")) == (True, True, None)
    assert (lambda r: (r["on"], r["cut"]))(vpn(["vpn"])) == (False, "conf")
    hold.parent.mkdir(parents=True, exist_ok=True)
    hold.write_text("remote off by Director via console\n")
    try:
        assert (lambda r: (r["on"], r["cut"]))(vpn()) == (False, "flag")
    finally:
        hold.unlink(missing_ok=True)


def test_the_extensions_route_shows_discord_cut_by_its_flag():
    from guildery_gateway.paths import state_home
    flag = state_home() / "operating/DISCORD_OFF"
    flag.parent.mkdir(parents=True, exist_ok=True)
    flag.write_text("discord off by Director via console\n")
    try:
        rows = {e["id"]: e for e in gw().get("/api/extensions").json()["extensions"]}
    finally:
        flag.unlink(missing_ok=True)
    assert (rows["discord"]["on"], rows["discord"]["cut"]) == (False, "flag")


def test_the_setup_starts_in_the_background_once():
    import time
    r = gw().post("/api/voice/setup", json={})
    assert (r.status_code, r.json()) == (202, {"ok": True})
    for _ in range(100):
        s = gw().get("/api/extensions").json()["extensions"]
        state = next(e for e in s if e["id"] == "voix")["voice"]["setup"]
        if state["state"] == "done":
            break
        time.sleep(0.1)
    assert state == {"state": "done", "tail": ["installation", "voice-setup: exit 0"]}


def test_the_setup_has_the_writes_guards_and_refuses_when_installed(tmp_path, monkeypatch):
    kw = {"json": {}}
    assert gw(session=False).post("/api/voice/setup", **kw).status_code == 401
    assert gw(headers={"origin": "http://evil.example"}).post("/api/voice/setup", **kw).status_code == 403
    done = tmp_path / "voice"
    done.write_text(FAKE.replace('"dictation": false, "reading": false', '"dictation": true, "reading": true'))
    done.chmod(0o755)
    monkeypatch.setattr(voice, "_voice", voice.Voice(done, tmp_path / "l.tsv", setup_log=tmp_path / "s.log"))
    r = gw().post("/api/voice/setup", **kw)
    assert r.status_code == 409 and "déjà installée" in r.json()["error"]


def test_the_voice_is_cut_by_its_state_route_and_comes_back():
    off = gw().post("/api/voice/state", json={"enabled": False})
    assert (off.status_code, off.json()) == (200, {"ok": True, "enabled": False})
    assert voice_flag().read_text().startswith("voix coupée par le Director via la console")
    assert "voice" not in gw().get("/api/state").json()["features"]
    for path, kw in (("/api/voice/transcribe", {"content": b"webm", "headers": {"content-type": "audio/webm"}}),
                     ("/api/voice/warm", {"json": {}}), ("/api/voice/speak", {"json": {"sample": True}})):
        r = gw().post(path, **kw)
        assert (r.status_code, r.json()) == (409, {"error": "la voix est coupée"}), path
    row = {e["id"]: e for e in gw().get("/api/extensions").json()["extensions"]}["voix"]
    assert (row["on"], row["switchable"], row["cut"]) == (False, True, "flag")
    cmds = gw().get("/api/extensions").json()["commands"]
    assert "voice-setup" in cmds and "voice-state" in cmds   # rallumer et installer restent offerts : la voix coupée n'est pas absente
    again = gw().post("/api/voice/state", json={"enabled": False})
    assert (again.status_code, again.json()) == (409, {"error": "la voix est déjà coupée"})
    on = gw().post("/api/voice/state", json={"enabled": True})
    assert (on.status_code, on.json()) == (200, {"ok": True, "enabled": True})
    assert not voice_flag().exists() and "voice" in gw().get("/api/state").json()["features"]
    assert gw().post("/api/voice/state", json={"enabled": True}).status_code == 409


def test_a_disk_that_refuses_the_flag_is_a_503_with_the_voice_untouched(monkeypatch):
    def refuse(self, name, on):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(Switches, "turn", refuse)
    r = gw().post("/api/voice/state", json={"enabled": False})
    assert r.status_code == 503 and "No space left" in r.json()["error"] and not voice_flag().exists()


@pytest.mark.parametrize("body", [{"enabled": "off"}, {"enabled": 0}, {}, []])
def test_the_state_route_wants_a_boolean(body):
    r = gw().post("/api/voice/state", json=body)
    assert r.status_code == 400 and "error" in r.json() and not voice_flag().exists()


def test_the_remove_route_uninstalls_and_says_what_went():
    r = gw().post("/api/voice/remove", json={})
    assert (r.status_code, r.json()) == (200, {"ok": True, "removed": ["hf", "venv"]})


def test_the_remove_route_relays_the_refusal_of_another_bin_voice(tmp_path, monkeypatch):
    busy = tmp_path / "busy"
    busy.write_text(FAKE.replace("""remove) echo '{"dir": "/v", "removed": ["hf", "venv"]}'""",
                                 """remove) echo "voice: un autre processus bin/voice tourne (pid 7)" >&2; exit 5"""))
    busy.chmod(0o755)
    monkeypatch.setattr(voice, "_voice", voice.Voice(busy, tmp_path / "l.tsv", setup_log=tmp_path / "s.log"))
    r = gw().post("/api/voice/remove", json={})
    assert r.status_code == 409 and "un autre processus bin/voice tourne (pid 7)" in r.json()["error"]
