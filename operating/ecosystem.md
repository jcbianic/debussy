# Ecosystem survey — buy vs build

Surveyed the omp plugin ecosystem (official `anthropics/claude-plugins-official`,
310 plugins) + omp's first-party `@oh-my-pi/swarm-extension`, `python/robomp`,
`packages/stats`, `@marcfargas/pi-heartbeat`, and the extension API — to avoid
reinventing orchestration, scheduling, notifications, review, and budget.
Everything below is cross-platform (Bun / Docker / MCP / XDG) unless flagged
**mac-only** — matters because we deploy to a Linux box.

## Headline: first-party pieces replace nearly all of my hand-rolled plan

| Native omp package | Replaces | Notes |
|---|---|---|
| **`@oh-my-pi/swarm-extension`** ⭐core | the whole orchestrator + swarm + loop | YAML DAG of omp subagents (pipeline / parallel / sequential / any DAG). `omp-swarm file.yaml` runs **unattended, no timeout**, iteration after iteration. Agents = full omp subagents; they coordinate through **shared-workspace files** (= corp's plain-md memory). Per-agent model override = AIR routing. State in `.swarm_<name>/`. The "Diamond" pattern *is* our release model. |
| **`omp stats`** (`packages/stats`) | the budget/pacing ledger | `~/.omp/agent/sessions/` → SQLite, dashboard `:3847`, `--summary`/`--json`. Live: `corp` ≈$4.58. The D4 controller's data source, read by the governor agent. |
| **`discord`/`telegram` plugins** + `PI_NOTIFICATIONS` | the hand-rolled webhook | **Bidirectional**, access-controlled (`/discord:access`). Director receives pings and sends instructions. `fakechat` = tokenless localhost test harness. |
| **`@marcfargas/pi-heartbeat`** (optional) | a warm self-waking session | Non-blocking `timer`/`heartbeat` tools that wake the agent with context instead of `sleep`. Loads in omp via legacy-pi-compat, or replicate with native `ctx.setInterval` + `sendUserMessage({triggerTurn})`. Optional: swarm pipeline mode already loops without it. |
| **`robomp`** (optional, phase 2) | reactive issue→PR path | Dockerized webhook service (issue → `omp --mode rpc` → PR), operator dashboard `:6543`, PAT in HMAC sidecar. Complements the proactive swarm; skip for phase 1. |

Consequence: **we do not build an orchestrator.** swarm-extension is the swarm +
loop; `omp stats` is the ledger; a bridge plugin is the channel. We author only
the `release.yaml` DAG, a wave-0 governor agent (pace/health/gate), and our
templated review dashboard. See `operating/orchestration.md`.

## Plugins worth adopting, by department

Install id = `name@claude-plugins-official`. ⭐ = strong fit with inklyne's
actual stack (FastAPI · Nuxt · Render · Playwright · Reddit campaign · Notion).

- **Backlog / VCS (Product, Tech):** `github`⭐ (issues/PRs/review/search via MCP —
  our D3 backlog), `mergify`⭐ (merge queues + **stacked PRs** — matches our D2
  stacked-PR model), `commit-commands`, `gitkraken`.
- **Code review (QA, Tech):** `pr-review-toolkit`⭐ / `code-review`⭐ (multi-agent
  PR review, confidence scoring), `superpowers` (subagent-driven dev + built-in
  review + red/green TDD; inklyne already has `.superpowers/`), `feature-dev`.
  External services (need accounts): `coderabbit`, `greptile`, `qodo`.
- **Prod monitoring (DevOps, heartbeat health gate):** `logfire`⭐ (auto-instruments
  FastAPI/asyncpg/SQLAlchemy — inklyne backend), `sentry`+`sentry-cli`,
  `grafana-mcp`, `incident-io` / `rootly` / `pagerduty`.
- **Deploy (DevOps):** `render`⭐ (deploy/debug/monitor + **render.yaml validation
  hook** — inklyne ships `render.yaml`), `railway`.
- **Test / screenshots (QA, dashboard captures):** `playwright`⭐ (E2E +
  screenshots — inklyne already uses it), `chrome-devtools-mcp`, `browser-use`,
  `codspeed` (perf).
- **Product analytics (Product — north-star habit metric):** `posthog`⭐
  (retention/funnels for 2nd/3rd-session activation), `amplitude`,
  `pendo-analytics`.
- **Marketing:** `postiz`⭐ (social scheduling incl. Reddit — the
  `inklyne-reddit-campaign` repo), `resend` (email), `notion` (already mounted
  as MCP here).
- **Design:** `figma` (tokens, design→code).
- **Security (security-reviewer):** `semgrep`, `sonarqube`, `security-guidance`,
  `aikido`.
- **Docs:** `mintlify`.
- **Autonomous-loop primitives:** `ralph-loop` (self-referential iterate-to-done),
  `superpowers`.

## Other native omp pieces we can use
- **`collab-web`** (`my.omp.sh`) — browser guest UI to watch/steer a live session;
  a zero-build way for the Director to observe a work session mid-flight.
- **`browser-relay`** (`omp browser-relay`) — drive real Chrome; screenshots for
  the review dashboard.
- **`mnemopi`** — optional structured-memory backend (`memory.backend: mnemopi`).
  We keep plain-md as source of truth; mnemopi stays optional/secondary.

## The one real gap: time-based scheduling
No cron/scheduler plugin exists, and **robomp is webhook-driven (reactive), not
time-driven.** Our *proactive* cadence (SHAPE new issues from priorities,
heartbeat pacing, meeting-dashboard render) still needs a timer. Cross-platform
answer, **not launchd** (mac-only): a **cron sidecar container in robomp's Docker
Compose** firing `omp -p` prompts — travels to the Linux box unchanged. On a
bare Linux host without Docker, a `systemd` timer is the fallback.

## Caveats
- `session-report` / `receipts` read `~/.claude/projects` (Claude Code), **not**
  omp's `~/.omp` sessions → they won't see our runs. Use `omp stats` instead.
- Most vendor plugins are MCP servers needing accounts/OAuth/paid tiers — install
  only those mapping to inklyne's real stack (the ⭐ set).
- After install, `/reload-plugins` (skills/commands/MCP) or restart (tools/hooks).
- Mac-only: `imessage`, launchd. Everything in the ⭐ set is cross-platform.

## Recommended phased install
1. **Now (proactive manager + review):** `github`, `discord`, `omp stats`
   (present), `playwright`, `posthog`, one of `sentry`/`logfire`, one of
   `pr-review-toolkit`/`code-review`, `render`.
2. **Chassis eval (phase 2):** stand up `robomp` against `jcbianic/inklyne` with
   an allowlist + `corp:ready` label trigger; validate issue→PR on a throwaway
   issue before wiring it into the loop.
3. **As needed:** `mergify` (when stacked-PR volume justifies), `postiz`
   (marketing pushes), `figma`, security scanners.
