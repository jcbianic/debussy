"""Voice, the Voix extension: dictation and read-aloud (guildery_voice.service), its workers (guildery_voice.workers) and the speakable text
(guildery_voice.speakable), against a fake bin/voice: its workers fail to start (exit 2, « not set up »), so the one-shot paths answer, as on
a machine with no GPU."""
import shutil
import stat
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))
sys.path.insert(0, str(ROOT / "extensions/voice/src"))   # guildery_voice: the extension's package

from guildery_voice.speakable import lexicon_of, pronounce, speakable  # noqa: E402
from guildery_voice.workers import ReadingWorker, SpeakProcess, wav_header  # noqa: E402
from guildery_voice import service as V  # noqa: E402
from guildery.service.switches import Switches  # noqa: E402

FAKE = """#!/bin/sh
case "$1" in
  serve|speak-serve) echo "voice: pas installé" >&2; exit 2 ;;
  status) echo '{"dir": "/v", "dictation": false, "reading": false, "gpu": ""}' ;;
  setup) echo "installation"; exit 0 ;;
  remove) echo '{"dir": "/v", "removed": ["venv"]}' ;;
  transcribe) echo '{"text": "bonjour tout le monde", "audio_s": 1.5}' ;;
  speak) cat >/dev/null; printf 'RIFFaudio-one'; printf 'audio-two'
         echo '{"device": "cpu", "audio_s": 2.0}' >&2 ;;
esac
"""


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="guildery-voice-"))
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.fake = self.dir / "voice"
        self.write(FAKE)
        self.lexicon = self.dir / "lexicon.tsv"
        self.events = []
        self.voice = V.Voice(self.fake, self.lexicon, tts="fr_FR-tom-medium", device="cpu", setup_log=self.dir / "setup.log",
                             log=lambda kind, **data: self.events.append((kind, data)))
        self.addCleanup(self.voice.close)

    def write(self, script: str):
        self.fake.write_text(script)
        self.fake.chmod(self.fake.stat().st_mode | stat.S_IXUSR)

    def fake_speak(self, speak: str):
        """The fake bin/voice with another `speak` (its workers still not set up)."""
        self.write(FAKE.replace(FAKE[FAKE.index("  speak) "):FAKE.index("esac")], f"  speak) {speak} ;;\n"))


class Config(Case):
    def test_unknown_values_are_the_defaults(self):
        v = V.Voice(self.fake, self.lexicon, tts="nope", device="tpu")
        self.assertEqual((v.tts, v._device), (V.VOICES[0], "cuda"))
        self.assertEqual((self.voice.tts, self.voice._device), ("fr_FR-tom-medium", "cpu"))


class ParseFrom(unittest.TestCase):
    def test_range(self):
        self.assertEqual(V.parse_from(True, "12.5"), 12.5)
        self.assertEqual(V.parse_from(False, "999"), 0.0)   # not a partial pass: ignored
        for bad in ("abc", "-1", "301"):
            self.assertEqual(V.parse_from(True, bad), -1.0, bad)


class Transcribe(Case):
    def test_one_shot_when_the_worker_is_not_set_up(self):
        self.assertEqual(self.voice.transcribe(b"webm", False, 0.0), {"text": "bonjour tout le monde"})
        kind, data = self.events[-1]
        self.assertEqual((kind, data["worker"], data["code"]), ("voice.transcribe", False, 0))
        self.assertNotIn("bonjour", repr(data))   # never a word of text in the log

    def test_partial_needs_the_worker(self):
        with self.assertRaises(V.Refused) as e:
            self.voice.transcribe(b"webm", True, 0.0)
        self.assertEqual(e.exception.status, 503)
        self.assertIn("pas installé", e.exception.msg)
        self.assertEqual(self.events, [])   # only a final is logged

    def test_empty_recording(self):
        with self.assertRaises(V.Refused) as e:
            self.voice.transcribe(b"", False, 0.0)
        self.assertEqual(e.exception.status, 400)

    def test_one_at_a_time(self):
        with self.voice._dictating:
            with self.assertRaises(V.Refused) as e:
                self.voice.transcribe(b"webm", False, 0.0)
        self.assertEqual(e.exception.status, 429)

    def test_a_failing_one_shot_is_the_status_of_its_code(self):
        self.write("#!/bin/sh\ncase \"$1\" in serve) exit 2;; transcribe) echo 'voice: GPU pris' >&2; exit 3;; esac\n")
        with self.assertRaises(V.Refused) as e:
            self.voice.transcribe(b"webm", False, 0.0)
        self.assertEqual((e.exception.status, e.exception.msg), (503, "GPU pris"))

    def test_the_audio_is_not_kept(self):
        made = []
        real = V.tempfile.mkstemp

        def spy(**k):
            fd, path = real(**k)
            made.append(path)
            return fd, path
        V.tempfile.mkstemp = spy
        try:
            self.voice.transcribe(b"webm", False, 0.0)
        finally:
            V.tempfile.mkstemp = real
        self.assertEqual(len(made), 1)
        self.assertFalse(Path(made[0]).exists())


