"""notify: a message to the Director, out of the loop (bin/notify).

  send(raw)    the message (markdown with an optional frontmatter: reply_to, chat_id, ping, model, effort, context) to his
               devices (Web Push, Discord on or off: bin/push decides what it pushes) and to Discord: as the responder's bot,
               else the webhook, else a log line (runtime/logs/notify.log); only logged while Discord is off.
               True: delivered or deliberately only logged; False: the webhook was tried and failed.

The channels are `repository.channel`'s; this wires them from guildery.conf, the bot's env file (loaded for this process
only: sessions never inherit the token) and the secrets file (the webhook)."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Mapping

from guildery.repository.channel import Channel, Discord, WebPush, curl_post
from guildery.repository.settings import Settings


def _env_file(path: str) -> dict:
    """KEY=VALUE lines of a file the shell would source (`export` allowed, one pair of quotes dropped)."""
    out: dict = {}
    try:
        text = Path(path).read_text(errors="replace") if path else ""
    except OSError:
        return out
    for line in text.splitlines():
        m = re.match(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$", line)
        if m:
            v = m.group(2).strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            out[m.group(1)] = v
    return out


class Notify:
    def __init__(self, discord: Channel, push: Channel):
        self._discord, self._push = discord, push

    @classmethod
    def open(cls, home: Path | str, environ: Mapping[str, str] | None = None) -> "Notify":
        """The real channels of this home (`home`: the code's tree, where bin/push is; the state is GUILDERY_HOME's)."""
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(home, env)
        g = settings.get
        state = Path(g("GUILDERY_HOME") or home)
        secrets, bot = _env_file(g("SECRETS_FILE")), _env_file(g("DISCORD_BOT_ENV"))
        discord = Discord(log=Path(g("LOGS") or state / "runtime/logs") / "notify.log", off=g("DISCORD_OFF_FILE"),
                          modules_off=tuple(settings.words("MODULES_OFF")),
                          bot_token=bot.get("DISCORD_BOT_TOKEN") or env.get("DISCORD_BOT_TOKEN", ""),
                          channel=g("DISCORD_CHANNEL_ID") or env.get("DISCORD_CHANNEL_ID", ""),
                          director=g("DISCORD_DIRECTOR_ID") or env.get("DISCORD_DIRECTOR_ID", ""),
                          webhook=secrets.get("DISCORD_WEBHOOK_URL") or g("DISCORD_WEBHOOK_URL") or env.get("DISCORD_WEBHOOK_URL", ""),
                          http=curl_post)
        return cls(discord, WebPush(Path(home) / "bin/push"))

    def channels(self) -> "tuple[Channel, Channel]":
        """(Discord, push): what `Talk` gives a reply when it flushes the outbox."""
        return self._discord, self._push

    def send(self, raw: str) -> bool:
        self._push.send(raw)   # his devices, Discord on or off; never blocking
        return self._discord.send(raw)
