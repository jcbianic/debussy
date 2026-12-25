"""versions: the commits of a board's file made into its versions (card 677, pure): who signed each, its message as a person reads it,
its lines."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from debussy.agent import Player
from debussy.board.views import BoardVersion, VersionAuthor
from debussy.kernel.caller import Caller, key, shown
from debussy.kernel.clock import stamp
from debussy.kernel.signature import Revision, unsigned

LAST = 50  # the versions read of a board's file


def author(caller: Caller, players: Mapping[str, Player], names: Mapping[str, str]) -> VersionAuthor:
    """A signer for a person: the agent that plays its session, else its name (`Assignments.names`). A session this machine does not know
    has no name: `shown` would give its id."""
    if caller.kind == "session" and (p := players.get(caller.ref)):
        return VersionAuthor(author=key(caller), author_name=p.persona.name, persona=p.persona, place=p.place, place_name=p.place_name)
    name = names.get(caller.ref, "") if caller.kind == "session" else shown(caller, names)
    return VersionAuthor(author=key(caller), author_name=name)


def version(r: Revision, authors: Sequence[VersionAuthor], boards: Mapping[str, str]) -> BoardVersion:
    """`boards`: the name of each board, by id, which takes the place of the id in the message; the diff's lines stay as they are."""
    said = unsigned(r.message)
    if boards:
        said = re.sub(rf"\b({'|'.join(map(re.escape, boards))})\b", lambda m: boards[m[1]], said)
    subject, _, body = said.partition("\n")
    return BoardVersion(
        commit=r.commit,
        at=stamp(r.at),
        subject=subject,
        body=body.strip(),
        created=r.created,
        added=sum(line.startswith("+") for line in r.lines),
        removed=sum(line.startswith("-") for line in r.lines),
        lines=r.lines,
        authors=list(authors),
    )
