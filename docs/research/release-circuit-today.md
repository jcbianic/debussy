# Release circuit today: branches, lots, verify and landing

Research for jcbianic/guildery#96 (map #95, "Lane master"). Facts only, no design. Read on `main` at ed51573, 2026-11-07. Paths are relative to the repo root; `file:N` is a line of that file on that commit.

## 1. Three delivery paths exist, and `bin/land` is only one of them

| Path | Repo | Branch | Who merges into the trunk |
|---|---|---|---|
| Guildery self-change | guildery | `<slug>` worktree branch, squashed to `land/<slug>-<sha7>` | `bin/land` (PR squash-merged on GitHub), AGENTS.md "Procedure" 3 |
| Product release | inklyne | `release/<id>`, feature PRs squash-merged into it, then `release/<id>` into `main` | the Director (`instance/guildery/norms/L5-quality.md:84-91`, `instance/guildery/constitution.md:24-25`, `docs/adr/0001-founding-decisions.md:23-28`) |
| Product auto lot | inklyne | `auto/<YYYY-MM-DD>[-<n>]`, then into `main` | the Director (`L5-quality.md:223-243` "5. Into main") |
| Product deps lot | inklyne | `deps/<YYYY-MM>` | the Director (`L5-quality.md:249-273`) |

`bin/land` never touches the product repo. AGENTS.md: "The product repo (inklyne) has its own flow (`instance/guildery/norms/L5-quality.md`)". `bin/land` is `bin/land:3` -> `core/src/guildery/service/land.py` (steps listed at `land.py:1-30`).

## 2. `release/<id>`

- Name: `release/<x.y.z>` or a provisional `release/<nature>-<word>` (nature = patch|mineure|majeure), `core/src/guildery/domain/release_model.py:24` (`PROVISIONAL`), `:70-74` (`release_of_branch`: a version or provisional name only, not a lot, not a topic). The number is given at Livraison via `bin/release-rename --number` (`docs/operating/runtime.md:553-558`).
- Cut: "Nouvelle release" cuts `release/<name>` from `main` on GitHub, opens the milestone, records the direction in `instance/guildery/operating/release-priorities.json`, opens the Cadrage to Product (`docs/operating/runtime.md:567-576`). `bin/build` also cuts a missing release branch from `main` (`docs/operating/runtime.md:25`).
- Current default: `RELEASE_BRANCH="release/1.3.10"` (`guildery.conf:29`, `instance/guildery/instance.conf:10`); it is only `bin/build`'s default base, `bin/sweep`/`bin/stack` cover every open `release/*` (`guildery.conf:27-29`). `DELIVERY_BASE` (empty = off) skips the release train: base taken as is, no grill gate, branch never created or pushed (`guildery.conf:30-38`).
- Product cards (orchestrated): the Inklyne context declares `branches.pr_target: release/1.3.10`, `tag: g2`, `merge: manual` (`instance/guildery/contexts/inklyne.json:7-14`). A card works in `$INKLYNE_DIR/.worktrees/<card>-g2-<slug>`, branch cut from `origin/<pr_target>`; after the Director validates, the engine pushes the branch once (never forced) and opens a DRAFT PR to `pr_target`, recorded in `runtime/cards/<id>.pr.json`; the engine never merges (`core/src/guildery/service/_tick_cards.py:28-34`, `:478-512`; branch shape `<card>-<tag>-<slug>`, no slash, `:88`, `:490`). The card session's own `git push`/`gh pr merge` are denied (`_tick_cards.py:91`). The same context file says "release/* is never cut nor pushed" by the card (`inklyne.json:2`).
- Merge of a feature PR into `release/<x.y.z>`: `bin/release-merge <pr>` (squash), only when all hold: base is `release/*` (`RM.release_of_branch`), PR open, not draft, not CONFLICTING, green `make ci-fast` on the head in the verify queue, the Director's latest `approve` with no later hold/changes and no `Note :` line, Security's latest verdict not `blocker` (`core/bin/release-merge:1-31`; `core/src/guildery/domain/pr_merge.py:106-128`). Exit 0/1/2; events `release.merge.ok|refused`.
- Release gates before shipping (Director 2026-10-02/04), `L5-quality.md:93-139`: (1) grill answered, enforced by `bin/build` through `bin/grill gate <x.y.z>`; (2) release review (`bin/release-review`); (3) mise au carre (`bin/straighten`: rebased on `main`, milestone issues each with `dept:*` and `type:*` and a merged PR, PR to `main` with `Closes #N`, live stack on head) then the final `make ci` via `bin/verify release <x.y.z>`; at most 3 red rounds, then the Director; (4) release notes FR+EN by Marketing, validated by Product. Merge into `main` stays the Director's.
- Step order as data: `core/etc/pipeline.json` `release_steps` = grill, release-review, sync, straighten, release-watch, postmortem; `gates` = merged, packages, published, live. The tick runs `bin/<id> scan` in that order (`core/src/guildery/service/_tick_release.py:1-23`).
- Sync with main: the tick writes `bridge/straighten/<v>.request` with first line `sync` once per head of `main` for each open `origin/release/<v>` that does not contain `origin/main` (unless merged, archived, busy or paused) (`_tick_release.py:100-146`). Git flow: never merge to update a branch, always rebase and `--force-with-lease`; feature PRs are squash-merged; release and lot are squash-merged into `main` (`L5-quality.md:84-91`).
- Protected paths never auto-merge, even onto `release/<id>`: auth, billing, migrations, infra, AI prompts (`L5-quality.md:140`; regex `pr_merge.py:22`). One bounded exception: Alembic re-parent only through `bin/lib/release_sync.py reparent` (`L5-quality.md:143-161`).
- Size caps per PR: 200 app lines, 400 total, 15 files (`L5-quality.md:13-21`; `guildery.conf:317-319`).
- Live stack: one per open `release/*` (`docs/operating/runtime.md:316-`, `bin/stack`).

