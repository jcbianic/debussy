#!/usr/bin/env bash
# doctor — what the engine needs on this machine, checked; nothing is changed
# (but the quota cache bin/usage check may refresh).
#   bin/doctor
# One line per need: `ok` or `missing`, with the command that brings it (brew
# on macOS: GNU date, stat, find and sed, nproc, flock, bash 5 come from
# Homebrew there, ahead of the system's in PATH; lsof reads the Usine's omp
# sessions where there is no /proc). The tools are the ones found in PATH, as
# the scripts (#!/usr/bin/env bash) find them. Last, the quota: bin/usage check
# reads it (exit 0 to 3, not 4 « unknown »), with its token from Claude Code's
# credentials file or, none (macOS), the Keychain.
# Exit: 0 nothing missing; 1 something is.
# Plain bash 3.2 (macOS's /bin/bash), so it runs where bash 5 is the missing one.
set -u
missing=0
case $0 in */*) here=${0%/*} ;; *) here=. ;; esac   # no dirname: PATH may lack coreutils
gnubin='brew install coreutils, then put "$(brew --prefix)/opt/coreutils/libexec/gnubin" first in PATH'

check() { # name hint command… → its line; counts a failure
  local name=$1 hint=$2; shift 2
  if "$@" >/dev/null 2>&1; then printf 'ok       %s\n' "$name"
  else printf 'missing  %s: %s\n' "$name" "$hint"; missing=$((missing + 1)); fi
}
has() { command -v "$1"; }
bash5() { [ "$(bash -c 'echo "${BASH_VERSINFO[0]}"' 2>/dev/null)" -ge 5 ] 2>/dev/null; }
gnu_date() { [ "$(date -d @0 +%s 2>/dev/null)" = 0 ]; }
gnu_stat() { case $(stat -c %Y . 2>/dev/null) in ''|*[!0-9]*) return 1 ;; esac; }
python312() { python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))'; }
detach() { has setsid || has perl; }
gnu_find() { case $(find --version 2>/dev/null) in *GNU*) ;; *) return 1 ;; esac; }
gnu_sed() { case $(sed --version 2>/dev/null) in *GNU*) ;; *) return 1 ;; esac; }
quota() { "$here/usage" check; case $? in 0|1|2|3) ;; *) return 1 ;; esac; }

check "bash >= 5" 'brew install bash, then put "$(brew --prefix)/bin" first in PATH' bash5
check "GNU date (date -d)" "$gnubin" gnu_date
check "GNU stat (stat -c)" "$gnubin" gnu_stat
check "GNU find (find -printf)" 'brew install findutils, then put "$(brew --prefix)/opt/findutils/libexec/gnubin" first in PATH' gnu_find
check "GNU sed (sed -i)" 'brew install gnu-sed, then put "$(brew --prefix)/opt/gnu-sed/libexec/gnubin" first in PATH' gnu_sed
check nproc "$gnubin" has nproc
check flock "brew install flock" has flock
check jq "brew install jq" has jq
check git "brew install git" has git
if has gh >/dev/null; then check "gh (logged in)" "gh auth login" gh auth status
else check gh "brew install gh, then gh auth login" has gh; fi
check "python3 >= 3.12" "brew install python@3.12" python312
check node "brew install node" has node
check omp "curl -fsSL https://raw.githubusercontent.com/can1357/oh-my-pi/main/scripts/install.sh | sh" has omp
check "setsid or perl" "brew install perl" detach
[ -d /proc ] || check "lsof (no /proc)" "lsof ships with macOS in /usr/sbin: put it in PATH" has lsof

creds=${CLAUDE_CREDENTIALS:-$HOME/.claude/.credentials.json}
if [ -e "$creds" ]; then src="credentials file $creds"
elif has security >/dev/null; then src="Keychain, Claude Code-credentials"
else src="neither $creds nor a Keychain"; fi
check "quota readable ($src)" "bin/usage check says unknown: log Claude Code in (claude, then /login), then bin/usage refresh" quota

[ "$missing" -eq 0 ] || { printf '%d missing\n' "$missing"; exit 1; }
