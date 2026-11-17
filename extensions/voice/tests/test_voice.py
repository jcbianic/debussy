"""Voice, through its gateway and its service: the engine is the fake one (no model, no process); the queue is a real one over a fake
executor. Nothing here opens the ledger of the instance: the extension never does."""

import logging
import shutil
import stat
import struct
import threading
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import debussy_voice
from debussy.kernel.extension import Extensions
from debussy.kernel.instance import read as read_instance
from debussy.kernel.settings import Settings
from debussy.queue import FakeExecutor, Queue
from debussy.schema import open_ledger
from debussy_gateway.app import create_app
from debussy_voice import config, gateway, wav
from debussy_voice.fake import Fake

TEXT = "voici ce que j'ai dit"


class Bench:
    """What the routes need of `Debussy`: the settings, the extensions' report and a real queue over a fake executor. The queue is touched
    only by a download: a transcription that reached it (or the ledger behind it) would be counted in `touched`."""

    def __init__(self, settings):
        self.settings, self.extensions, self.executor, self.touched = settings, Extensions(), FakeExecutor(), 0
        self._queue = Queue(open_ledger(":memory:"), self.executor)

    @property
    def queue(self):
        self.touched += 1
        return self._queue


@pytest.fixture
def served(tmp_path):
    """A client on a gateway where `voice` is declared with `table` (its lines in `[extensions.voice]`), over a fake engine; it also
    gives the engine, the runtime and the bench."""
    runtime = tmp_path / "state"

    def make(table="", engine=None, model=True):
        folder = tmp_path / "demo"
        folder.mkdir(exist_ok=True)
        (folder / "debussy.toml").write_text(f'[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n[extensions.voice]\n{table}')
        bench = Bench(Settings(home=None, runtime=runtime, instance=read_instance(folder)))
        bench.extensions.load(bench.settings.instance, bench, found=lambda: {"voice": lambda: debussy_voice.wire})
        fake = engine or Fake(TEXT)
        shutil.rmtree(runtime / "extensions", ignore_errors=True)  # a test may serve twice
        if model:
            (runtime / "extensions" / "voice" / "models" / "small").mkdir(parents=True, exist_ok=True)
            (runtime / "extensions" / "voice" / "models" / "small" / "model.bin").write_bytes(b"x")
        module = SimpleNamespace(router=lambda bricks: gateway.router(bricks, lambda folder: fake), LIMITS=gateway.LIMITS)
        app = create_app(bench, sweep_every=0, update_every=0, found=lambda: {"voice": lambda: module})
        client = TestClient(app)
        client.bench, client.fake, client.runtime = bench, fake, runtime
        return client

    return make


def test_the_status_says_ready_when_the_engine_and_the_model_are_there(served):
    client = served('language = "en"\n')
    assert client.get("/voice/status").json() == {"state": "ready", "language": "en", "model": "small", "engine": "local"}


def test_the_browser_engine_is_ready_with_no_engine_and_no_model_and_takes_no_audio(served):
    client = served('engine = "browser"\n', engine=Fake(installed=False), model=False)
    assert client.get("/voice/status").json() == {"state": "ready", "language": "fr", "model": "small", "engine": "browser"}
    assert client.post("/voice/transcriptions", content=wav.silence(1)).status_code == 404
    assert client.post("/voice/model").json()["code"] == "MODEL_NOT_USED"
    assert client.fake.calls == [] if hasattr(client.fake, "calls") else True


def test_the_local_engine_is_the_default_and_never_falls_back_to_the_browser(served):
    client = served(engine=Fake(installed=False))
    assert client.get("/voice/status").json()["state"] == "no-engine"
    assert client.get("/voice/status").json()["engine"] == "local"


def test_the_status_says_what_is_missing(served):
    assert served(engine=Fake(installed=False)).get("/voice/status").json()["state"] == "no-engine"
    assert served(model=False).get("/voice/status").json()["state"] == "no-model"