## 3. `auto/<lot>` (auto lots)

- Branch `auto/<YYYY-MM-DD>[-<n>]` (date = next quota reset), cut from `main` by `bin/build --release auto/<date> --routine <objective id>`; no grill gate; issue label `auto`, PR onto the lot, no milestone (`L5-quality.md:163-196`, `core/bin/auto-merge:1-31`; `AUTO_BASE` at `pr_merge.py:18`).
- When work starts: tick mails the governor `from: auto` on quota projection (`AUTO_MIN_LOST_PCT=10`, `AUTO_MIN_BEHIND_PCT=3`, `AUTO_MAX=1`, `AUTO_MODE=idle`), `guildery.conf:140-186`.
- Merge into the lot: only `bin/auto-merge <pr>` (squash). Rules: base is an auto lot; open, not draft; every diff file (rename old path included) under `AUTO_PATHS` (`guildery.conf:224`) or the objective's `paths` in `core/etc/routines.json`; no protected path; within size caps; green ci-fast on head; latest Guildery review newer than last commit, `ready for Director`, zero blocker (`pr_merge.py:54-103`).
- Closing: at `AUTO_LOT_MAX_PRS=40` merged PRs (tick) or by the Director (Livraison tab, `/api/lots/close`): marker `runtime/auto-lots/auto-<lot>.closed` `{by: seuil|director}`; PRs in flight still land there; next lot is `-2`, `-3`... Directed lots: marker `runtime/auto-lots/auto-<date>-<n>.json` (`L5-quality.md:202-221`; `guildery.conf:171-179`).
- Into `main`: once a closed lot has no open PR (or at the date), the governor rebases it and opens one PR `auto/<lot>` -> `main`; the Director merges or not. Requires a green full `make ci` on the exact head: `_lot_ci_check` (`core/src/guildery/service/_release_ship.py:179`, used by `_lot_ship_view` `:209-237`) and `bin/verify auto-scan` (`L5-quality.md:236-243`; `docs/operating/verify-queue.md:294-325`).
- Sync: an auto lot with an open PR to `main` labelled `auto` follows `main` the same way, key `auto-<lot>` (`_tick_release.py:147-164`).
- Deps lots (`deps/<YYYY-MM>`) are the same shape: one PR to `main` labelled `deps`, `bin/verify deps <YYYY-MM>`, never `bin/auto-merge` (`L5-quality.md:249-273`; `docs/operating/verify-queue.md:270-292`).
- A lot is a "lot" kind in the console (`LOT_KINDS = ("auto","deps")`, `_release_common.py:60`); lexicon: "lot = les branches `auto/<date>`" (`docs/operating/lexicon.md:33`).

