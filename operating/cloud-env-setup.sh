#!/bin/bash
# cloud-env-setup.sh — the setup script of the cloud environment the Guildery's
# builders run in (proposal 2026-10-22-d3; bin/build with operating/workers.json
# build.where = cloud). It runs as root in each new VM (Ubuntu 24.04), after
# inklyne is cloned and before Claude Code starts; Anthropic caches the result
# when it ends within ~5 min (3 min measured for the same steps, improve-2026-10-20-d1,
# departments/ops/cloud-make-ci-trial.md). Each step logs to
# /var/log/inklyne-setup.log; a missing tool exits 1, so a broken environment
# fails loudly instead of handing a builder a VM without its tools.
#
# What the Director does once, before `build.where` is `cloud`:
#   1. The Claude GitHub app on jcbianic/inklyne (github.com/apps/claude): the
#      cloud clones the branch and pushes through it. Already installed on
#      2026-10-19 (departments/ops/cloud-sessions-study.md § 1): check it is.
#   2. On claude.ai/code, a new environment (« Add environment »), e.g.
#      `inklyne-build`:
#      - network: Trusted, plus the hosts cdn.playwright.dev,
#        playwright.download.prss.microsoft.com and playwright.azureedge.net
#        (Trusted alone fails the browser download);
#      - environment variables:
#          BASH_DEFAULT_TIMEOUT_MS=600000
#          BASH_MAX_TIMEOUT_MS=3600000
#        (a command is otherwise moved to the background after 2 min, at most
#        10; ci-fast takes ~9 min there, make ci ~46);
#      - setup script: this file, pasted whole.
#      Not the trial's `inklyne-ci` / `inklyne-ci-full`: they refuse every push.
#   3. In a terminal on this machine, `claude`, then `/remote-env` and pick that
#      environment: it is the default of every `claude --cloud` from here (user
#      settings, remote.defaultEnvironmentId).
set -u
LOG=/var/log/inklyne-setup.log
exec > >(tee -a "$LOG") 2>&1
log() { echo "[inklyne setup $(date -u +%H:%M:%SZ)] $*"; }
die() { log "FATAL: $*"; exit 1; }
log "start"

# Node tools ignore the system CA store unless told (yarn failed silently without it, trial d8).
CA=/etc/ssl/certs/ca-certificates.crt
[ -f "$CA" ] && export NODE_EXTRA_CA_CERTS="${NODE_EXTRA_CA_CERTS:-$CA}" SSL_CERT_FILE="${SSL_CERT_FILE:-$CA}"
export UV_NATIVE_TLS=1

# Node 24 (inklyne's .nvmrc; the image has 20 to 22, 22 on PATH as /opt/node22/bin).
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
for d in /home/user/inklyne "$PWD/inklyne" "$PWD"; do
  [ -f "$d/frontend/yarn.lock" ] && [ -f "$d/backend/uv.lock" ] && { REPO=$d; break; }
done
[ -n "$REPO" ] || die "inklyne checkout not found (looked in /home/user/inklyne, \$PWD)"
log "repo $REPO at $(git -C "$REPO" rev-parse HEAD)"
(cd "$REPO/backend" && uv sync --locked) || die "uv sync --locked failed"
(cd "$REPO/frontend" && yarn install --frozen-lockfile --non-interactive) || die "yarn install --frozen-lockfile failed"

# Playwright's Chromium at the lockfile's version. inklyne's scripts prefer an
# image browser at /opt/pw-browsers over the lockfile's: set it aside.
if [ -e /opt/pw-browsers ]; then
  rm -rf /opt/pw-browsers-image && mv /opt/pw-browsers /opt/pw-browsers-image
fi
(cd "$REPO/frontend" && yarn -s playwright install --with-deps chromium) \
  || (cd "$REPO/frontend" && yarn -s playwright install chromium) \
  || die "playwright install chromium failed"
log "playwright $(cd "$REPO/frontend" && node -p "require('./node_modules/@playwright/test/package.json').version")"

# At each session start: dockerd, then inklyne's compose Postgres (:5334); the
# system cluster when Docker won't start. The cache keeps files, not processes.
cat > /usr/local/bin/inklyne-db-up <<'EOF'
#!/bin/bash
exec >>/tmp/inklyne-db-up.log 2>&1
echo "== $(date -Is) inklyne-db-up (project ${CLAUDE_PROJECT_DIR:-?})"
docker info >/dev/null 2>&1 || (dockerd >/var/log/dockerd.log 2>&1 &)
for _ in $(seq 30); do docker info >/dev/null 2>&1 && break; sleep 1; done
if docker info >/dev/null 2>&1 && [ -f "${CLAUDE_PROJECT_DIR:-.}/docker-compose.dev.yml" ]; then
  cd "$CLAUDE_PROJECT_DIR" && docker compose -f docker-compose.dev.yml up -d && echo "compose PG 17 up on :5334"
else
  service postgresql start && echo "system PG 16 started"
fi
exit 0
EOF
chmod 755 /usr/local/bin/inklyne-db-up

# Claude Code's user settings in the VM: the hook above, and the command
# timeouts again (the environment variables of step 2 are the ones that count).
mkdir -p ~/.claude
cat > ~/.claude/settings.json <<'EOF'
{"env": {"BASH_DEFAULT_TIMEOUT_MS": "600000", "BASH_MAX_TIMEOUT_MS": "3600000"},
 "hooks": {"SessionStart": [{"matcher": "startup|resume",
  "hooks": [{"type": "command", "command": "bash /usr/local/bin/inklyne-db-up", "timeout": 180}]}]}}
EOF
log "done"
exit 0
