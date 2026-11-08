"""_converse: what the conversation commands share (private to service/converse.py).

The rendering of a conversation for a prompt (bin/conversation's `render`), the words of a turn's prompt
(bin/converse's `about`, `## Now`, `## Signals`), and the rule that a turn does not resume a heavy or old
session (bin/lib/converse-resume.sh's `too_heavy_or_old`)."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Optional

from guildery.domain import moment
from guildery.repository.state_store import PARIS

_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")   # `date +%a` under LC_ALL=C
_DATED = re.compile(r"-[0-9]{8}-[0-9]{6}$")


def fm(text: str, key: str) -> str:
    """bin/conversation's `fm`: the first word after `key:` in the frontmatter (a file whose first line is not
    `---` has none), "" when absent."""
    lines = text.split("\n")
    if not lines or not lines[0].startswith("---"):
        return ""
    for line in lines[1:]:
        if line.startswith("---"):
            break
        words = line.split()
        if words and words[0] == key + ":":
            return words[1] if len(words) > 1 else ""
    return ""


def body_of(text: str) -> str:
    """The message without its frontmatter, leading blank lines and trailing newlines dropped."""
    lines, out, head = text.split("\n"), [], False
    for i, line in enumerate(lines):
        if i == 0 and re.fullmatch(r"---[ \t]*", line):
            head = True
        elif head and re.fullmatch(r"---[ \t]*", line):
            head = False
        elif not head:
            out.append(line)
    return "\n".join(out).lstrip("\n").rstrip("\n")


def paris_stamp(ts: float) -> str:
    d = datetime.fromtimestamp(ts, timezone.utc).astimezone(PARIS)
    return f"{_DAYS[d.weekday()]} {d:%Y-%m-%d %H:%M}"


def relative(path: Path | str, home: Path) -> str:
    for base in (home, home.resolve()):
        try:
            return str(Path(path).relative_to(base))
        except ValueError:
            pass
    return str(path)


def render(path: Path | str, mtime: float, kind: str, limit: int, home: Path, pointer: bool = False) -> str:
    """One message as `[who, when]` and its body, cut at `limit` characters (`pointer`: and a line naming the
    file). `kind`: `inbox` (a Director's message, or a department asking in a thread), `mailbox` (agent mail),
    else the Guildery's own."""
    text = Path(path).read_text(errors="replace")
    mid, frm, to = fm(text, "message_id"), fm(text, "from"), fm(text, "to")
    if kind == "inbox":
        if not frm or frm == "director":
            frm = "Director"
        who = f"{frm}{' → ' + to if to else ''}{' · message_id ' + mid if mid else ''}"
    elif kind == "mailbox":
        who = f"agent {frm or '?'}"
    else:
        who = frm or "Guildery"
    body = body_of(text)
    if len(body) > limit:
        body = body[:limit] + " […]"
        if pointer:
            body += f"\n(cut at {limit} characters: the rest in `{relative(path, home)}`)"
    return f"[{who}, {paris_stamp(mtime)}]\n{body}\n\n"


def own(path: Path | str, agent: str, inbox: bool) -> bool:
    """Written by `agent` (`from:`); for the governor also the replies with no `from:` (its ops runs', the
    tick's). An inbox message with no `from:` is the Director's."""
    frm = fm(Path(path).read_text(errors="replace"), "from")
    return frm == agent or (agent == "governor" and not frm and not inbox)


def pick(*docs: Optional[Mapping]) -> str:
    """The first non-empty value among `docs` (each already narrowed to the key)."""
    for d in docs:
        if d:
            return str(d)
    return ""


def now_section(now: datetime, settings: Any, journal: str, committee: bool = False) -> str:
    g = settings.get
    paris = now.astimezone(PARIS)
    stamp = f"{now.astimezone(timezone.utc):%Y-%m-%d %H:%M} UTC · {_DAYS[paris.weekday()]} {paris:%Y-%m-%d %H:%M} Paris"
    repo, checkout = g("PRODUCT_REPO"), g("PRODUCT_DIR")
    if committee:
        return f"\n## Now\n{stamp} · product repo `{repo}`, checkout `{checkout}`\n"
    return (f"\n## Now\n{stamp} · release branch `{g('RELEASE_BRANCH')}` · product repo `{repo}` (`gh -R {repo} …`), checkout `{checkout}`\n"
            f"- Latest journal: `{journal}`\n")


def jq_pretty(value: Any) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False)


def signals_of(doc: Any, agent: str) -> str:
    """`jq '.[$id] // {}'`: null and false read as absent."""
    v = doc.get(agent) if isinstance(doc, dict) else None
    return jq_pretty({} if v is None or v is False else v)