class Speak(Case):
    def test_one_shot_streams_the_wav_and_logs_without_text(self):
        voice, sample, text = self.voice.speak_request({"sample": True, "voice": "fr_FR-upmc-medium"}, lambda *_: None)
        self.assertEqual((voice, sample, text), ("fr_FR-upmc-medium", True, V.SAMPLE))
        self.assertEqual(b"".join(self.voice.speak(voice, text, sample)), b"RIFFaudio-oneaudio-two")
        kind, data = self.events[-1]
        self.assertEqual((kind, data["code"], data["worker"], data["device"]), ("voice.speak", 0, False, "cpu"))
        self.assertNotIn("Bonjour", repr(data))
        self.assertFalse(self.voice._reading.locked())

    def test_closing_the_stream_is_the_page_stopping(self):
        chunks = self.voice.speak("fr_FR-tom-medium", "Un message.")
        next(chunks)
        chunks.close()
        self.assertEqual(self.events[-1][1]["code"], "stopped")
        self.assertFalse(self.voice._reading.locked())

    def test_a_failure_before_any_audio_is_refused(self):
        self.fake_speak('cat >/dev/null; echo "voice: GPU pris" >&2; exit 3')
        with self.assertRaises(V.Refused) as e:
            self.voice.speak("fr_FR-tom-medium", "Un message.")
        self.assertEqual((e.exception.status, e.exception.msg), (500, "GPU pris"))
        self.assertFalse(self.voice._reading.locked())

    def test_a_failure_after_the_audio_started_cuts_the_stream(self):
        self.fake_speak('cat >/dev/null; printf "RIFFpartial"; exit 1')
        chunks = self.voice.speak("fr_FR-tom-medium", "Un message.")
        self.assertEqual(next(chunks), b"RIFFpartial")
        with self.assertRaises(V.Cut):
            next(chunks)
        self.assertFalse(self.voice._reading.locked())

    def test_one_reading_at_a_time(self):
        class Busy:
            def acquire(self, **_):
                return False
        self.voice._reading = Busy()
        with self.assertRaises(V.Refused) as e:
            self.voice.speak("fr_FR-tom-medium", "Un message.")
        self.assertEqual(e.exception.status, 429)


class SpeakRequest(Case):
    def body(self, tid, name):
        return {("t", "m.md"): "# Titre\n\nUn **message** avec [un lien](http://x.y) et un PR."}.get((tid, name))

    def test_message_read_from_the_console_never_from_the_page(self):
        voice, sample, text = self.voice.speak_request({"thread": "t", "message": "m.md"}, self.body)
        self.assertEqual((voice, sample), ("fr_FR-tom-medium", False))
        self.assertEqual(text, "Titre. Un message avec un lien et un P R.")

    def test_the_lexicon_is_read_at_each_reading(self):
        self.lexicon.write_text("PR\tpiaire\n")
        self.assertEqual(self.voice.speak_request({"thread": "t", "message": "m.md"}, self.body)[2], "Titre. Un message avec un lien et un piaire.")

    def test_refusals(self):
        for d, status in ((None, 400), ({"voice": "nope"}, 400), ({"thread": "t", "message": "autre"}, 404)):
            with self.assertRaises(V.Refused) as e:
                self.voice.speak_request(d, self.body)
            self.assertEqual(e.exception.status, status, d)
        with self.assertRaises(V.Refused) as e:
            self.voice.speak_request({"thread": "t", "message": "m.md"}, lambda *_: "```code```")
        self.assertEqual(e.exception.status, 400)   # nothing to read

    def test_warm_refuses_an_unknown_voice(self):
        with self.assertRaises(V.Refused):
            self.voice.warm("nope")
        self.voice.warm(None)   # not set up: never an error, never waited for