## 4. Verification queue

Doc: `docs/operating/verify-queue.md`; code `core/src/guildery/service/verification.py`, `_verify_*.py`, `core/src/guildery/domain/verification.py`.

- One slot, one worker (`runtime/verify/slot.lock`), requests as files in `runtime/verify/queue/`, results in `runtime/verify/results/<id>.json` (`verify-queue.md:21-35`). Local only, no remote CI (`L5-quality.md:30-51`).
- Modes: `fast` = `make ci-fast` per PR (`bin/verify request <pr> --wait`; a commit already green is answered from the ledger; `--repeat N`). `full` = `make ci`, only via `bin/verify release <x.y.z>`, `bin/verify deps <YYYY-MM>`, `bin/verify auto <date>[-n]`; `request --mode full` refused (`verify-queue.md:52-54`).
- Priority: release full, then deps, then auto, then ci-fast, FIFO inside (`verify_queue.priority()`, `verify-queue.md:286-288`).
- `bin/verify release <x.y.z>`: refused (exit 2) while a PR is open onto `release/<x.y.z>`; queue-owned worktree `<checkout>/.claude/worktrees/release-<x.y.z>`; green commits `docs/architecture/metrics-history.md` alone to `release/<x.y.z>` (never `main`); red/error produce no commit; error = timeout, no ledger, disk under 8 GiB (`verify-queue.md:159-190`). `bin/verify auto` uses a detached worktree `auto-full-<date>`, green commits nothing, sha/finished_at go in the PR body (`:294-310`).
- `make ci-fast` is "the only PR gate"; the stacked-PR exception (base = head of an open non-`auto/*` PR) skips ci-fast for review, still required at merge (`L5-quality.md:30-38`; `verify-queue.md:46-51`).
- Disk floor: `MIN_FREE_GIB=8` (`guildery.conf:190`).

## 5. Switches: `RELEASE_OFF`, `NO_VERIFY` (and neighbours)

- `operating/NO_VERIFY` (flag file, "Repetitions a l'arret"): the worker reads it before each dequeue; the run in the slot finishes; no new request taken; `kick_worker` starts none; `request` still queues and `--wait` still waits; `bin/testrun` is not concerned (`verify-queue.md:326-345`; `core/src/guildery/service/_verify_worker.py:254-268`; `verification.py:97`). Also disables queue-depth counting in `machine_saturation` (`guildery.conf:592-`). Console switch `verify` (`core/src/guildery/domain/switches.py:23-28`).
- `operating/RELEASE_OFF/<version>` (one flag file per release or lot; name `auto-<date>` / `deps-<month>` for lots; first line = motive):
  - set/unset by `line_set` (`core/src/guildery/service/_release_lines.py:41-65`), line id `release:<version>`, only for an open release or lot (open set read from `runtime/console-gh.json`, `:34-38`);
  - spawn refused (exit 3, reason `RELEASE_OFF`) for any session scoped to that release/lot unless it is a thread (`core/src/guildery/service/sessions.py:362-369`; `auto/` and `deps/` branches map to `auto-`/`deps-` names);
  - tick release steps and sync skipped (`_tick_release.py:15`, `:116`, `:152`);
  - verify requests of that release/lot (release, `auto`, `deps` or a `base` of `release/<v>`) stay queued, not taken (`core/src/guildery/domain/verification.py:40-47`; `_verify_worker.py:92-98`);
  - conversations go on (`_release_lines.py:42-43`). Data dir `operating/RELEASE_OFF` is moved by `bin/data-move` (`core/src/guildery/service/data_move.py:19`) and listed in `core/etc/layers.json:10`.
- Other flags in `operating/`: `PAUSE`, `NO_BUILD`, `DISCORD_OFF`, `NO_IMPROVE`, `VOICE_OFF`, `REMOTE_HOLD` (`switches.py:23-28`, `layers.json:10`). `NO_IMPROVE` (AGENTS.md, 2026-10-08) stops all self-improvement of the Guildery, i.e. any landing of Guildery code; this checkout has no `operating/` folder.

