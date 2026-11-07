#!/bin/bash
# cloud-env-setup.sh — the setup script of the cloud environment the Guildery's
# builders run in (proposal 2026-10-22-d3; bin/build with operating/workers.json
# build.where = cloud). It runs as root in each new VM (Ubuntu 24.04), after
# the product repo is cloned and before Claude Code starts; Anthropic caches the result
# when it ends within ~5 min (3 min measured for the same steps, improve-2026-10-20-d1,
# departments/ops/cloud-make-ci-trial.md). Each step logs to
# /var/log/product-setup.log; a missing tool exits 1, so a broken environment
# fails loudly instead of handing a builder a VM without its tools.
# The same environment serves the Guildery's own improve-* when operating/workers.json
# improve_where = cloud (_improve_cloud.py): in a session on the Guildery's repository the product
# steps are skipped and the tools bin/test needs are checked instead (« guildery tools » below).
#
# What the Director does once, before `build.where` is `cloud`:
#   1. The Claude GitHub app on <product repo> (github.com/apps/claude): the
#      cloud clones the branch and pushes through it. Already installed on
#      2026-10-19 (departments/ops/cloud-sessions-study.md § 1): check it is.
#   2. On claude.ai/code, a new environment (« Add environment »), e.g.
#      `product-build`:
#      - network: Trusted, plus the hosts cdn.playwright.dev,
#        playwright.download.prss.microsoft.com and playwright.azureedge.net
#        (Trusted alone fails the browser download);
#      - environment variables:
#          BASH_DEFAULT_TIMEOUT_MS=600000
#          BASH_MAX_TIMEOUT_MS=3600000
#        (a command is otherwise moved to the background after 2 min, at most
#        10; ci-fast takes ~9 min there, make ci ~46);
#      - setup script: this file, pasted whole.
#      Not the trial's `product-ci` / `product-ci-full`: they refuse every push.
#      No secret in the environment's variables nor in this script: whoever
#      uses the environment reads both, and GitHub needs none (the proxy holds
#      the credentials).
#   3. In a terminal on this machine, `claude`, then `/remote-env` and pick that
#      environment: it is the default of every `claude --cloud` from here (user
#      settings, remote.defaultEnvironmentId).
set -u
LOG=/var/log/product-setup.log
exec > >(tee -a "$LOG") 2>&1
log() { echo "[product setup $(date -u +%H:%M:%SZ)] $*"; }
die() { log "FATAL: $*"; exit 1; }
log "start"

