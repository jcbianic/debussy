"""side_ask: a side question to Claude Code, one turn with no tools that leaves no session behind (SUP-10, design § 9).

    answer = ClaudeAsk(prices).ask(Ask(question, model, budget_usd, cwd, resume="", timeout_s=180))

`claude -p --output-format json --model M --tools "" --no-session-persistence --max-budget-usd B`, the settings every
session of the Guildery gets (agent_runner.SETTINGS, `--strict-mcp-config`), stdin the question, in `cwd`. With `resume` (a
Claude session), `--resume R --fork-session` and `--setting-sources project,local` (the run's own folder): the turn reads that
session's whole context as a fork, and nothing is written to it (tier 3, behind the spike tests/spike/aside_fork.py). Without,
the question carries its own context (tier 2, the digest) and `--setting-sources local` only: no folder's project settings
(the caller gives it a fresh private folder, never a shared one like /tmp where anyone may plant .claude/settings.json). It runs through repository/command.run: 127 the binary missing, 124 past `timeout_s` (the
process killed, its cost unknown). The output is read by domain/run_reading.summarize: the result's text, total_cost_usd,
and `capped` when the budget stopped it (--max-budget-usd is checked after the turn: the cost may pass it a little).

The test double is side_ask_fake.FakeAsk.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Callable, Mapping, Optional, Protocol

from guildery.domain import run_reading
from guildery.repository import command
from guildery.repository.agent_runner import SETTINGS

TIMEOUT_S = 180
_TAIL = 300   # what an answer without a result keeps of the CLI's output


@dataclass(frozen=True)
class Ask:
    """One side question: its text (the whole stdin), the model, the turn's budget, the folder it runs in, the Claude session
    it forks (empty: none) and the seconds it may take."""
    question: str
    model: str
    budget_usd: float
    cwd: str
    resume: str = ""
    timeout_s: float = TIMEOUT_S


@dataclass(frozen=True)
class Answer:
    """code: 0 answered (`text` the answer), else claude's exit code (1 for an error result), 124 timeout, 127 not started.
    cost_usd: the turn's total_cost_usd, None when no result said it. capped: the budget stopped it."""
    code: int
    text: str = ""
    cost_usd: Optional[float] = None
    capped: bool = False


class SideAsk(Protocol):
    def ask(self, a: Ask) -> Answer: ...


class ClaudeAsk:
    """`prices`: MODEL_PRICES parsed; `claude`: the binary; `run`: command.run (a test passes its own)."""

    def __init__(self, prices: Mapping[str, Mapping[str, float]], *, claude: str = "claude",
                 run: Callable[..., command.Answer] = command.run):
        self._prices, self._claude, self._run = prices, claude, run

    def ask(self, a: Ask) -> Answer:
        sources = "project,local" if a.resume else "local"
        argv = [self._claude, "-p", "--output-format", "json", "--model", a.model, "--tools", "", "--no-session-persistence",
                "--max-budget-usd", f"{a.budget_usd:g}", "--setting-sources", sources, "--strict-mcp-config",
                "--settings", SETTINGS]
        if a.resume:
            argv += ["--resume", a.resume, "--fork-session"]
        r = self._run(argv, input=a.question, timeout=a.timeout_s, cwd=a.cwd)
        if r.code in (124, 127):
            return Answer(r.code)
        lines = r.out.splitlines()
        s = run_reading.summarize(lines, self._prices).summary
        if not any(_is_result(line) for line in lines):
            return Answer(r.code or 1, " ".join(r.text.split())[-_TAIL:])
        code = r.code or (1 if s.error else 0)
        return Answer(code, s.result or "", _cost(lines), s.capped)


def _result(line: str) -> dict | None:
    try:
        doc = json.loads(line)
    except ValueError:
        return None
    return doc if isinstance(doc, dict) and doc.get("type") == "result" else None


def _is_result(line: str) -> bool:
    return _result(line) is not None


def _cost(lines: list[str]) -> Optional[float]:
    """The last result's total_cost_usd when it is a finite number >= 0, else None (unknown: never nan, never a free 0)."""
    docs = [d for d in map(_result, lines) if d is not None]
    c = docs[-1].get("total_cost_usd") if docs else None
    if isinstance(c, bool) or not isinstance(c, (int, float)) or not math.isfinite(c) or c < 0:
        return None
    return float(c)