def test_a_dictation_is_transcribed_from_a_private_file_removed_after(served):
    client = served()
    fake = client.fake
    answer = client.post("/voice/transcriptions", content=wav.silence(2), headers={"content-type": "audio/wav"})
    assert answer.status_code == 200
    assert answer.json() == {"text": TEXT, "language": "fr", "duration_s": 2.0}
    ((path, language, held),) = fake.calls
    assert language == "fr" and held == wav.silence(2)
    assert not path.exists() and path.parent == client.runtime / "extensions" / "voice" / "tmp"


def test_the_file_is_private_while_the_engine_has_it(served):
    client = served()
    fake = client.fake
    modes = []
    original = fake.transcribe
    fake.transcribe = lambda path, language: (modes.append(stat.S_IMODE(path.stat().st_mode)), original(path, language))[1]
    client.post("/voice/transcriptions", content=wav.silence(1))
    assert modes == [0o600] and client.bench.touched == 0  # nor did it reach the queue, whose ledger it would hold


@pytest.mark.parametrize("failure", [Exception("boom"), OSError("disk")])
def test_the_file_goes_when_the_engine_fails(served, failure):
    client = served(engine=Fake(error=failure))
    runtime = client.runtime
    with pytest.raises(type(failure)):
        client.post("/voice/transcriptions", content=wav.silence(1))
    assert list((runtime / "extensions" / "voice" / "tmp").iterdir()) == []


def test_a_timeout_is_a_refusal_and_leaves_no_file(served):
    from debussy.kernel.errors import refused

    client = served(engine=Fake(error=refused("TIMEOUT", "trop long")))
    runtime = client.runtime
    answer = client.post("/voice/transcriptions", content=wav.silence(1))
    assert (answer.status_code, answer.json()["code"]) == (409, "TIMEOUT")
    assert list((runtime / "extensions" / "voice" / "tmp").iterdir()) == []


def test_neither_the_audio_nor_the_text_is_logged(served, caplog):
    client = served()
    with caplog.at_level(logging.DEBUG):
        client.post("/voice/transcriptions", content=wav.silence(1))
    assert TEXT not in caplog.text and not [r for r in caplog.records if r.name.startswith("debussy_voice")]


def test_a_second_dictation_while_one_runs_is_refused_busy(served):
    client = served()
    fake = client.fake
    fake.release.clear()
    first = threading.Thread(target=lambda: client.post("/voice/transcriptions", content=wav.silence(1)))
    first.start()
    assert fake.started.wait(5)
    answer = client.post("/voice/transcriptions", content=wav.silence(1))
    assert (answer.status_code, answer.json()["code"]) == (409, "BUSY")
    fake.release.set()
    first.join(5)
    assert client.post("/voice/transcriptions", content=wav.silence(1)).status_code == 200


def test_the_engine_or_the_model_missing_is_not_found(served):
    answer = served(engine=Fake(installed=False)).post("/voice/transcriptions", content=wav.silence(1))
    assert (answer.status_code, answer.json()["code"]) == (404, "ENGINE")
    answer = served(model=False).post("/voice/transcriptions", content=wav.silence(1))
    assert (answer.status_code, answer.json()["code"]) == (404, "MODEL")


def test_a_body_too_big_is_refused_before_it_is_read(served):
    client = served()
    fake = client.fake
    answer = client.post("/voice/transcriptions", content=b"\0" * (wav.MAX_BYTES + 1))
    assert (answer.status_code, answer.json()["code"]) == (422, "TOO_BIG") and not fake.calls


def test_a_body_without_a_length_is_cut_at_the_limit(served):
    client = served()
    fake = client.fake
    answer = client.post("/voice/transcriptions", content=iter([b"\0" * wav.MAX_BYTES, b"\0"]))
    assert (answer.status_code, answer.json()["code"]) == (422, "TOO_BIG") and not fake.calls