class Install(Case):
    def wait(self, state: str) -> dict:
        for _ in range(100):
            s = self.voice.status()
            if s["setup"]["state"] == state:
                return s
            time.sleep(0.1)
        self.fail(f"setup never {state}: {self.voice.status()}")

    def test_never_run(self):
        s = self.voice.status()
        self.assertEqual((s["dictation"], s["reading"], s["setup"]), (False, False, {"state": "idle", "tail": []}))

    def test_the_install_runs_in_the_background_and_says_how_it_ended(self):
        self.voice.install()
        s = self.wait("done")
        self.assertEqual(s["setup"]["tail"], ["installation", "voice-setup: exit 0"])

    def test_a_failed_install_is_failed_with_its_output(self):
        self.write(FAKE.replace('setup) echo "installation"; exit 0', 'setup) echo "voice: uv introuvable" >&2; exit 1'))
        self.voice.install()
        s = self.wait("failed")
        self.assertIn("voice: uv introuvable", s["setup"]["tail"])

    def test_never_twice_at_once(self):
        self.write(FAKE.replace('setup) echo "installation"; exit 0', 'setup) sleep 2'))
        self.voice.install()
        with self.assertRaises(V.Refused) as e:
            self.voice.install()
        self.assertEqual((e.exception.status, self.voice.status()["setup"]["state"]), (409, "running"))
        self.wait("done")

    def test_not_when_both_are_installed(self):
        self.write(FAKE.replace('"dictation": false, "reading": false', '"dictation": true, "reading": true'))
        with self.assertRaises(V.Refused) as e:
            self.voice.install()
        self.assertEqual(e.exception.status, 409)

    def test_a_binary_that_does_not_answer_is_not_installed(self):
        self.write("#!/bin/sh\necho 'voice: cassé' >&2; exit 1\n")
        s = self.voice.status()
        self.assertEqual((s["dictation"], s["reading"], s["error"]), (False, False, "voice: cassé"))


class Uninstall(Case):
    """uninstall(): the workers stopped, then `bin/voice remove`; refused 409 while an install, a dictation or a reading runs."""

    def test_removes_and_says_what_went(self):
        self.assertEqual(V.uninstall(self.voice), {"dir": "/v", "removed": ["venv"]})
        self.assertEqual(self.events, [("voice.remove", {"dir": "/v", "removed": ["venv"]})])

    def test_another_bin_voice_process_is_a_409_with_its_line(self):
        self.write(FAKE.replace("""remove) echo '{"dir": "/v", "removed": ["venv"]}'""",
                                """remove) echo "voice: un autre processus bin/voice tourne (pid 1)" >&2; exit 5"""))
        with self.assertRaises(V.Refused) as e:
            V.uninstall(self.voice)
        self.assertEqual(e.exception.status, 409)
        self.assertIn("un autre processus bin/voice tourne (pid 1)", e.exception.msg)
        self.assertEqual(self.events, [])

    def test_another_failure_is_a_500(self):
        self.write(FAKE.replace("""remove) echo '{"dir": "/v", "removed": ["venv"]}'""", """remove) echo "voice: disque en lecture seule" >&2; exit 1"""))
        with self.assertRaises(V.Refused) as e:
            V.uninstall(self.voice)
        self.assertEqual((e.exception.status, e.exception.msg), (500, "disque en lecture seule"))

    def test_not_while_the_install_runs(self):
        self.write(FAKE.replace('setup) echo "installation"; exit 0', 'setup) sleep 3'))
        self.voice.install()
        with self.assertRaises(V.Refused) as e:
            V.uninstall(self.voice)
        self.assertEqual((e.exception.status, e.exception.msg), (409, "l'installation est en cours"))
        self.assertEqual(self.events, [])

    def test_not_while_a_dictation_is_under_way(self):
        self.write(FAKE.replace("transcribe) echo", "transcribe) sleep 2; echo"))
        t = threading.Thread(target=self.voice.transcribe, args=(b"webm", False, 0.0))
        t.start()
        time.sleep(0.5)
        try:
            with self.assertRaises(V.Refused) as e:
                V.uninstall(self.voice)
        finally:
            t.join()
        self.assertEqual((e.exception.status, e.exception.msg), (409, "une dictée ou une lecture est en cours"))

    def test_not_while_a_reading_is_under_way(self):
        with self.voice._reading:
            with self.assertRaises(V.Refused) as e:
                V.uninstall(self.voice)
        self.assertEqual((e.exception.status, e.exception.msg), (409, "une dictée ou une lecture est en cours"))

    def test_the_locks_are_released_afterwards(self):
        V.uninstall(self.voice)
        self.assertEqual(self.voice.transcribe(b"webm", False, 0.0), {"text": "bonjour tout le monde"})


