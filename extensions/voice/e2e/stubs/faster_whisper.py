"""A stand-in for faster-whisper, for the e2e: no model is read, the words are always the same (the real engine is tried by hand)."""


class Segment:
    text = " bonjour à tous "


class WhisperModel:
    def __init__(self, folder, **options):
        pass

    def transcribe(self, samples, language=None, beam_size=1):
        return [Segment()], language
