"""side_ask_fake: a SideAsk that runs nothing, for tests.

`asks` keeps every Ask in order; the answers are played in order, the last one again once the script is spent (none given:
Answer(0, "fake answer", 0.01)).
"""
from __future__ import annotations

from guildery.repository.side_ask import Answer, Ask


class FakeAsk:
    def __init__(self, *answers: Answer):
        self.asks: list[Ask] = []
        self._answers = list(answers) or [Answer(0, "fake answer", 0.01)]

    def ask(self, a: Ask) -> Answer:
        self.asks.append(a)
        return self._answers.pop(0) if len(self._answers) > 1 else self._answers[0]
