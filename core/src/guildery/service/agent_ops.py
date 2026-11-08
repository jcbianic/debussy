"""The typed requests of the session module (ADR 0013 D1): what each verb of `guildery.service.sessions.Sessions` takes, written
once, validated once. The CLI (`debussy session …`) builds them from its options; the gateway takes the same ones from a JSON body.
These are only the shapes and their rules; the behaviour is `Sessions`'s.

  Start      the options of a session's start (`tell(name, text, start=Start(...))`): they apply at start only
  Tell       `tell`: a name, a text, `fresh`, `awaited`
  Stop       `stop`: a name, a reason, `drain`
  ListQuery  `list`: the filters

`Spawn` is LEGACY (the old CLI's `spawn`), removed with it by the CLI slice of ADR 0013."""
from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

EFFORTS = ("low", "medium", "high", "xhigh", "max")
_AMOUNT = re.compile(r"[0-9]+(\.[0-9]+)?")   # what `--alert-usd` accepted: digits, an optional fraction


class Request(BaseModel):
    """Base of every request: immutable, no unknown field (a typo in a JSON body is an error, not a silent drop)."""
    model_config = ConfigDict(frozen=True, extra="forbid")


def _role(v: str) -> str:
    if v.startswith("-"):
        raise ValueError("must not start with '-'")
    return v


def _effort(v: str) -> str:
    if v and v not in EFFORTS:
        raise ValueError(f"{v}: one of {'|'.join(EFFORTS)}")
    return v


def _amount(v):
    if isinstance(v, str) and not _AMOUNT.fullmatch(v):
        raise ValueError(f"invalid amount: {v}")
    return v


class Start(Request):
    """How a new session starts. `role` decides its kind, policy and gates; `cwd` "" is the home; `model` an AIR model role
    (scout|default|slow; "" the role's policy); `budget`/`alert_usd` finite, non-negative USD; `tools` three-valued (None all,
    "" none, else a comma-separated list); `thread` a conversation turn's thread; `items`, `release` (a `release/` prefix is
    dropped), `dept`: its scope; `context`: the production board whose `roles` block it is read on; `board`: the product board of
    a card-<id> (NO_IMPROVE holds only the Guildery's); `cloud`: a run in Claude Code's cloud from `cwd`; `force` lifts the soft
    gates but the pool, `force_unknown` an unknown quota; `permissions`: Claude Code's (deny rules, additionalDirectories)."""
    role: str = Field(min_length=1, description="The role to start; must not start with '-'.")
    cwd: str = ""
    model: str = Field("", description="AIR model role: scout|default|slow (default: the role's policy).")
    effort: str = Field("", description=f"Claude Code's --effort: {'|'.join(EFFORTS)}.")
    budget: Optional[float] = Field(None, ge=0, allow_inf_nan=False, description="Per-run cap in USD.")
    alert_usd: Optional[float] = Field(None, ge=0, allow_inf_nan=False, description="Past this, alert the governor once.")
    tools: Optional[str] = None
    thread: str = ""
    items: tuple[str, ...] = ()
    release: str = ""
    dept: str = ""
    context: str = ""
    board: str = ""
    cloud: bool = False
    force: bool = False
    force_unknown: bool = False
    permissions: Optional[dict] = None

    _not_an_option = field_validator("role")(classmethod(lambda cls, v: _role(v)))
    _known_effort = field_validator("effort")(classmethod(lambda cls, v: _effort(v)))
    _plain_amount = field_validator("alert_usd", "budget", mode="before")(classmethod(lambda cls, v: _amount(v)))

    @field_validator("release")
    @classmethod
    def _bare_release(cls, v: str) -> str:
        return v.removeprefix("release/")


class Tell(Request):
    """`session.tell`: say `text` to the session `name` (a name, a uuid, a unique prefix, a run id)."""
    name: str = Field(min_length=1, description="The session: its name, uuid, a unique 4+ prefix, or a run id.")
    text: str = Field(description="What to say; not blank.")
    fresh: bool = False
    awaited: bool = True

    @field_validator("text")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be blank")
        return v


class Stop(Request):
    """`session.stop`: stop the latest run of `name`; `reason` or `drain` also close the session."""
    name: str = Field(min_length=1)
    reason: str = ""
    drain: bool = False


class ListQuery(Request):
    """`session.list`: equality filters (empty: any), at most `limit` sessions (0: all)."""
    status: str = ""
    role: str = ""
    kind: str = ""
    requester: str = ""
    name: str = ""
    cwd: str = ""
    context: str = ""
    board: str = ""
    release: str = ""
    dept: str = ""
    thread: str = ""
    limit: int = Field(0, ge=0)


# ==================================================================================================================
# LEGACY: the old CLI's `spawn` request, removed with api/cli/debussy.py's old session verbs (the CLI slice of ADR 0013).
# ==================================================================================================================

class Spawn(Request):
    """`agent.spawn` (LEGACY)."""
    role: str = Field(min_length=1)
    prompt: str = ""
    model: str = ""
    effort: str = ""
    cwd: str = ""
    budget: Optional[float] = Field(None, ge=0, allow_inf_nan=False)
    alert_usd: Optional[float] = Field(None, ge=0, allow_inf_nan=False)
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

    _not_an_option = field_validator("role")(classmethod(lambda cls, v: _role(v)))
    _known_effort = field_validator("effort")(classmethod(lambda cls, v: _effort(v)))
    _plain_amount = field_validator("alert_usd", mode="before")(classmethod(lambda cls, v: _amount(v)))

    @field_validator("release")
    @classmethod
    def _bare_release(cls, v: str) -> str:
        return v.removeprefix("release/")