class Off(Case):
    """VOICE_OFF: while it holds, the voice routes answer 409 and bin/voice is never launched (nothing is erased: the Director turns it back on)."""

    def setUp(self):
        super().setUp()
        self.mark = self.dir / "launched"
        self.write(FAKE.replace('case "$1" in', f'touch {self.mark}\ncase "$1" in'))
        self.off = V.Voice(self.fake, self.lexicon, tts="fr_FR-tom-medium", device="cpu", setup_log=self.dir / "setup.log",
                           log=lambda kind, **data: self.events.append((kind, data)), off=lambda: True)
        self.addCleanup(self.off.close)

    def refused(self, call):
        with self.assertRaises(V.Refused) as e:
            call()
        self.assertEqual((e.exception.status, e.exception.msg), (409, "la voix est coupée"))

    def test_dictation_warm_up_and_reading_are_refused_without_launching_anything(self):
        self.refused(lambda: self.off.transcribe(b"webm", False, 0))
        self.refused(lambda: self.off.transcribe(b"webm", True, 0))
        self.refused(lambda: self.off.warm(None))
        self.refused(lambda: self.off.speak_request({"sample": True}, lambda t, f: None))
        self.refused(lambda: self.off.speak(V.VOICES[0], "bonjour"))
        self.assertFalse(self.mark.exists())
        self.assertEqual(self.events, [])

    def test_a_voice_not_cut_still_answers(self):
        self.assertEqual(self.voice.transcribe(b"webm", False, 0), {"text": "bonjour tout le monde"})

    def test_turn_cuts_closes_the_workers_and_says_so(self):
        sw = Switches(self.dir)
        V.turn(self.voice, sw, False)
        self.assertTrue((self.dir / "operating/VOICE_OFF").is_file())
        self.assertEqual([k for k, _ in self.events], ["voice.off"])
        with self.assertRaises(V.Refused) as e:   # already cut: the sentence of the switches, as a 409
            V.turn(self.voice, sw, False)
        self.assertEqual((e.exception.status, e.exception.msg), (409, "la voix est déjà coupée"))
        V.turn(self.voice, sw, True)
        self.assertFalse((self.dir / "operating/VOICE_OFF").exists())
        self.assertEqual([k for k, _ in self.events], ["voice.off", "voice.on"])
        with self.assertRaises(V.Refused) as e:
            V.turn(self.voice, sw, True)
        self.assertEqual((e.exception.status, e.exception.msg), (409, "la voix est déjà allumée"))

    def test_open_reads_the_flag_of_the_state_at_each_call(self):
        state = self.dir / "state"
        (state / "operating").mkdir(parents=True)
        v = V.Voice.open(self.dir, state)
        self.addCleanup(v.close)
        self.assertFalse(v._off())
        (state / "operating/VOICE_OFF").write_text("coupée\n")
        self.assertTrue(v._off())
        self.refused(lambda: v.warm(None))