# A card's unblock thread (proposal 2026-11-03-d2): unblock-card-<kind>-<ref>, opened by the console's « Débloquer » on any card.
# An issue's or a PR's ref is <N> on the product repo, <context>-<N> on a production context's ($INSTANCE_DIR/contexts/<context>.json).
CARD_WORDS = {
    "issue": "issue {repo}#{n} (`gh issue view {n} -R {repo} --comments`)",
    "pr": "PR {repo}#{n} (`gh pr view {n} -R {repo} --comments`, its review and its checks)",
    "proposal": "the improvement `{ref}` of the Auto-amélioration board (its framing in `memory/log/proposals/`, its run `improve-{ref}`)",
    "ask": "the open ask `{ref}` of bridge/asks.md",
    "release": "release {ref} (branch `release/{ref}`, its milestone, its PRs and its steps)",
}
_CARD = re.compile(r"unblock-card-(issue|pr|proposal|ask|release)-([\w.\-]+)")
_GH_REF = re.compile(r"(?:([a-z][a-z0-9_]*)-)?([0-9]+)")


def card_of(subject: str) -> Optional[tuple[str, str]]:
    """(kind, ref) of an unblock-card-<kind>-<ref> subject (kind: issue, pr, proposal, ask, release), None for any other."""
    m = _CARD.fullmatch(subject)
    if not m or (m.group(1) in ("issue", "pr") and not _GH_REF.fullmatch(m.group(2))):
        return None
    return m.group(1), m.group(2)


def card_context(ref: str) -> tuple[str, str]:
    """(production context, number) of an issue's or a PR's ref: ("", "41") for 41, ("prod", "12") for prod-12."""
    m = _GH_REF.fullmatch(ref)
    return (m.group(1) or "", m.group(2)) if m else ("", ref)


# A board's discussion (proposal 2026-11-04-d24): board-<kind>-<stamp>, opened by the console's « Discuter » on a board's header, with AIOps.
# Only the Auto-amélioration board (`self`) for now; the production boards are a second card.
BOARDS = {"self": "the Auto-amélioration board (the Guildery's own improvements, `memory/log/proposals/`, their runs `improve-<id>`)"}
BOARD_LINES = 40   # the frozen excerpt's length at most, its heading included


def one_line(text: str, n: int) -> str:
    """`text` on one line, cut at `n` characters."""
    t = " ".join(str(text).split())
    return t if len(t) <= n else t[:n - 1] + "…"


def board_of(subject: str) -> Optional[str]:
    """The board kind of a board-<kind> subject (`self`), None for any other."""
    kind = subject.removeprefix("board-") if subject.startswith("board-") else ""
    return kind if kind in BOARDS else None


