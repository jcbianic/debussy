"""views: what the module Runners answers. A view is pure: the service reads, the view shows."""

from __future__ import annotations

from debussy.kernel.views import View


class RunnerView(View):
    id: str  # `''` for the Hub's; never shown to a person (its name is)
    director: str  # the login of its Director, `''` for the Hub's: the shared work
    name: str
    joined_at: str
    seen_at: str
    retired_at: str
    protocol: int


class Joined(View):
    """What a join gives back: the runner's id and its token, in clear this once (only its hash is kept)."""

    id: str
    token: str