## 6. Landing (`bin/land`, Guildery repo only)

From AGENTS.md "Procedure" and `core/src/guildery/service/land.py:1-30`:
- Branch in `.worktrees/<slug>`; `bin/land <slug>` takes `runtime/land.lock` (wait up to `LAND_LOCK_WAIT_S`=300), aligns `main` on `origin/main`, rebases (`--reapply-cherry-picks`), checks touched files, runs `bin/test --fast`, builds the console v2 if touched, squashes to ONE commit, pushes `land/<slug>-<sha7>`, opens a PR and squash-merges it on GitHub (3 retries), pulls `main` fast-forward in the home, restarts units (`guildery-gateway`, `guildery-console2`, `guildery-responder`) and checks they are active, removes worktree and branch.
- Exit codes: 0 landed; 1 refused before anything; 2 rebase conflict; 3 check/test/build failed; 4 home changes conflict; 5 service inactive -> revert PR. Events `land.ok` / `land.refused` in `memory/log/events/`.
- After landing, the landing joins `runtime/land-unverified.json`; the whole suite runs on `main`'s tip when `LAND_FULL_BATCH`=5 landings wait or the oldest waited `LAND_FULL_MAX_WAIT_S`=1200 s (`land.py:25-28`; tick side `core/src/guildery/service/_tick_land.py`).
- Orchestrated Guildery cards: a card closes `delivered` on a `land.ok` of `improve-<id>` (`_tick_cards.py:3-8`). Product cards are not landed: they leave as a draft PR (section 2).

## 7. Words already taken

- "Lane" today also names the card DAG roles: `core/src/guildery/domain/card_dag.py:31` (`LANES = ("director","orchestrator","po","architect","planner","implementer","reviewer","prover","land","other")`) and `:32` (`AGENT_LANES`). `docs/GLOSSARY.md` has no "lane" entry (grep empty).
- "Lane" is also a local variable in `sessions.py:365` meaning the release/lot name used for the `RELEASE_OFF` lookup (`lane = rel.replace("/","-")`, pattern `_LANE` at `:76`). The verify queue's own "lane" wording appears in `_verify_feed.py:120` ("the lane is not idle for a prefetch").
- GLOSSARY "Release" = a branch `release/x.y.z` of the product's repo with its own circuit (grill, review, straightening, gates); not a Core version (`docs/GLOSSARY.md:51-52`).

## 8. Facts a lane branch and its gates would meet

- Existing branch families all have a fixed name regex and are special-cased by the merge scripts: `release/*` (version or provisional), `auto/<date>[-n]`, `deps/<YYYY-MM>`, card branches `<card>-<tag>-<slug>`. `bin/release-merge` and `bin/auto-merge` each refuse any base outside their own family (`pr_merge.py:18-24`, `:62-63`, `:112-115`; `guildery.conf:36-38`). `RM.release_of_branch` rejects lots and topics (`release_model.py:70-74`).
- Card PRs currently target a single configured `pr_target` (`release/1.3.10`), opened as DRAFT by the engine; merging them into the release is manual or via `bin/release-merge` (needs Director approve).
- `RELEASE_OFF`, tick steps, sync, verify requests and Livraison all key on a "version" string that is a release name or `auto-<date>` / `deps-<month>` (`sessions.py:365-369`, `verification.py:40-47`, `_release_lines.py:34-38`).
- Verification: full `make ci` has exactly three request kinds (release, deps, auto), each with its own worktree and a result-key field; ci-fast is per PR. `NO_VERIFY` pauses the whole queue, not one release.
- Every path into `main` of the product repo is the Director's merge; the Guildery never merges to `main` (`constitution.md:24-25`; `docs/operating/orchestration.md:70-76`). `bin/land` merges to the Guildery's own `main` only, and only for Guildery changes, and is suspended by `NO_IMPROVE`.

## Not found / unverified

- No lane branch, `Lane master` role, or lane-specific code exists in this tree (grep of `core/`, `docs/`, `instance/` for "lane master" empty).
- Live operating state (`operating/`, `runtime/`, `bridge/`) is not in this checkout, so current flag values and open lots could not be read.
- `docs/research/` is a new folder: the repo has no existing research-notes convention.
