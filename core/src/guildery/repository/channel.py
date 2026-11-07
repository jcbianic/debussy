"""channel: where the Guildery's words to the Director go out (the port `Channel`, three adapters).

  send(raw) -> bool     one message, as bin/notify takes it: markdown text with an optional frontmatter
                        (`reply_to:`, `chat_id:`, `ping:`, `model:`, `effort:`, `context:`: metadata, never
                        posted). True: delivered, or deliberately only logged (Discord is off, nothing
                        to post to); False: a channel that was tried and failed.

  Discord       what bin/notify does, REST as the responder's bot (the Director sees one author, `reply_to:`
                threads the answer), the webhook when the bot fails, a log line when neither is set. Off
                (operating/DISCORD_OFF, or `discord` in MODULES_OFF): the log line only.
  LogOnly       the journal alone (runtime/logs/notify.log): for an instance with no channel.
  FakeChannel   (channel_fake.py) keeps what it was given, for tests.

Every log line is `<ISO time> [notify:<why>] <text cut at 200>` in runtime/logs/notify.log, as bin/notify's.
  WebPush       bin/push: the Director's subscribed devices (Web Push, RFC 8291), through the script, which
                keeps the `cryptography` package out of this one (it never blocks: a failure is only a False
                nobody reads, as bin/notify's `|| true`).
"""
from __future__ import annotations

import json
import re
import subprocess
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional, Protocol

from guildery.repository.state_store import PARIS

CONTENT_MAX = 1850   # Discord's limit is 2000: the mention and the footer come on top
API = "https://discord.com/api/v10/channels/{chat}/messages"


class Channel(Protocol):
    def send(self, raw: str) -> bool: ...


def split(raw: str) -> tuple[str, str]:
    """(frontmatter lines, body) of a message as bin/notify's awk reads it: the block between the `---` of
    the first line and the next, the rest after it; no block: ("", raw)."""
    lines = raw.split("\n")
    if lines and re.fullmatch(r"---[ \t]*", lines[0]):
        for i in range(1, len(lines)):
            if re.fullmatch(r"---[ \t]*", lines[i]):
                return "\n".join(lines[1:i]), "\n".join(lines[i + 1:])
        return "\n".join(lines[1:]), ""
    return "", raw


def _line(fm: str, key: str, pattern: str) -> str:
    m = re.search(rf"^[ \t]*{key}:[ \t]*{pattern}", fm, re.M)
    return m.group(1) if m else ""


def _post(url: str, headers: dict, body: dict) -> None:
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
    urllib.request.urlopen(req, timeout=30).close()


def curl_post(url: str, headers: dict, body: dict) -> None:
    """`_post` through `curl -fsS`, as bin/notify posted (a `curl` first on PATH is the tests' stand-in:
    nothing leaves the machine); raises OSError on a failure."""
    cmd = ["curl", "-fsS", *[a for k, v in {**headers, "Content-Type": "application/json"}.items() for a in ("-H", f"{k}: {v}")],
           "-d", "@-", url]
    r = subprocess.run(cmd, input=json.dumps(body, ensure_ascii=False).encode(), capture_output=True)
    if r.returncode:
        raise OSError(r.stderr.decode(errors="replace").strip() or f"curl rc={r.returncode}")


class _Journal:
    def __init__(self, log: Path | str, clock: Optional[Callable[[], datetime]] = None):
        self._log = Path(log)
        self._clock = clock or (lambda: datetime.now(PARIS))

    def note(self, why: str, text: str) -> None:
        self._log.parent.mkdir(parents=True, exist_ok=True)
        with open(self._log, "a") as f:
            f.write(f"{self._clock().isoformat(timespec='seconds')} [notify:{why}] {text[:200]}\n" if why else
                    f"{self._clock().isoformat(timespec='seconds')} [notify] {text}\n")


class LogOnly:
    """The journal alone: every message is a line of the notify log, none leaves the machine."""

    def __init__(self, log: Path | str, clock: Optional[Callable[[], datetime]] = None):
        self._journal = _Journal(log, clock)

    def send(self, raw: str) -> bool:
        fm, body = split(raw)
        self._journal.note("journal", (body.rstrip("\n") if fm and body.strip() else raw.rstrip("\n")))
        return True


class Discord:
    """bin/notify's Discord post. `log`: the notify log; `off`: the DISCORD_OFF flag file; `modules_off`:
    guildery.conf's MODULES_OFF words; `bot_token`/`channel`/`director`/`webhook`: as the conf and the
    responder's env file give them; `http(url, headers, body)` posts JSON and raises on a failure
    (urllib by default)."""

    def __init__(self, *, log: Path | str, off: Path | str = "", modules_off: tuple = (), bot_token: str = "",
                 channel: str = "", director: str = "", webhook: str = "",
                 http: Callable[[str, dict, dict], None] = _post, clock: Optional[Callable[[], datetime]] = None):
        self._journal = _Journal(log, clock)
        self._off, self._modules_off = Path(off) if off else None, tuple(modules_off)
        self._token, self._channel, self._director, self._webhook = bot_token, channel, director, webhook
        self._http = http

    def send(self, raw: str) -> bool:
        fm, body = split(raw)
        msg = body.rstrip("\n") if fm and body.strip() else raw.rstrip("\n")
        msg = msg[:CONTENT_MAX]
        model = _line(fm, "model", r"(.*)")
        ctx, effort = _line(fm, "context", r"(\d*)"), _line(fm, "effort", r"([a-z]*)")
        if model:
            msg += f"\n-# {model}" + (f" · effort {effort}" if effort else "") + (f" · contexte {ctx} %" if ctx else "")
        reply_to = _line(fm, "reply_to", r"[\"']*(\d*)")
        chat = _line(fm, "chat_id", r"[\"']*(\d*)") or self._channel
        director = "" if re.search(r"^[ \t]*ping:[ \t]*[\"']?(false|no|0)", fm, re.M | re.I) else self._director
        if director and not reply_to:
            msg = f"<@{director}> {msg}"
        mentions: dict = {"parse": []}
        if director:
            mentions["users"] = [director]
            if reply_to:
                mentions["replied_user"] = True

        if (self._off and self._off.is_file()) or "discord" in self._modules_off:
            self._journal.note("discord-off", msg)
            return True
        if self._token and chat:
            body_json: dict = {"content": msg, "allowed_mentions": mentions}
            if reply_to:
                body_json["message_reference"] = {"message_id": reply_to, "fail_if_not_exists": False}
            try:
                self._http(API.format(chat=chat), {"Authorization": f"Bot {self._token}"}, body_json)
                return True
            except Exception:
                self._journal.note("", "bot post failed, trying the webhook")
        if not self._webhook:
            self._journal.note("undelivered", msg)
            return True
        try:
            self._http(self._webhook, {}, {"content": msg, "username": "The Guildery", "allowed_mentions": mentions})
            return True
        except Exception:
            return False


class WebPush:
    """bin/push as a channel: the message goes to the script's stdin, as bin/notify gave it. `run(cmd, text)`
    runs it (subprocess by default); whatever it does, `send` is True: Web Push never blocks a post."""

    def __init__(self, script: Path | str, run: Optional[Callable[[list, str], object]] = None):
        self._script = str(script)
        self._run = run or (lambda cmd, text: subprocess.run(cmd, input=text, text=True, capture_output=True, timeout=60))

    def send(self, raw: str) -> bool:
        try:
            self._run([self._script], raw)
        except Exception:
            pass
        return True
