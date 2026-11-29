"""learning: `debussy agent learn`, the one command of the noun `agent` that the Card brick serves (ADR 0042, D8, amended by card 168).
`agent.py` registers it and names no brick above Agent: what the request opens, and where, is said here.

    debussy agent learn --name ID [--among version|last|all] [--last N] [--json]
        the Director asks an agent to learn from its assignments: a card of the instance's own board is born, its brief the assignments
        chosen and what they were born of. Prints `learning card <n> « <title> » on <board>`
"""

from __future__ import annotations

from typing import Annotated, Literal

import typer

from debussy.agent import Learning
from debussy.card import Learn
from debussy.kernel.errors import invalid
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

AgentId = Annotated[str, typer.Option("--name", "--id", help="An agent: its id, the name of its file in `agents/` (lead).")]


@guarded
def learn(
    name: AgentId = "",
    among: Annotated[
        Literal["version", "last", "all"],
        typer.Option(help="Which assignments it reads: those born of its version now, the last ones (--last), or all."),
    ] = "version",
    last: Annotated[int, typer.Option(min=1, max=100, help="How many of the last ones.")] = 5,
    as_json: Json = False,
) -> None:
    """Ask an agent to learn from its assignments (ADR 0042, D8): a card of the instance's own board (`self = true`) is born, its
    brief the assignments chosen and what they were born of, which its handler works from. Refused when the instance has no own board
    or a card of that agent's learning is open. The Director's act: refused inside a session."""
    if not name.strip():
        raise invalid("AGENT", "donnez un agent : --name <id>")
    debussy = wiring.debussy()
    card = debussy.cards.create(Learn(name.strip(), Learning(among=among, last=last)), caller_of(debussy))
    output(card, as_json, lambda c: f"learning card {c.id} « {c.title} » on {c.board_name}")
