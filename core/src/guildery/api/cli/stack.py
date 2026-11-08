"""bin/stack's entry point: one live product stack per open release/* branch (the work is `guildery.service.stacks.Stacks`, the
listing and the portal link `guildery.service.stack_portal.Portal`; the arguments, texts and exit codes are the bash script's).

  stack ls                  every stack: release, URL, commit, status
  stack up <release>        deploy <release> at its origin tip (worktree, deps, DB, frontend build, restart; no-op when current)
  stack down <release>      stop it (keeps worktree, DB, build)
  stack rm <release>        stop it and drop its worktree, DB and state
  stack refresh             tick hook: deploy a release never deployed, redeploy a stack whose branch moved when wanted (stack want)
                            or when the release's final make ci is asked on its head; remove stacks of merged releases
  stack want <release>      ask for its redeploy at the next refresh
  stack url                 the portal link (with its token)
  stack tunnel [ssh-dest]   the ssh command that forwards the portal and every stack's port to the Director's machine
  stack run <slug>          (systemd) backend + frontend in the foreground
  stack portal              (systemd) the login/switch portal
<release> is `1.3.10` or `release/1.3.10`.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional, Sequence

from guildery.service.stack_portal import Portal
from guildery.service.stacks import Result, Stacks

HELP = """stack — one live product stack per open release/* branch, reachable from the
Director's machine, so he tests a release without asking for captures
(Director 2026-09-26/27). The portal logs him in and switches releases.

  stack ls                  every stack: release, URL, commit, status
  stack up <release>        deploy <release> at its origin tip: worktree, deps,
                            DB (migrate; fresh DB gets the demo seeds), frontend
                            build, restart. The previous build keeps serving until
                            the new one is ready. No-op when already current.
  stack down <release>      stop it (keeps worktree, DB, build)
  stack rm <release>        stop it and drop its worktree, DB and state
  stack refresh             tick hook: deploy a release never
                            deployed; redeploy a stack whose branch moved only
                            when wanted (stack want) or when the release's
                            final make ci is asked on its head (bin/verify
                            release: queued, running or answered), else it
                            keeps serving its last build (one background job,
                            one build at a time); remove stacks whose release
                            was merged to main
  stack want <release>      ask for its redeploy at the next refresh: the
                            marker runtime/stacks/<slug>/want (dated), dropped
                            when that deploy ends, up or failed
  stack url                 the portal link (with its token)
  stack tunnel [ssh-dest]   the ssh command that forwards the portal and every
                            stack's port to the Director's machine
  stack run <slug>          (systemd) backend + frontend in the foreground
  stack portal              (systemd) the login/switch portal
<release> is `1.3.10` or `release/1.3.10`."""


def _say(r: Result) -> int:
    if r.out:
        sys.stdout.write(r.out)
        sys.stdout.flush()
    if r.err:
        sys.stderr.write(r.err)
    return r.code


def main(argv: Sequence[str], *, home: Path | str, stacks: Optional[Stacks] = None, portal: Optional[Portal] = None) -> int:
    cmd, rest = (argv[0] if argv else ""), list(argv[1:])
    arg = rest[0] if rest else ""
    if cmd in ("-h", "--help", "help"):
        print(HELP)
        return 0
    if cmd in ("ls", ""):
        sys.stdout.write((portal or Portal.open(home)).listing())
        return 0
    if cmd == "url":
        print((portal or Portal.open(home)).url())
        return 0
    if cmd == "tunnel":
        print((portal or Portal.open(home)).tunnel(arg))
        return 0
    if cmd == "portal":
        from guildery.api.cli import stack_portal
        return stack_portal.serve(portal or Portal.open(home))
    if cmd not in ("up", "down", "rm", "refresh", "want", "run"):
        print(f"stack: unknown command: {cmd} (bin/stack help)", file=sys.stderr)
        return 1
    stacks = stacks or Stacks.open(home)
    if cmd == "refresh":
        return _say(stacks.refresh())
    return _say(getattr(stacks, cmd)(arg))
