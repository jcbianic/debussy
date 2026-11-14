#!/bin/sh
# Install the `debussy` command on macOS or Linux: uv if it is missing, then Debussy's CLI as a uv tool, at a published version.
#
#   gh auth status >/dev/null 2>&1 || gh auth login
#   curl -fsSL -H "Authorization: Bearer $(gh auth token)" https://raw.githubusercontent.com/jcbianic/debussy/main/install.sh | sh
#
# DEBUSSY_VERSION   the tag to install (default: the highest vX.Y.Z published)
# DEBUSSY_REPO      the repository to install from (default: https://github.com/jcbianic/debussy.git)
#
# Rerunning it installs again (an upgrade, or another version). The repository is private: git reaches it over HTTPS through the
# GitHub CLI's login, which the script hands to git (`gh auth setup-git`) when git cannot read it yet. git never asks for a password.
set -eu
export GIT_TERMINAL_PROMPT=0

REPO="${DEBUSSY_REPO:-https://github.com/jcbianic/debussy.git}"

say() { printf '%s\n' "$*"; }
fail() { printf 'debussy install: %s\n' "$*" >&2; exit 1; }
has() { command -v "$1" >/dev/null 2>&1; }

case "$(uname -s)" in
  Darwin | Linux) ;;
  *) fail "$(uname -s) is not supported: Debussy installs on macOS and Linux" ;;
esac

has git || fail "git is missing"

published() { git ls-remote --tags --refs "$REPO" 'v*' 2>/dev/null; }
if ! tags=$(published); then
  has gh && gh auth status >/dev/null 2>&1 ||
    fail "cannot read $REPO: log in to GitHub first (gh auth login), then run this again"
  gh auth setup-git
  tags=$(published) || fail "cannot read $REPO with this GitHub login: does it have read access?"
fi

if [ -n "${DEBUSSY_VERSION:-}" ]; then
  VERSION="$DEBUSSY_VERSION"
else
  VERSION=$(printf '%s\n' "$tags" | sed -n 's#.*refs/tags/v\([0-9]*\.[0-9]*\.[0-9]*\)$#\1#p' |
    sort -t. -k1,1n -k2,2n -k3,3n | tail -n 1)
  [ -n "$VERSION" ] || fail "no version vX.Y.Z is published in $REPO"
  VERSION="v$VERSION"
fi

if ! has uv; then
  say "uv is missing: installing it (https://docs.astral.sh/uv/)"
  has curl || fail "curl is missing, and uv needs it to install"
  curl -LsSf https://astral.sh/uv/install.sh | sh
  PATH="$HOME/.local/bin:$PATH"
  has uv || fail "uv was installed but is not on the PATH: open a new terminal and run this again"
fi

say "installing debussy $VERSION from $REPO"
uv tool install --force "git+$REPO@$VERSION#subdirectory=core/cli"

missing=""
has claude || missing="$missing claude (Claude Code)"
has node || missing="$missing node (22)"
has pnpm || missing="$missing pnpm (corepack enable)"
[ -z "$missing" ] || say "still to install before \`debussy start\`:$missing"

has debussy || say "debussy is not on the PATH yet: run \`uv tool update-shell\` and open a new terminal"
say "done: debussy $VERSION. Next: debussy init --name \"My instance\" --product owner/repo --folder my-instance"
