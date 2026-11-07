"""The typed operations on agent sessions (ADR 0011 D12): the request each verb takes, written once, validated once. The CLI
(`debussy agent …`) builds them from its options; the gateway can take the same one from a JSON body. The behaviour stays
`guildery.service.sessions.Sessions`'s; these are only the shapes and their rules. First one: `Tell`."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Request(BaseModel):
    """Base of every operation's request: immutable, no unknown field (a typo in a JSON body is an error, not a silent drop)."""
    model_config = ConfigDict(frozen=True, extra="forbid")


class Tell(Request):
    """`agent.tell`: say something to a session."""
    id: str = Field(min_length=1, description="The session's id (or a prefix of it).")
    message: str = Field(description="What to say; not blank.")

    @field_validator("message")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be blank")
        return v