def about(subject: str, agent: str, name: str, g) -> str:
    """What the conversation is about, for the agent (the `## This conversation` section)."""
    repo, s = g("PRODUCT_REPO"), subject
    lead = ("You lead it" if agent == "product" else "You are a second voice in it: answer what you were asked")
    if s == "dept-governor":
        return "the main chat with the Director (the console's Conversation tab): your replies are shown there and pushed to his devices"
    if s.startswith("dept-"):
        return f"the Director's conversation with the {name} department"
    if s.startswith("gov-"):
        return ("the governor's permanent thread with your department (`department.md` § *The governor's thread*): it hands you your slice of "
                "its work; your reply goes to its mailbox and wakes it. Each turn here starts fresh with the thread's last messages")
    if s.startswith("pr-"):
        return f"PR #{s[3:]} (`gh pr view {s[3:]} -R {repo}`, its review and its code)"
    if s.startswith("issue-"):
        return f"issue #{s[6:]} (`gh issue view {s[6:]} -R {repo}`)"
    if s.startswith("release-"):
        v = s[8:]
        return f"release {v} (branch `release/{v}`, its milestone and PRs)"
    if s.startswith("grill-"):
        v = s[6:]
        return (f"the grill of release {v} (`bridge/grills/{v}.json`: the plan and the questions put to the Director, each with its `owner` "
                f"department; branch `release/{v}`, its milestone and PRs; department.md *Grill*). Product leads it; the department owning a "
                f"question answers when he asks to dig or when Product asks it. His answers to its questions arrive here as `grill:` messages. {lead}")
    if s.startswith("review-"):
        v = s[7:]
        return (f"the review of release {v} (`bridge/release-reviews/{v}.json`: its verdict and findings; branch `release/{v}`, its milestone "
                f"and PRs). His triage of each finding arrives here as `review:` messages")
    if s.startswith("scope-"):
        v = s[6:]
        return (f"the cadrage of release {v} (which issues the milestone `{v}` holds, their `priority:*` and `dept:*` labels, the release's "
                f"semver nature; department.md *Cadrage*). Product leads it; other departments speak in it when Product or the Director asks "
                f"them. His validation of the scope arrives here as a `scope:` message. {lead}")
    if s.startswith("straighten-"):
        v = s[11:]
        return (f"the mise au carré of release {v} (`bridge/straighten/{v}.json`: what bin/straighten put in order and left; branch "
                f"`release/{v}` against main, the milestone's labels, the PR to main)")
    if s.startswith("ask-"):
        return f"the open ask `{s[4:]}` of bridge/asks.md"
    if s.startswith("proposal-"):
        p = s[9:]
        return (f"the improvement `{p}` of the Auto-amélioration board (its framing: `memory/log/proposals/`, the weekly file or `{p}.json`; "
                f"an idea not framed yet has none: your charter § *Frame an idea*)")
    if card := card_of(s):
        kind, ref = card
        ctx, n = card_context(ref) if kind in ("issue", "pr") else ("", ref)
        prod = (f". It is a card of the production context `{ctx}` (`$INSTANCE_DIR/contexts/{ctx}.json`): this thread allows no gesture "
                f"its charter forbids (merge, staging, protected paths): propose it, the Director does it") if ctx else ""
        words = (f"{'issue' if kind == 'issue' else 'PR'} #{n} of the production context `{ctx}` (its repo: `## The card`)" if ctx
                 else CARD_WORDS[kind].format(ref=ref, n=n, repo=repo))
        return (f"one card the Director wants moving again: {words}. "
                f"He says what is stuck; its live excerpt is the `## The card` section below, recomputed at each turn (governor.md § "
                f"*Unblocking a card*): act in the turn, and close the thread with its bilan once the card moves{prod}")
    if board := board_of(s):
        return (f"{BOARDS[board]} as a whole, not one card: the Director opened this discussion from the board's header. Its state when the "
                f"discussion opened is the `## This board's state` section below, frozen once and dated, served as is at each turn: cards have moved "
                f"since, so check the live sources again (the framing, `debussy session list`, the card's thread) before any answer about a "
                f"card's state, and name the cards you speak of by their id")
    if s.startswith("unblock-"):
        v = s[8:].split("-", 1)[0]
        k = s[len("unblock-") + len(v) + 1:]
        if k.startswith("main-"):
            what = f"« {k[5:]} dans main » (its PR to main, merged by the Director)"
        elif k == "autre":
            what = "nothing the console could group: neither « X.Y.Z dans main » nor any #N (or no `Attend :` comment at all)"
        else:
            what = f"#{k} (the first #N of the line, no « X.Y.Z dans main » in it)"
        return (f"the cards of release {v} blocked on one same thing: the open issues of milestone `{v}` labelled `status:blocked` whose last "
                f"`Attend :` comment waits, by its first line, on {what} (the console groups them so: « X.Y.Z dans main » first, else the "
                f"line's first #N, else « autre »; `gh issue list -R {repo} --milestone {v} --label status:blocked --state open --json "
                f"number,title,comments`). The Director wants to unblock them in conversation (governor.md § *Unblocking with the Director*)")
    return f"`{s}`"


def why_not_resumed(rec: Mapping, now: float, g, transcript_bytes: int) -> str:
    """bin/lib/converse-resume.sh `too_heavy_or_old`: why this session must not be resumed ("" when it may)."""
    tokens = int(float(rec.get("context_tokens") or 0))
    if tokens > 0:
        limit = int(float(g("CONVERSE_RESUME_MAX_TOKENS") or 150000))
        if tokens >= limit:
            return f"context {tokens // 1000}k >= {limit // 1000}k"
    else:
        limit = int(float(g("CONVERSE_RESUME_MAX_BYTES") or 600000))
        if transcript_bytes >= limit:
            return f"no context recorded, transcript {transcript_bytes // 1000} kB >= {limit // 1000} kB"
    end = parse_time(rec.get("ended_at") or rec.get("started_at"))
    maxs = g("CONVERSE_RESUME_MAX_AGE_H") or "5"
    hours = (now - end.timestamp()) / 3600 if end else 0.0
    return f"idle {hours:.1f} h > {maxs} h" if hours > float(maxs) else ""


parse_time = moment.parse   # an ISO time as an aware datetime (naive = Paris), None when it is not one (converse reads it)
