#!/usr/bin/env bash
# relocate-transcripts — move the Guildery's session transcripts off the system
# partition, once (proposal 2026-10-03-d31). Copies omp's sessions dir (all of
# it the Guildery's) and Claude Code's guildery*/inklyne* project dirs to
# $GUILDERY_CACHE/transcripts (guildery.conf) with rsync -a, checks every file
# arrived identical (checksums), then replaces each original with a symlink to
# its copy: the paths bin/guildery, bin/converse and bin/lib/factory.py read do
# not change. The Director's other Claude projects stay where they are.
# Idempotent: a dir already relocated is skipped, an interrupted run resumes;
# run it again later to move the project dirs of newer worktrees.
#
# Refuses, exit 75, moving nothing, while an omp session or a Guildery Claude
# Code process (cwd in a guildery/inklyne dir: the Discord responder too) runs:
# a session writing during a move across partitions would lose the end of its
# transcript. So it never runs from a Guildery session: pause the tick, stop the
# responder, run it from a plain shell. Exit 0 done, 1 error, 75 busy.
set -euo pipefail
shopt -s nullglob
. "$(dirname "$(readlink -f "$0")")/../guildery.conf"
OMP_DIR=${PI_CODING_AGENT_DIR:-$HOME/.omp/agent}
CLAUDE_DIR=${CLAUDE_CONFIG_DIR:-$HOME/.claude}
DEST="$GUILDERY_CACHE/transcripts"

ours() { case $1 in *-guildery*|*-inklyne*) return 0 ;; esac; return 1; }   # a Claude project slug

# The processes that forbid the move, one per line: every omp agent (not its
# __omp_* helpers, which write no transcript), every Claude Code process whose
# cwd maps to one of our project slugs (unreadable cwd: counted, to be safe).
busy() {
  local pid a0 a1 rest cwd
  ps -eo pid=,args= | while read -r pid a0 a1 rest; do
    if [ "${a0##*/}" = omp ] || [ "${a1##*/}" = omp ]; then
      [[ " $a0 $a1 $rest " == *" __omp_"* ]] || echo "$pid omp $a1 ${rest:0:60}"
    elif [ "${a0##*/}" = claude ] || [ "${a1##*/}" = claude ]; then
      cwd=$(readlink "/proc/$pid/cwd" 2>/dev/null || true)
      if [ -z "$cwd" ] || ours "${cwd//[\/.]/-}"; then echo "$pid claude (cwd ${cwd:-unknown})"; fi
    fi
  done
}
refuse_if_busy() {
  local b; b=$(busy)
  [ -z "$b" ] && return 0
  printf 'relocate-transcripts: sessions running, nothing %s:\n%s\n' "$1" "$b" >&2
  printf 'Pause the tick, stop guildery-responder, wait for the sessions to end, run it again.\n' >&2
  exit 75
}
die() { echo "relocate-transcripts: $*" >&2; exit 1; }

[ -d "$GUILDERY_CACHE" ] && [ -w "$GUILDERY_CACHE" ] \
  || die "$GUILDERY_CACHE missing or not writable (FastData mounted?): nothing moved"
command -v rsync >/dev/null || die "rsync not found: nothing moved"
refuse_if_busy moved

# Source → copy pairs, and what each pair needs.
src=() dst=()
add() { src+=("$1") dst+=("$2"); }
add "$OMP_DIR/sessions" "$DEST/omp-sessions"
for d in "$CLAUDE_DIR"/projects/*/; do
  d=${d%/}
  ours "${d##*/}" && add "$d" "$DEST/claude-projects/${d##*/}"
done

todo=() done_=() problems=0
for i in "${!src[@]}"; do
  s=${src[$i]} t=${dst[$i]}
  if [ -L "$s" ]; then
    if [ "$(readlink -f "$s")" = "$(readlink -f "$t" 2>/dev/null)" ]; then
      echo "already relocated: $s"; done_+=("$i")
    else
      echo "skipped: $s is a symlink to $(readlink "$s"), not to $t" >&2; problems=1
    fi
  elif [ -d "$s" ]; then
    mkdir -p "$t"
    rsync -a "$s/" "$t/"
    todo+=("$i")
  fi
done

# A session may have started during the copy: check again before touching any
# original. The copies stay; the next run only sends what changed.
[ ${#todo[@]} -eq 0 ] || refuse_if_busy replaced

for i in "${todo[@]}"; do
  s=${src[$i]} t=${dst[$i]}
  rsync -a "$s/" "$t/"
  diff=$(rsync -anc --itemize-changes "$s/" "$t/")
  [ -z "$diff" ] || die "copy of $s differs from it, original kept:"$'\n'"$diff"
  old="$s.relocating.$$"
  mv "$s" "$old"
  ln -s "$t" "$s"
  if [ "$(readlink -f "$s")" = "$(readlink -f "$t")" ] && [ -z "$(rsync -anc --itemize-changes "$old/" "$s/")" ]; then
    rm -rf "$old"
    echo "relocated: $s -> $t"; done_+=("$i")
  else
    rm -f "$s"; mv "$old" "$s"
    die "the symlink $s does not show the copy, original restored"
  fi
done

if [ ${#done_[@]} -gt 0 ]; then
  echo
  echo "Rollback (FastData lost, or to undo): for each dir, remove the link and copy the dir back:"
  for i in "${done_[@]}"; do
    printf '  rm %q && rsync -a %q %q\n' "${src[$i]}" "${dst[$i]}/" "${src[$i]}/"
  done
fi
exit $problems
