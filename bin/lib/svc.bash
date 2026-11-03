#!/usr/bin/env bash
# svc — start, restart or check a Guildery service, whatever the host's service manager.
#   svc start <unit>               start it, don't wait (a no-op when it runs)
#   svc restart <unit>             restart it
#   svc is-active [--quiet] <unit> 0 when it runs, 3 when not; prints active|inactive unless --quiet
# Linux: systemctl --user, exactly the calls bin/land, bin/console and bin/responder
# made before (start with --no-block); the exit code is systemctl's.
# Darwin: the launchd agent gui/$UID/app.guildery.<name> (ops/launchd/), <name> the
# unit without .service nor its guildery- prefix: guildery-console → app.guildery.console.
# Only tick, console, responder, sync, gateway and console2 have a plist: a templated unit (guildery-compact@production)
# is not mapped there, its kickstart fails and is-active says inactive.
set -uo pipefail

usage() { echo "usage: svc start|restart <unit> | svc is-active [--quiet] <unit>" >&2; exit 2; }

cmd=${1:-}
[ $# -gt 0 ] && shift
quiet=false
if [ "$cmd" = is-active ] && [ "${1:-}" = --quiet ]; then quiet=true; shift; fi
[ $# -eq 1 ] && [ -n "$1" ] || usage
unit=$1

case $(uname -s) in
  Linux)
    case $cmd in
      start) exec systemctl --user start --no-block "$unit" ;;
      restart) exec systemctl --user restart "$unit" ;;
      is-active)
        if $quiet; then exec systemctl --user is-active --quiet "$unit"; fi
        exec systemctl --user is-active "$unit" ;;
      *) usage ;;
    esac ;;
  Darwin)
    name=${unit%.service}
    target="gui/$UID/app.guildery.${name#guildery-}"
    case $cmd in
      start) exec launchctl kickstart "$target" ;;
      restart) exec launchctl kickstart -k "$target" ;;
      is-active)
        # launchctl print fails for an agent not loaded; a loaded one says « state = running » while it runs.
        out=$(launchctl print "$target" 2>/dev/null) || out=""
        if grep -q '^[[:space:]]*state = running$' <<< "$out"; then
          $quiet || echo active
          exit 0
        fi
        $quiet || echo inactive
        exit 3 ;;
      *) usage ;;
    esac ;;
  *) echo "svc: no service manager known for $(uname -s)" >&2; exit 1 ;;
esac
