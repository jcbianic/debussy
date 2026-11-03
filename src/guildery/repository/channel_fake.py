"""channel_fake: a Channel that keeps what it was given, for tests (`sent`); `fail=True`: it refuses."""
from __future__ import annotations


class FakeChannel:
    def __init__(self, fail: bool = False):
        self.sent: list[str] = []
        self.fail = fail

    def send(self, raw: str) -> bool:
        if self.fail:
            return False
        self.sent.append(raw)
        return True
