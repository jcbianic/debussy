"""bin/relocate-transcripts's entry point: move the Guildery's session transcripts off the system partition, once (the work is
`guildery.service.transcripts.Transcripts`; the texts and exit codes are the bash script's). Exit 0 done, 1 error, 75 busy."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional, Sequence

from guildery.service.transcripts import Transcripts


def main(argv: Sequence[str], *, home: Path | str, transcripts: Optional[Transcripts] = None) -> int:
    transcripts = transcripts or Transcripts.open(home)
    r = transcripts.relocate()
    sys.stdout.write(r.out)
    sys.stderr.write(r.err)
    return r.code
