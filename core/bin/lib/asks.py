"""asks — bridge/asks.md and the reader's decision cards (bridge/briefs/).

Imported by bin/console (Décisions tab) and bin/brief (spawns the Director's
reader on each open ask, core/prompts/director-reader.md).
"""
import hashlib
import json
import re
from pathlib import Path

HOME = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parent.parent.parent)
ASKS = HOME / "bridge/asks.md"
BRIEFS = HOME / "bridge/briefs"


def ask_key(first_line: str) -> str:
    core = re.sub(r"\s*\(answered[^)]*\)", "", first_line)
    return hashlib.sha1(core[:90].encode()).hexdigest()[:10]   # same key as bin/observe


def parse_asks() -> dict:
    """asks.md entries: `- [ ] <date> <question> — options: A) … / B) … — context: …`
    followed by indented continuation lines."""
    try:
        text = ASKS.read_text()
    except OSError:
        text = ""
    entries, cur = [], None
    for line in text.splitlines():
        m = re.match(r"^- \[( |x)\] (.*)$", line)
        if m:
            cur = {"done": m.group(1) == "x", "first": m.group(2).strip(), "lines": [m.group(2)]}
            entries.append(cur)
        elif cur and (line.startswith("  ") or not line.strip()):
            cur["lines"].append(line.strip())
        else:
            cur = None
    out = {"open": [], "closed": []}
    for e in entries:
        raw = " ".join(l for l in e["lines"] if l).strip()
        first = re.sub(r"\s+", " ", raw)
        date = first[:10] if re.match(r"\d{4}-\d{2}-\d{2}", first) else ""
        rest = first[len(date):].strip()
        question, _, tail = rest.partition(" — options:")
        options_s, _, context = tail.partition(" — context:")
        options = []
        if options_s.strip():
            for part in re.split(r"\s+/\s+(?=[A-D](?:\)|\s|$))", options_s.strip()):
                m = re.match(r"([A-D])\)?\s*[:\-—]?\s*(.*)", part.strip(), re.S)
                if m:
                    options.append({"key": m.group(1), "label": m.group(2).strip(" .") or m.group(1)})
        item = {"key": ask_key(e["first"]), "date": date, "question": question.strip(),
                "options": options, "context": context.strip(), "raw": raw}
        out["closed" if e["done"] else "open"].append(item)
    out["closed"] = out["closed"][-8:][::-1]
    return out


def read_brief(key: str):
    """The reader's card for an ask, or None (not read yet, or unreadable)."""
    try:
        b = json.loads((BRIEFS / f"{key}.json").read_text())
    except (OSError, ValueError):
        return None
    return b if isinstance(b, dict) and b.get("key") == key else None
