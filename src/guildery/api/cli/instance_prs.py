"""bin/instance-prs's entry point: the mother reads the PRs an instance opens on the engine's repository (the work is
`guildery.service.instance_link.InstanceLink.review_prs`). bin/tick runs it every INSTANCE_PRS_EVERY_MIN minutes, after the kill-switch.

Exit 0 always: a gh call that fails is one line on stderr (bin/tick appends it to tick.log) and the next pass takes it up."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional, Sequence

from guildery.service.instance_link import InstanceLink


def main(argv: Sequence[str], *, home: Path | str, link: Optional[InstanceLink] = None) -> int:
    r = (link or InstanceLink.open(home)).review_prs()
    sys.stdout.write(r.out)
    sys.stderr.write(r.err)
    return 0
