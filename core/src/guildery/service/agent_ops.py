"""The typed operations on agent sessions (ADR 0011 D12): the request each verb takes, written once, validated once. The CLI
(`debussy agent …`) builds them from its options; the gateway can take the same one from a JSON body. The behaviour stays
`guildery.service.sessions.Sessions`'s; these are only the shapes and their rules. `Tell` and `Spawn`."""
from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from guildery.service.sessions import EFFORTS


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


_AMOUNT = re.compile(r"[0-9]+(\.[0-9]+)?")   # what `bin/guildery spawn --alert-usd` accepted: digits, an optional fraction


class Spawn(Request):
    """`agent.spawn`: start a session of `role` on `prompt` (or continue `resume` in place). `tools` is three-valued: None is
    « all », "" is « none », anything else a comma-separated list; `queued` is the entry of a queued start being replayed."""
    role: str = Field(min_length=1, description="The role to start; must not start with '-'.")
    prompt: str = ""
    model: str = Field("", description="AIR model role: scout|default|slow (default: the role's policy).")
    effort: str = Field("", description=f"Claude Code's --effort: {'|'.join(EFFORTS)}.")
    cwd: str = ""
    budget: Optional[float] = Field(None, ge=0, allow_inf_nan=False, description="Per-session cap in USD.")
    alert_usd: Optional[float] = Field(None, ge=0, allow_inf_nan=False, description="Past this, alert the governor once.")
    tools: Optional[str] = None
    resume: str = ""
    thread: str = ""
    items: tuple[str, ...] = ()
    release: str = ""
    dept: str = ""
    cloud: bool = False
    force: bool = False
    force_unknown: bool = False
    queued: str = ""

    @field_validator("role")
    @classmethod
    def _not_an_option(cls, v: str) -> str:
        if v.startswith("-"):
            raise ValueError("must not start with '-'")
        return v

    @field_validator("effort")
    @classmethod
    def _known_effort(cls, v: str) -> str:
        if v and v not in EFFORTS:
            raise ValueError(f"{v}: one of {'|'.join(EFFORTS)}")
        return v

    @field_validator("alert_usd", mode="before")
    @classmethod
    def _plain_amount(cls, v):
        if isinstance(v, str) and not _AMOUNT.fullmatch(v):
            raise ValueError(f"invalid amount: {v}")
        return v

    @field_validator("release")
    @classmethod
    def _bare_release(cls, v: str) -> str:
        return v.removeprefix("release/")

    def replay(self, cwd_base: str) -> tuple[str, ...]:
        """The words a queued start is replayed with. `bin/spawn-drain` still replays through `bin/guildery spawn`, so they are
        that command's words until the drain speaks debussy (ADR 0011 plan, step 3). `--force` is never replayed (the drain
        decides for itself); `--tools` is whenever given, "" (no tools) included; a relative `cwd` is made absolute from `cwd_base`."""
        w: list[str] = []
        for flag, value in (("--model", self.model), ("--effort", self.effort), ("--budget", self.budget), ("--alert-usd", self.alert_usd),
                            ("--thread", self.thread), ("--dept", self.dept)):
            if value not in ("", None):
                w += [flag, str(value)]
        if self.tools is not None:
            w += ["--tools", self.tools]
        if self.cwd:
            w += ["--cwd", self.cwd if self.cwd.startswith("/") else f"{cwd_base}/{self.cwd}"]
        if self.resume:
            w += ["--resume", self.resume]
        if self.release:
            w += ["--release", self.release]
        for i in self.items:
            w += ["--item", i]
        w += [f for f, on in (("--cloud", self.cloud), ("--force-unknown", self.force_unknown)) if on]
        return tuple(w)
