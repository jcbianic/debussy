#!/usr/bin/env bash
# launchd — the engine's services on macOS, as launchd user agents (systemd's
# ops/systemd/ on Linux; operating/instances.md § 4). Without them nothing runs
# by itself on a Mac: no tick, so no conversation, no landing, no drive.
#   bin/launchd install [tick|console|responder|sync|gateway|console2…]   render the agents
#                     (default: tick and console) to ~/Library/LaunchAgents and (re)load them.
#                     The v2-only set (instance mauricio): bin/launchd install tick gateway console2
#                     (bin/console2 build first: console2 never builds at start)
#   bin/launchd uninstall [<service>…]   unload and remove them
#   bin/launchd status [<service>…]      one line each: loaded / not loaded
# Each agent is ops/launchd/app.guildery.<service>.plist with __GUILDERY_HOME__
# this home and __PATH__ the PATH it is installed with (launchd reads no
# profile: Homebrew's bash 5 and GNU gnubin must be in it, bin/doctor), under
# the label bin/lib/svc drives: tick every 60 s (its flock makes an overlapping
# run a no-op), console and responder kept alive, sync every 6 h. The console skipped by install when a console started by
# hand already holds CONSOLE_PORT (stop it, then `bin/launchd install console`).
# GUILDERY_INSTANCE, when set in the environment of `install`, is written into the
# EnvironmentVariables of every agent it renders (launchd reads no profile: without it the
# agent would start the legacy instance); unset, nothing is written, no default.
# Off macOS, or with GUILDERY_LAUNCHD_OFF=1 (the tests), it says so and does
# nothing. LAUNCH_AGENTS_DIR overrides ~/Library/LaunchAgents.
# Exit: 0 done (status: every one loaded); 1 a load failed (status: one is not
# loaded); 2 usage.
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
. "$here/../guildery.conf"
usage() { echo "usage: bin/launchd install|uninstall|status [tick|console|responder|sync|gateway|console2…]" >&2; exit 2; }
[ $# -ge 1 ] || usage
cmd=$1; shift
case $cmd in install|uninstall|status) ;; *) usage ;; esac
services=("$@"); [ ${#services[@]} -gt 0 ] || services=(tick console)
for s in "${services[@]}"; do case $s in tick|console|responder|sync|gateway|console2) ;; *) usage ;; esac; done
if [ "$(uname -s)" != Darwin ] || [ "${GUILDERY_LAUNCHD_OFF:-}" = 1 ]; then
  echo "launchd: not macOS (or GUILDERY_LAUNCHD_OFF), nothing done: the systemd units of ops/systemd/ run the engine there"
  exit 0
fi

agents=${LAUNCH_AGENTS_DIR:-$HOME/Library/LaunchAgents}
domain="gui/$(id -u)"
label() { echo "app.guildery.$1"; }
# A value for sed's replacement: its \, & and the | delimiter escaped, then XML-escaped.
subst() { sed -e 's/&/\&amp;/g' -e 's/</\&lt;/g' -e 's/>/\&gt;/g' -e 's/[\\&|]/\\&/g' <<<"$1"; }
instance_env() { # the GUILDERY_INSTANCE entry, or nothing when it is not set
  [ -z "${GUILDERY_INSTANCE:-}" ] || printf '<key>GUILDERY_INSTANCE</key><string>%s</string>' "$(subst "$GUILDERY_INSTANCE")"
}
plist() { # service → the agent's plist on stdout
  sed -e "s|<!--__INSTANCE_ENV__-->|$(instance_env)|g" -e "s|__GUILDERY_HOME__|$(subst "$GUILDERY_HOME")|g" -e "s|__PATH__|$(subst "$PATH")|g" \
    "$here/../ops/launchd/$(label "$1").plist"
}

loaded() { launchctl print "$domain/$(label "$1")" >/dev/null 2>&1; }
port_held() { lsof -nP -iTCP:"${CONSOLE_PORT:-8905}" -sTCP:LISTEN >/dev/null 2>&1; }

rc=0
for s in "${services[@]}"; do
  l=$(label "$s") f="$agents/$(label "$s").plist"
  case $cmd in
    install)
      if [ "$s" = console ] && ! loaded console && port_held; then
        echo "console: skipped, a console started by hand holds port ${CONSOLE_PORT:-8905}: stop it, then bin/launchd install console"
        continue
      fi
      mkdir -p "$agents" "$LOGS"
      plist "$s" > "$f.tmp" && mv "$f.tmp" "$f"
      launchctl bootout "$domain/$l" >/dev/null 2>&1 || true
      # bootout returns before the old job is gone: bootstrap fails (5) until it is.
      ok="" err=""
      for _ in 1 2 3 4 5 6 7 8 9 10; do
        if err=$(launchctl bootstrap "$domain" "$f" 2>&1); then ok=1; break; fi
        sleep 0.5
      done
      if [ -n "$ok" ]; then echo "$s: loaded ($l)"
      else echo "$s: launchctl bootstrap failed ($f): $err"; rc=1; fi ;;
    uninstall)
      launchctl bootout "$domain/$l" >/dev/null 2>&1 || true
      rm -f "$f"; echo "$s: removed ($l)" ;;
    status)
      if loaded "$s"; then echo "$s: loaded ($l)"; else echo "$s: not loaded ($l)"; rc=1; fi ;;
  esac
done
exit $rc
