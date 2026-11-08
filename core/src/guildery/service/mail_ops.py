"""The typed operation of `debussy mail` (ADR 0011 D12): `Send`, the request `mail send` takes, validated once. The behaviour is
`guildery.service.mail.Mail`'s; this is only the shape and its rules."""
from __future__ import annotations

import re

from pydantic import Field, model_validator

from guildery.service.agent_ops import Request

THREAD = re.compile(r"[a-z]+-[A-Za-z0-9._-]{1,60}")   # `proposal-x`, `scope-1.3.10`, `gov-ops`: a kind, a dash, a subject


class Send(Request):
    """`mail.send`: a message to `to`. Without a `thread` only the governor's mailbox takes it (the tick's gate); with one, `to` is a
    department asked in a Director conversation."""
    to: str = Field(min_length=1, description="The agent: `governor` without a thread, a department with one.")
    message: str = Field("", description="What to say; not blank with a thread.")
    thread: str = Field("", description="The Director conversation (or the subject's thread, e.g. proposal-<id>).")

    @model_validator(mode="after")
    def _rules(self) -> "Send":
        if self.thread and not THREAD.fullmatch(self.thread):
            raise ValueError(f"invalid thread: {self.thread}")
        if self.thread and not self.message:
            raise ValueError("empty message")
        return self
