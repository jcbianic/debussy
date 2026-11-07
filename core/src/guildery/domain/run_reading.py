"""run_reading: what a run's stream and transcript say, read as plain text.

Pure: it is given the lines (the stream-json `claude -p --output-format stream-json` writes, a session transcript) and
the prices, it reads no file and no clock. Reading the files, and finding which ones, is `repository.agent_runner`'s.

    summarize(lines, prices)   a stream's `Stream`: what the run cost and said (`Summary`), how full its context is
                               (`Context`), its session id, the type of its last event
    steps(lines, limit)        the last `limit` `Step`s of a transcript: what the model said, its tool calls, their results
    subagent(id, meta, lines, limit)
                               one native subagent (an `Agent` call) from its `agent-<id>.meta.json` and the lines of its
                               `agent-<id>.jsonl`: type, task, tool counts, duration, last steps, and whole: its brief
                               (the first user text, line breaks kept), its reply (the last assistant text) and the
                               files it wrote or edited (`Subagent.brief`, `.reply`, `.files`)

Both read Claude Code's lines and, for the records started before 2026-10-31, those of omp (a stream with no `system`,
`assistant` or `result` event but a `session`, `message_end` or `turn_end` one; a transcript's `message` lines). A price
of a model is `prices[model]`, else the model without its `-YYYYMMDD` suffix, else `prices["*"]`.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterable, Mapping, NamedTuple, Optional

AGENT_TOOLS = ("Agent", "Task")   # the tool that starts a native subagent (`Task` before it was renamed)
TEXT_MAX = 8000                   # a subagent's brief or reply, whole up to there, then cut and ended with "…"
FILES_MAX = 50                    # the files a subagent wrote, at most
FILE_TOOLS = {"Write": "file_path", "Edit": "file_path", "MultiEdit": "file_path", "NotebookEdit": "notebook_path"}


@dataclass(frozen=True)
class Summary:
    """What a run cost and said (bin/guildery run_summary_claude). `cost`: the run's own total once it
    ended, else what its messages are worth at MODEL_PRICES; `cost_est`: always the latter (the main
    agent's and its subagents' messages: the stream carries both, the latter with a parent_tool_use_id). `usage`: tokens, per model too; None
    when no message carries one."""
    cost: float = 0.0
    cost_est: float = 0.0
    turns: int = 0
    error: bool = False
    capped: bool = False
    result: str = ""
    usage: Optional[dict] = None


@dataclass(frozen=True)
class Context:
    """How full the context was at the last turn: what the next resume re-reads."""
    tokens: int
    model: str
    window: Optional[int] = None



@dataclass(frozen=True)
class Step:
    at: Optional[str]
    kind: str      # prompt | say | tool | result | error
    text: str
    ref: str = ""  # the tool_use id of an Agent/Task call (its Subagent's toolUseId), "" for any other step


@dataclass(frozen=True)
class Subagent:
    """What a native subagent did, read from its own files. `tools`: ((name, count), ...), most called first;
    `steps`: its last steps; `partial`: only its head and tail were read (a very large file); `usage`: the tokens
    it consumed (in, out, cacheRead, cacheWrite) and costUsd, an estimate at the given prices, None when no message
    carries a usage. `prompt`: its task on one line, 400 characters; `brief`: the same task whole, line breaks kept
    (TEXT_MAX); `reply`: the text of its last message that has one (TEXT_MAX); `files`: the paths it wrote or edited
    (Write, Edit, MultiEdit, NotebookEdit), once each, in order, FILES_MAX at most (incomplete when `partial`)."""
    agent_id: str
    tool_use_id: str = ""
    agent_type: str = ""
    description: str = ""
    model: str = ""
    spawn_depth: int = 1
    finished: Optional[bool] = None
    prompt: str = ""
    tools: tuple = ()
    started_at: Optional[str] = None
    ended_at: Optional[str] = None
    duration_s: Optional[float] = None
    steps: tuple = ()
    partial: bool = False
    usage: Optional[dict] = None
    brief: str = ""
    reply: str = ""
    files: tuple = ()


class Stream(NamedTuple):
    """What `summarize` makes of a stream-json. `session`: the id of its `system` init event, "" when it has none;
    `last_event`: the type of the last event, "" when there is none."""
    summary: Summary
    context: Optional[Context]
    session: str
    last_event: str


def summarize(lines: Iterable[str], prices: Mapping[str, Mapping[str, float]]) -> Stream:
    """What a stream-json says (bin/guildery's run_summary_claude, context and learn_session): the run's summary, its
    context, the session id of the `system` init event and the type of the last event. A line that is not a JSON
    object is skipped. `prices`: MODEL_PRICES, parsed."""
    events = []
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict):
            events.append(e)
    if events and not any(e.get("type") in ("system", "assistant", "result") for e in events) \
            and any(e.get("type") in ("session", "message_end", "turn_end") for e in events):
        return _summarize_omp(events)
    init = next((e.get("session_id") for e in events if e.get("type") == "system" and e.get("subtype") == "init"
                 and e.get("session_id")), "")
    last = events[-1].get("type") or "" if events else ""
    results = [e for e in events if e.get("type") == "result"]
    r = results[-1] if results else None
    # One per API message: stream-json repeats it per content block.
    by_id: dict = {}
    for e in events:
        m = e.get("message") or {}
        if e.get("type") == "assistant" and isinstance(m.get("usage"), dict) and m.get("model") != "<synthetic>":
            by_id[m.get("id")] = m
    msgs = list(by_id.values())
    est = sum(_price(m, prices) for m in msgs)
    mains = [e for e in events if e.get("type") == "assistant" and e.get("parent_tool_use_id") is None]
    mu = (r or {}).get("modelUsage") or {}
    if r is None:
        turns, cost = len(msgs), est
        text = "\n".join(c.get("text", "") for c in ((mains[-1].get("message") or {}).get("content") or [])
                         if isinstance(c, dict) and c.get("type") == "text") if mains else ""
    else:
        turns = 0 if ("modelUsage" in r and not mu) else int(_n(r.get("num_turns")))
        cost = _n(r.get("total_cost_usd"))
        text = r.get("result")
        if text is None:
            text = "\n".join(str(x) for x in (r.get("errors") or []))
    usage = None
    if mu:
        usage = {"in": sum(_n(v.get("inputTokens")) for v in mu.values()), "out": sum(_n(v.get("outputTokens")) for v in mu.values()),
                 "cacheRead": sum(_n(v.get("cacheReadInputTokens")) for v in mu.values()),
                 "cacheWrite": sum(_n(v.get("cacheCreationInputTokens")) for v in mu.values()),
                 "costUsd": cost, "turns": turns,
                 "models": {k: {"costUsd": _n(v.get("costUSD")), "in": _n(v.get("inputTokens")), "out": _n(v.get("outputTokens"))}
                            for k, v in mu.items()}}
    elif msgs:
        models: dict = {}
        for m in msgs:
            d = models.setdefault(m.get("model"), {"costUsd": 0, "in": 0, "out": 0})
            d["costUsd"] += _price(m, prices)
            d["in"] += _n(m["usage"].get("input_tokens"))
            d["out"] += _n(m["usage"].get("output_tokens"))
        usage = {"in": sum(_n(m["usage"].get("input_tokens")) for m in msgs), "out": sum(_n(m["usage"].get("output_tokens")) for m in msgs),
                 "cacheRead": sum(_n(m["usage"].get("cache_read_input_tokens")) for m in msgs),
                 "cacheWrite": sum(_n(m["usage"].get("cache_creation_input_tokens")) for m in msgs),
                 "costUsd": cost, "turns": turns, "models": models}
    summary = Summary(cost=cost, cost_est=est, turns=turns, error=(r or {}).get("is_error") is True,
                      capped=(r or {}).get("subtype") == "error_max_budget_usd", result=text, usage=usage)
    return Stream(summary, _context(mains, mu), init, last)



def _summarize_omp(events: list[dict]) -> Stream:
    """The same, of the json mode of omp (a record started before 2026-10-31, still ended from its events): the
    main agent's assistant messages. No context (omp's window came from its model catalog)."""
    msgs = [e["message"] for e in events if e.get("type") == "message_end" and isinstance(e.get("message"), dict)
            and e["message"].get("role") == "assistant"]
    last = msgs[-1] if msgs else None
    cost = sum(_n(((m.get("usage") or {}).get("cost") or {}).get("total")) for m in msgs)
    turns = sum(1 for e in events if e.get("type") == "turn_end")
    with_usage = [m for m in msgs if isinstance(m.get("usage"), dict)]
    error = bool(last) and last.get("stopReason") == "error"
    if last is None:
        text = ""
    elif error:
        text = last.get("errorMessage") or "error"
    else:
        text = "\n".join(c.get("text", "") for c in last.get("content") or [] if isinstance(c, dict) and c.get("type") == "text")
    usage = None
    if with_usage:
        def tot(m: dict, k: str) -> float:
            return _n((m["usage"]).get(k))
        usage = {"in": sum(tot(m, "input") for m in with_usage), "out": sum(tot(m, "output") for m in with_usage),
                 "cacheRead": sum(tot(m, "cacheRead") for m in with_usage), "cacheWrite": sum(tot(m, "cacheWrite") for m in with_usage),
                 "costUsd": cost, "turns": turns}
        models: dict = {}
        for m in with_usage:
            if isinstance(m.get("model"), str):
                d = models.setdefault(m["model"], {"costUsd": 0, "in": 0, "out": 0})
                d["costUsd"] += _n(((m["usage"]).get("cost") or {}).get("total"))
                d["in"] += tot(m, "input")
                d["out"] += tot(m, "output")
        if models:
            usage["models"] = models
    sid = next((e.get("id") for e in events if e.get("type") == "session" and e.get("id")), "")
    last_type = events[-1].get("type") or "" if events else ""
    return Stream(Summary(cost=cost, cost_est=cost, turns=turns, error=error, capped=False, result=text, usage=usage), None, sid, last_type)



def _n(x: Any) -> float:
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else 0


def _price(msg: dict, prices: Mapping[str, Mapping[str, float]]) -> float:
    model = msg.get("model") or ""
    q = prices.get(model) or prices.get(re.sub(r"-\d{8}$", "", model)) or prices.get("*") or {}
    u = msg.get("usage") or {}
    w1 = _n((u.get("cache_creation") or {}).get("ephemeral_1h_input_tokens"))
    return (_n(u.get("input_tokens")) * _n(q.get("in")) + _n(u.get("output_tokens")) * _n(q.get("out"))
            + _n(u.get("cache_read_input_tokens")) * _n(q.get("cacheRead"))
            + (_n(u.get("cache_creation_input_tokens")) - w1) * _n(q.get("cacheWrite5m"))
            + w1 * _n(q.get("cacheWrite1h"))) / 1e6



def _context(mains: list[dict], mu: dict) -> Optional[Context]:
    ms = [e["message"] for e in mains if isinstance(e.get("message"), dict) and e["message"].get("model") != "<synthetic>"
          and isinstance(e["message"].get("usage"), dict)]
    if not ms:
        return None
    m = ms[-1]
    u, mid = m["usage"], m.get("model") or ""
    tokens = int(sum(_n(u.get(k)) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")))
    window = (mu.get(mid) or {}).get("contextWindow")
    if window is None:
        window = next((v.get("contextWindow") for k, v in mu.items() if k.startswith(mid) or mid.startswith(k)), None)
    return Context(tokens, mid, int(window) if isinstance(window, (int, float)) else None)



def _one_line(s: Any, n: int = 200) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


def _bounded(s: str) -> str:
    return s if len(s) <= TEXT_MAX else s[:TEXT_MAX - 1] + "…"


def _tool_text(name: str, inp: Any) -> str:
    inp = inp if isinstance(inp, dict) else {}
    for k in ("description", "i", "command", "file_path", "path", "pattern", "prompt", "url", "query"):
        if inp.get(k):
            return f"{name}: {_one_line(inp[k], 160)}"
    return name


def steps(lines: Iterable[str], limit: int) -> list[Step]:
    """The last `limit` meaningful steps of a transcript's lines: what the model said, each tool call and a short form
    of its result (bin/lib/factory.py events). A line that is not a JSON object is skipped."""
    out: list[Step] = []
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        typ, at = e.get("type"), e.get("timestamp")
        if typ == "message":   # omp: role user | assistant | toolResult | developer
            out += _omp_steps(e.get("message") or {}, at)
            continue
        content = (e.get("message") or {}).get("content")
        if typ not in ("assistant", "user") or content is None:
            continue
        if isinstance(content, str):
            if typ == "user" and not e.get("isMeta"):
                out.append(Step(at, "prompt", _one_line(content, 400)))
            continue
        for c in content:
            k = c.get("type")
            if k == "text" and c.get("text", "").strip():
                out.append(Step(at, "say" if typ == "assistant" else "prompt", _one_line(c["text"], 400)))
            elif k == "tool_use":
                name = c.get("name", "?")
                out.append(Step(at, "tool", _tool_text(name, c.get("input")),
                                (c.get("id") or "") if name in AGENT_TOOLS else ""))
            elif k == "tool_result":
                r = c.get("content")
                if isinstance(r, list):
                    r = " ".join(x.get("text", "") for x in r if isinstance(x, dict))
                out.append(Step(at, "error" if c.get("is_error") else "result", _one_line(r, 160)))
    return out[-limit:]


def _omp_steps(m: dict, at: Any) -> list[Step]:
    role, content = m.get("role"), m.get("content")
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    if role not in ("user", "assistant", "toolResult") or not isinstance(content, list):
        return []
    if role == "toolResult":
        r = " ".join(c.get("text", "") for c in content if isinstance(c, dict))
        return [Step(at, "error" if m.get("isError") else "result", _one_line(r, 160))]
    out = []
    for c in content:
        k = c.get("type")
        if k == "text" and c.get("text", "").strip():
            out.append(Step(at, "say" if role == "assistant" else "prompt", _one_line(c["text"], 400)))
        elif k == "toolCall":
            out.append(Step(at, "tool", _tool_text(c.get("name", "?"), c.get("arguments"))))
    return out


def subagent(agent_id: str, meta: Mapping, lines: Iterable[str], limit: int, *, partial: bool = False,
             prices: Optional[Mapping[str, Mapping[str, float]]] = None) -> Subagent:
    """A native subagent from its meta.json (`meta`) and the lines of its jsonl. Tolerant: a missing key is its
    default, a line that is not a JSON object is skipped, no lines is no tools, no steps, no prompt. `prices`:
    MODEL_PRICES, parsed (none: the cost is 0)."""
    lines = list(lines)
    meta = meta if isinstance(meta, Mapping) else {}
    events = []
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict) and e.get("type") in ("user", "assistant"):
            events.append(e)
    prompt = brief = reply = ""
    for e in events:
        c = (e.get("message") or {}).get("content") if isinstance(e.get("message"), dict) else None
        if e["type"] == "user" and not e.get("isMeta") and isinstance(c, str):
            prompt, brief = _one_line(c, 400), _bounded(c.strip())
            break
    counts: dict = {}
    seen: set = set()
    files: list = []
    parts: list = []      # the text blocks of the last message that has some (its lines share one message id)
    parts_id = None
    for e in events:
        c = (e.get("message") or {}).get("content") if isinstance(e.get("message"), dict) else None
        if e["type"] != "assistant" or not isinstance(c, list):
            continue
        texts = [b["text"].strip() for b in c if isinstance(b, dict) and b.get("type") == "text"
                 and isinstance(b.get("text"), str) and b["text"].strip()]
        if texts:
            mid = e["message"].get("id")
            parts = parts + texts if mid is not None and mid == parts_id else texts
            parts_id = mid
        for b in c:
            if not isinstance(b, dict) or b.get("type") != "tool_use":
                continue
            bid = b.get("id")
            if bid:
                if bid in seen:
                    continue
                seen.add(bid)
            name = b.get("name") or "?"
            counts[name] = counts.get(name, 0) + 1
            inp = b.get("input")
            path = inp.get(FILE_TOOLS[name]) if name in FILE_TOOLS and isinstance(inp, dict) else None
            if isinstance(path, str) and path and path not in files and len(files) < FILES_MAX:
                files.append(path)
    reply = _bounded("\n".join(parts))
    stamps = [e["timestamp"] for e in events if isinstance(e.get("timestamp"), str)]
    started, ended = (stamps[0], stamps[-1]) if stamps else (None, None)
    duration = None
    if started and ended:
        try:
            duration = (datetime.fromisoformat(ended) - datetime.fromisoformat(started)).total_seconds()
        except (ValueError, TypeError):
            duration = None
    # One per API message, as summarize() does: the file repeats it per content block.
    by_id: dict = {}
    for e in events:
        m = e.get("message")
        if e["type"] == "assistant" and isinstance(m, dict) and isinstance(m.get("usage"), dict) and m.get("model") != "<synthetic>":
            by_id[m.get("id")] = m
    usage = None
    if by_id:
        us = [m["usage"] for m in by_id.values()]
        usage = {"in": sum(_n(u.get("input_tokens")) for u in us), "out": sum(_n(u.get("output_tokens")) for u in us),
                 "cacheRead": sum(_n(u.get("cache_read_input_tokens")) for u in us),
                 "cacheWrite": sum(_n(u.get("cache_creation_input_tokens")) for u in us),
                 "costUsd": sum(_price(m, prices or {}) for m in by_id.values())}
    depth = meta.get("spawnDepth")
    fin = meta.get("finished")
    return Subagent(
        agent_id=agent_id,
        tool_use_id=str(meta.get("toolUseId") or ""),
        agent_type=str(meta.get("agentType") or ""),
        description=str(meta.get("description") or ""),
        model=str(meta.get("model") or ""),
        spawn_depth=depth if isinstance(depth, int) and not isinstance(depth, bool) else 1,
        finished=fin if isinstance(fin, bool) else None,
        prompt=prompt,
        tools=tuple(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))),
        started_at=started, ended_at=ended, duration_s=duration,
        steps=tuple(steps(lines, limit)),
        partial=partial, usage=usage, brief=brief, reply=reply, files=tuple(files))