# >>> push guard
# The pushes of a cloud builder are held by a system-level pre-push hook, not by
# its prompt: the GitHub proxy lets any branch be updated (it refuses only tags
# and deletions), the repository has no branch protection, and Anthropic's Stop
# hook in every VM asks the agent to « commit and push » what is unpushed. The
# hook refuses main, release/* and auto/* (the Guildery and the Director own
# them) and lets every other branch through. It guards a mistaken push, no
# more: `git push --no-verify`, `-c core.hooksPath=` and the REST API (gh api)
# go around it; the builder's prompt forbids them, and only GitHub's own
# protection of main would hold against them. A repository's own (local)
# core.hooksPath would win over the system one: the clone is checked once its
# dependencies are in (below), and at each session start (product-db-up), which
# puts the guard back in the clone if something set another. Set system-wide,
# checked here, and run against sample refs before the script goes on (a
# broken guard fails the setup, so no environment is cached without it).
GUARD_DIR=${GUARD_DIR:-/etc/git-guildery}
mkdir -p "$GUARD_DIR" || die "cannot create $GUARD_DIR"
cat > "$GUARD_DIR/pre-push" <<'EOF'
#!/bin/sh
# git calls it as: pre-push <remote> <url>, and writes on stdin one line per
# ref pushed: <local ref> <local sha> <remote ref> <remote sha>.
while read -r local_ref local_sha remote_ref remote_sha; do
  case $remote_ref in
    refs/heads/main|refs/heads/release/*|refs/heads/auto/*)
      echo "push refused: $remote_ref belongs to the Guildery and the Director. A builder pushes its own branch only." >&2
      exit 1 ;;
  esac
done
exit 0
EOF
chmod 755 "$GUARD_DIR/pre-push"
git config --system core.hooksPath "$GUARD_DIR"
[ "$(git config --system --get core.hooksPath)" = "$GUARD_DIR" ] || die "pre-push guard not set (core.hooksPath)"
push_through() { printf 'refs/heads/work 1111111111111111111111111111111111111111 %s 0000000000000000000000000000000000000000\n' "$1" | "$GUARD_DIR/pre-push" origin url >/dev/null 2>&1; }
for ref in refs/heads/main refs/heads/release/1.4.5 refs/heads/auto/2026-10-26; do
  ! push_through "$ref" || die "pre-push guard lets $ref through"
done
for ref in refs/heads/7-fix-thing refs/heads/deps/2026-10 refs/heads/mainline refs/heads/releases/x; do
  push_through "$ref" || die "pre-push guard refuses $ref"
done
log "pre-push guard in place ($GUARD_DIR): main, release/*, auto/* refused"
# <<< push guard

# Node tools ignore the system CA store unless told (yarn failed silently without it, trial d8).
CA=/etc/ssl/certs/ca-certificates.crt
[ -f "$CA" ] && export NODE_EXTRA_CA_CERTS="${NODE_EXTRA_CA_CERTS:-$CA}" SSL_CERT_FILE="${SSL_CERT_FILE:-$CA}"
export UV_NATIVE_TLS=1

# Node 24 (the product's .nvmrc; the image has 20 to 22, 22 on PATH as /opt/node22/bin).
V=v24.22.0
if [ ! -x /opt/node24/bin/node ]; then
  curl -fsSL "https://nodejs.org/dist/$V/node-$V-linux-x64.tar.xz" | tar -xJ -C /opt \
    && mv "/opt/node-$V-linux-x64" /opt/node24 || die "node 24 download failed"
fi
if [ -d /opt/node22 ] && [ ! -L /opt/node22 ]; then mv /opt/node22 /opt/node22-orig; fi
ln -sfn /opt/node24 /opt/node22
export PATH="/opt/node24/bin:$PATH"
log "node $(node --version)"

# yarn 1.22.21 (frontend/package.json packageManager), checked; the registry tarball as fallback.
if ! yarn --version 2>/dev/null | grep -qx 1.22.21; then
  npm install -g yarn@1.22.21 || log "npm install -g yarn failed, trying the tarball"
fi
if ! yarn --version 2>/dev/null | grep -qx 1.22.21; then
  mkdir -p /opt/yarn && curl -fsSL https://registry.npmjs.org/yarn/-/yarn-1.22.21.tgz \
    | tar -xz -C /opt/yarn --strip-components=1 && ln -sfn /opt/yarn/bin/yarn /opt/node24/bin/yarn
fi
yarn --version 2>/dev/null | grep -qx 1.22.21 || die "yarn 1.22.21 not available"
log "yarn $(yarn --version)"

# Python 3.14 (backend requires-python) in uv's store.
uv python install 3.14 || die "uv python install 3.14 failed"

# The CI's Postgres image (docker-compose.dev.yml, :5334), pulled into the cache.
if ! docker info >/dev/null 2>&1; then (dockerd >/var/log/dockerd.log 2>&1 &); fi
for _ in $(seq 30); do docker info >/dev/null 2>&1 && break; sleep 1; done
docker pull postgres:17-alpine || die "docker pull postgres:17-alpine failed"

# The repository's dependencies, so a builder starts with them in place.
REPO=""
for d in /home/user/* "$PWD"/* "$PWD"; do
  [ -f "$d/frontend/yarn.lock" ] && [ -f "$d/backend/uv.lock" ] && { REPO=$d; break; }
done
# No product checkout: the clone is the Guildery's own (an improve-*, operating/workers.json improve_where = cloud), which
# has nothing of the product to install. Neither: fail loudly, as before.
if [ -z "$REPO" ]; then
  GUILDERY=""
  for d in /home/user/guildery "$PWD"; do
    [ -x "$d/bin/test" ] && [ -f "$d/guildery.conf" ] && { GUILDERY=$d; break; }
  done
  [ -n "$GUILDERY" ] || die "neither a product checkout nor the Guildery's found (looked in /home/user/*, /home/user/guildery, \$PWD)"
  log "guildery $GUILDERY at $(git -C "$GUILDERY" rev-parse HEAD): no product dependency to install"
else
  log "repo $REPO at $(git -C "$REPO" rev-parse HEAD)"
  (cd "$REPO/backend" && uv sync --locked) || die "uv sync --locked failed"
  (cd "$REPO/frontend" && yarn install --frozen-lockfile --non-interactive) || die "yarn install --frozen-lockfile failed"
  [ "$(git -C "$REPO" config --get core.hooksPath)" = "$GUARD_DIR" ] ||
    die "the clone's core.hooksPath is $(git -C "$REPO" config --show-origin --get core.hooksPath), not the push guard"

  # Playwright's Chromium at the lockfile's version. The product's scripts prefer an
  # image browser at /opt/pw-browsers over the lockfile's: set it aside.
  if [ -e /opt/pw-browsers ]; then
    rm -rf /opt/pw-browsers-image && mv /opt/pw-browsers /opt/pw-browsers-image
  fi
  (cd "$REPO/frontend" && yarn -s playwright install --with-deps chromium) \
    || (cd "$REPO/frontend" && yarn -s playwright install chromium) \
    || die "playwright install chromium failed"
  log "playwright $(cd "$REPO/frontend" && node -p "require('./node_modules/@playwright/test/package.json').version")"
fi

# What the Guildery's own tests need (bin/test, an improve-* in the cloud): bash >= 5, a Python >= 3.12 (uv's 3.14 above),
# node (the .mjs tests) and jq. Checked here whichever repository the session is for: a VM without them fails now, loudly.
[ "${BASH_VERSINFO[0]}" -ge 5 ] || die "bash >= 5 required by bin/test, this is $BASH_VERSION"
command -v jq >/dev/null 2>&1 || apt-get install -y -qq jq >/dev/null 2>&1 || die "jq not available (bin/land and the tests use it)"
command -v node >/dev/null 2>&1 || die "node not available (the Guildery's .mjs tests)"
py=$(uv python find 3.14 2>/dev/null || command -v python3) && "$py" -c 'import sys; sys.exit(sys.version_info[:2] < (3, 12))' || die "no Python >= 3.12 for bin/test"
log "guildery tools ok: bash $BASH_VERSION, $(jq --version), node $(node --version), $("$py" -V 2>&1)"

# At each session start: dockerd, then the product's compose Postgres (:5334); the
# system cluster when Docker won't start. The cache keeps files, not processes.
cat > /usr/local/bin/product-db-up <<'EOF'
#!/bin/bash
exec >>/tmp/product-db-up.log 2>&1
echo "== $(date -Is) product-db-up (project ${CLAUDE_PROJECT_DIR:-?})"
# The push guard of the setup script, the one git uses in this clone.
if [ -n "${CLAUDE_PROJECT_DIR:-}" ] && [ "$(git -C "$CLAUDE_PROJECT_DIR" config --get core.hooksPath)" != /etc/git-guildery ]; then
  git -C "$CLAUDE_PROJECT_DIR" config --local core.hooksPath /etc/git-guildery && echo "push guard put back in the clone (core.hooksPath)"
fi
docker info >/dev/null 2>&1 || (dockerd >/var/log/dockerd.log 2>&1 &)
for _ in $(seq 30); do docker info >/dev/null 2>&1 && break; sleep 1; done
if docker info >/dev/null 2>&1 && [ -f "${CLAUDE_PROJECT_DIR:-.}/docker-compose.dev.yml" ]; then
  cd "$CLAUDE_PROJECT_DIR" && docker compose -f docker-compose.dev.yml up -d && echo "compose PG 17 up on :5334"
else
  service postgresql start && echo "system PG 16 started"
fi
exit 0
EOF
chmod 755 /usr/local/bin/product-db-up

# Claude Code's user settings in the VM: the hook above, and the command
# timeouts again (the environment variables of step 2 are the ones that count).
mkdir -p ~/.claude
cat > ~/.claude/settings.json <<'EOF'
{"env": {"BASH_DEFAULT_TIMEOUT_MS": "600000", "BASH_MAX_TIMEOUT_MS": "3600000"},
 "hooks": {"SessionStart": [{"matcher": "startup|resume",
  "hooks": [{"type": "command", "command": "bash /usr/local/bin/product-db-up", "timeout": 180}]}]}}
EOF
log "done"
exit 0