def header(tag=1, channels=1, rate=16000, bits=16, size=2):
    fmt = struct.pack("<4sIHHIIHH", b"fmt ", 16, tag, channels, rate, rate * 2, 2, bits)
    return b"RIFF" + struct.pack("<I", 28 + size) + b"WAVE" + fmt + b"data" + struct.pack("<I", size) + b"\0" * size


@pytest.mark.parametrize(
    ("body", "code"),
    [
        (b"not a wav", "FORMAT"),
        (header(rate=44100), "FORMAT"),
        (header(channels=2), "FORMAT"),
        (header(bits=8), "FORMAT"),
        (header(tag=3), "FORMAT"),
        (b"RIFF\0\0\0\0WAVE", "FORMAT"),
        (b"RIFF\0\0\0\0WAVEfmt \x04\0\0\0abcd", "FORMAT"),
        (header(size=wav.MAX_SECONDS * 32000 + 2), "TOO_LONG"),
    ],
)
def test_audio_that_is_not_the_agreed_wav_is_invalid(served, body, code):
    answer = served().post("/voice/transcriptions", content=body)
    assert (answer.status_code, answer.json()["code"]) == (422, code)


def test_a_wav_with_another_chunk_before_its_data_reads(served):
    body = header(size=32000)
    extra = b"LIST" + struct.pack("<I", 3) + b"abc\0"  # an odd chunk is padded
    assert wav.check(body[:36] + extra + body[36:]) == 1.0


def test_the_limits_the_console_reads_are_served(served):
    client = served()
    assert client.get("/limits").json()["extensions"] == {"voice": {"audio_bytes": wav.MAX_BYTES, "audio_seconds": wav.MAX_SECONDS}}


def test_asking_for_the_model_is_a_job_of_the_queue_asked_by_the_extension(served):
    client = served(model=False)
    runtime = client.runtime
    client.bench.executor.stay = True
    job = client.post("/voice/model").json()
    assert job["model"] == "small"
    seen = client.bench.queue.get(job["job"])
    assert (
        seen.owner == "engine:voice"
        and "debussy_voice.fetch small" in seen.command
        and str(runtime / "extensions" / "voice" / "models") in seen.command
    )
    again = client.post("/voice/model")
    assert (again.status_code, again.json()["code"]) == (409, "DOWNLOADING")


def test_the_model_is_not_fetched_twice_nor_when_the_instance_names_a_folder(served, tmp_path):
    client = served()
    assert client.post("/voice/model").json()["code"] == "MODEL_PRESENT"
    folder = tmp_path / "mine"
    (folder).mkdir()
    client = served(f'path = "{folder}"\n', model=False)
    assert client.post("/voice/model").json()["code"] == "MODEL_PATH"
    assert client.get("/voice/status").json()["state"] == "no-model"
    (folder / "model.bin").write_bytes(b"x")
    assert client.get("/voice/status").json()["state"] == "ready"


def test_the_configuration_is_read_and_refused_by_wire(tmp_path):
    assert config.read({}) == config.Config("fr", "small", None, "local")
    assert config.read({"language": "auto", "model": "base", "path": "/m", "engine": "browser"}) == config.Config("auto", "base", "/m", "browser")
    for bad in ({"surprise": 1}, {"language": "French"}, {"language": 3}, {"model": "huge"}, {"path": ""}, {"path": 3}, {"engine": "cloud"}, {"engine": 1}):
        with pytest.raises(ValueError, match=r"[a-z]"):
            config.read(bad)
    (tmp_path / "debussy.toml").write_text('[instance]\nid = "a"\nname = "A"\nversion = "0.1.0"\n[extensions.voice]\nmodel = "huge"\n')
    with pytest.raises(ValueError, match="model"):
        debussy_voice.wire(type("D", (), {"settings": Settings(home=None, runtime=tmp_path, instance=read_instance(tmp_path))})())
