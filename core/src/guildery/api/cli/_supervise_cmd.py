"""`debussy supervise …`: mounted as it is (ADR 0013, "same words"); the grammar is `_supervise`'s, the work
`guildery.service.supervision.Supervision` and `supervise_verbs.SupervisorVerbs`. The words after `supervise` go to it untouched
(a `--` included). Exit 0 done, 2 usage, 3 held or refused, 1 the effect failed (see `_supervise`)."""
from __future__ import annotations

import typer

from . import _supervise
from ._root import ctx_of, exit_with, usage_text, words_after

NOUN = "supervise"
HELP = "The supervision of the orchestrated cards: scan, wake, deliver, and a supervisor's verbs. See `supervise` with no verb."


def _signer(c) -> str:
    """Who signs a `supervise wake` in the ledger: the calling session's role (a dispatcher, an orchestrator, the governor),
    « manual » for a session id with no record, « director » only from outside any session."""
    from guildery.service.switches import caller_role, tree_settings
    return caller_role(c.home, c.environ, tree_settings(c.home, c.environ), ancestors=c.ancestors)


def command(ctx: typer.Context) -> None:
    from guildery.service.supervise_verbs import SupervisorVerbs
    from guildery.service.supervision import Supervision
    c = ctx_of(ctx)
    supervision, verbs = c.service("supervision"), c.service("verbs")
    try:
        code = _supervise.main(words_after(c, NOUN), c.out,
                               lambda supervised: supervision or Supervision.for_tree(c.home, c.environ, supervised=supervised),
                               err=c.err, by=lambda: _signer(c), verbs=lambda: verbs or SupervisorVerbs.for_tree(c.home, c.environ))
    except _supervise.Usage as e:
        c.err.write(f"{e}\n")
        c.out.write(usage_text(_supervise.USAGE))
        code = 2
    exit_with(code)