class Conf(unittest.TestCase):
    """The extension's keys (VOICE_TTS, VOICE_TTS_DEVICE) are the instance's: the section of instance/<id>/instance.conf, not the core's
    guildery.conf; without them the defaults hold."""

    def opened(self, conf_text=None, **extra):
        tmp = Path(tempfile.mkdtemp(prefix="voice-conf-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        env = {"GUILDERY_HOME": str(tmp), **extra}
        if conf_text is not None:
            (tmp / "instance.conf").write_text(conf_text)
            env["GUILDERY_INSTANCE_CONF"] = str(tmp / "instance.conf")
        v = V.Voice.open(ROOT, tmp, env)
        self.addCleanup(v.close)
        return v

    def test_the_instance_conf_sets_the_voice_and_the_device(self):
        v = self.opened('VOICE_TTS="fr_FR-tom-medium"\nVOICE_TTS_DEVICE="cpu"\n')
        self.assertEqual((v.tts, v._device), ("fr_FR-tom-medium", "cpu"))

    def test_without_the_keys_the_defaults_hold(self):
        v = self.opened("# nothing about the voice\n")
        self.assertEqual((v.tts, v._device), ("fr_FR-siwis-medium", "cuda"))

    def test_the_core_conf_does_not_carry_the_keys(self):
        self.assertNotIn("VOICE_TTS", (ROOT / "guildery.conf").read_text())

    def test_the_guildery_instance_keeps_its_choice_in_a_delimited_section(self):
        text = (ROOT / "instance/guildery/instance.conf").read_text()
        self.assertRegex(text, r"(?s)# ---- extension voice.*VOICE_TTS=\"fr_FR-siwis-medium\".*VOICE_TTS_DEVICE=\"cuda\".*# ---- end extension voice")


class Speakable(unittest.TestCase):
    def test_lexicon_then_acronyms(self):
        lex = lexicon_of("# commentaire\nGuildery\tGuildri\nAPI\ta pé i\nsans tabulation\n")
        self.assertEqual(lex, {"Guildery": "Guildri", "API": "a pé i"})
        self.assertEqual(pronounce("La Guildery et l'API, un PR2 et des GAs.", lex), "La Guildri et l'a pé i, un P R 2 et des G A.")

    def test_no_lexicon_is_not_an_error(self):
        self.assertEqual(pronounce("un PR", {}), "un P R")

    def test_speakable_drops_markup(self):
        md = "## Point\n- un\n- deux\n\n```py\nx = 1\n```\n| a | b |\n|---|---|\n| 1 | 2 |\n![img](a.png) fin 🙂"
        self.assertEqual(speakable(md), "Point. un. deux. a, b. 1, 2. fin.")


class Workers(Case):
    def test_a_worker_not_set_up_is_not_tried_again_at_once(self):
        w = ReadingWorker(self.fake, "cpu", retry_s=60)
        self.assertIsNone(w.ask({"voice": "x", "text": "y"}, 5))
        self.assertIn("pas installé", w.why())
        self.assertIsNone(w.ask({"voice": "x", "text": "y"}, 5))   # not tried: the fallback answers
        w.stop()

    def test_the_one_shot_process_streams_then_says_how_it_ended(self):
        p = SpeakProcess([str(self.fake), "speak"], 30)
        self.assertTrue(p.start("texte"))
        data = b""
        while chunk := p.read():
            data += chunk
        code, errs = p.end()
        self.assertEqual((data, code), (b"RIFFaudio-oneaudio-two", 0))
        self.assertTrue(any(x.startswith("{") for x in errs))

    def test_a_missing_binary_does_not_start(self):
        self.assertFalse(SpeakProcess([str(self.dir / "absent")], 5).start("x"))

    def test_the_wav_header_is_a_stream(self):
        h = wav_header(22050)
        self.assertEqual((len(h), h[:4], h[8:12]), (44, b"RIFF", b"WAVE"))


if __name__ == "__main__":
    unittest.main()
