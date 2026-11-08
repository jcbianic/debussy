# Supervisor machinery: what a third supervisor kind costs

Research for jcbianic/guildery#97 (map: #95, the planned Lane master between Taskmaster `tm-*` and `boardmaster`). Facts only, no design.
Source tree: `origin/main` at `ed515734` (the `core/` layout). Paths are relative to the repo root; `domain/` and `service/` stand for
`core/src/guildery/domain/` and `core/src/guildery/service/`. Line numbers are those of that commit. The local `main` of the home checkout
(`e6d23d5`) still carries the pre-reorganisation layout and was not used.

Vocabulary in the code: a supervisor's **kind** is `tm` or `boardmaster` (`domain/supervise_caps.py:74`, `TM, BM = "tm", "boardmaster"`).
`dispatch-<board>` is a third *role prefix* but not a kind: it is only a member of a cost family (see 3.2) and an `is_supervisor` prefix.
"Lane" in `domain/card_dag.py:31` (`LANES = ("director", "orchestrator", "po", ...)`) is the card DAG's agent roles, unrelated.

## 1. The shape of the existing two kinds

| | task-master | Board Master |
|---|---|---|
| id | `tm-<board>-<n>`, many instances | the literal `boardmaster`, one |
| scope | up to `capacity` (5) cards per instance, by custody | the whole `self` board, no custody |
| registry | one file per instance, `runtime/supervision/tm/<id>.json` | none; state in `runtime/supervision/boardmaster.json` |
| wake driver | `_tick_supervise._taskmasters` + `domain/taskmaster_wake.decide` | `_tick_boardmaster.boardmaster` + `domain/boardmaster_wake.decide` |
| mode switch | `SUP_WAKE` off/dry/on (`_tick_supervise.py:130-136`) | `SUP_BM` off/dry/on (`_tick_boardmaster.py:47-50`) |
| acts switch | none (always full table) | `SUP_BM_ACTS` off/talk/on (`domain/supervise_caps.py:135-143`) |
| day cap | `SUP_TM_DAY_USD` family `tm-<board>` | `SUP_BM_DAY_USD` family `boardmaster` |
| role prompt | `core/prompts/taskmaster.md` (+ `taskmaster-context.md` for non-self boards) | `core/prompts/boardmaster.md` |
| resident session | yes (`SUP_RESIDENT`) | no |
| session continuity | `fresh` (`docs/operating/session-module.md:936`) | `resume`, permanent (`session-module.md:937`) |

The two kinds do not share one table-driven "kind registry": the kind set exists as string constants and as `if kind == ...` / `== "boardmaster"` branches in
about twenty places (sections 2-9).

## 2. Custody registry

Files: `domain/custody.py` (pure), `service/custody.py` (I/O).

Hard-coded to task-masters:
- Instance id grammar `ID = re.compile(r"tm-([a-z0-9]+)-([1-9][0-9]*)")`: `domain/custody.py:38`. `of_doc` rejects any file whose `id` does not match it (`:276`), so a file of another id shape is "unreadable", set aside and reported (`Registry.unreadable`, `:66`).
- `number(instance_id)` parses `tm-<board>-<n>` (`:91-94`); `_newest` and `_spawn` build and compare `tm-{board}-` prefixes (`:105-117`).
- Directory `TM_DIR = "runtime/supervision/tm"` (`service/custody.py:41`); memo path `memory/log/supervision/{}.md` (`:43`); lock `runtime/supervision/registry.lock` (`:42`).
- The whole model is "card -> instance": `Slot.card`, `Instance.capacity` (default `CAPACITY = 5`, `domain/custody.py:34`), `plan()` assigns *cards* oldest first to the newest instance of the card's board (`:120-165`), retires full/superseded instances (`:159-164`), `reassign()` moves a *card* between instances of the same board (`:172-200`, board check `:191-192`).
- `Card.board` is the card journal's `context`, `''` => `self`; `facts()` skips non-`orchestrated` journals and any context not matching `[a-z0-9]+` (`:70-75`, `:242-252`). The only grouping key custody knows is a card's board; there is no field for a release, a group of subjects or a lane.
- `custody.faults`, `holder`, `wake_ended`, `ended_as`, `FAIL_STATUSES` (`:37`) are generic enough to reuse by name but live in the tm module; `boardmaster` imports them as `custody.ended_as` / `custody.FAIL_STATUSES` (`service/_tick_boardmaster.py:174,183`), so the failure/backoff accounting is already shared across the two kinds.
- `of_doc` / `to_doc` keep unknown keys in `extra` (`:39` `_KNOWN`, `:288`), which is where the tick stores `wake` sub-documents (`service/custody.py:8-10`, `c.mark`).
- Events: `custody.spawn|assign|release|retire|reassign|failure|refused` (`service/custody.py` docstring); incident.board cause `custody-orphan` (`domain/incidents.py:38`).
- Retirement appends `## Retired <at>` and a slot table to the instance memo (`service/custody.py` docstring).

Who calls it by card: `Custody.holder(card)` is read by `supervise_verbs.call` (`service/supervise_verbs.py:210`), `card_journal._in_custody` (`service/card_journal.py:62-77`), `card_help` (`service/card_help.py:73-83`, the card's orchestrator calls its holder for help), `_tick_supervise._wake` (`:297-299`) and the gateway (`core/console2/gateway/guildery_gateway/supervision.py:112-114`).

## 3. Caps, verbs, `supervise <verb>`

### 3.1 The verb table (`domain/supervise_caps.py`)

- `RULES` (`:107-127`): each `Rule.who` is a tuple of kinds out of `(TM, BM)`. Verbs by caller: both `look aside note retry memo tell-director postmortem`; tm only `nudge rebase reland stop grant incident escalate reply`; bm only `reassign report message propose`.
- `Rule.by_kind` overrides caps per kind (`:95,101-105`); only `aside` uses it (`:109`).
- `_WHO = {TM: "a task-master", BM: "the Board Master"}` (`:78`) words the refusal for a wrong caller (`:227`): the caller's kind goes through `_WHO.get(kind, repr(kind))`, but the kinds listed in `rule.who` are indexed `_WHO[k]`, so a third kind named in any `Rule.who` needs an entry or that line raises `KeyError`.
- `kind_of(role)` returns `boardmaster` for the exact string `boardmaster`, `tm` for any `tm-` role with >= 2 dashes, `""` otherwise (`:146-152`). `board_of` returns `"self"` for the Board Master and parses `tm-<board>-<n>` (`:155-159`). `family_of` maps `tm-<board>-<n>` and `dispatch-<board>` to `tm-<board>`, `boardmaster` to itself (`:162-170`).
- Card-class lists (`NUDGE`, `REBASE`, `:75-76`) and the classes in the table are the card ladder of `domain/supervision.py:48` (`CLASSES`), which has no lane-level classes.
- `refusal()` (`:220-`) order: unknown verb, kind not in `who` (`:226-227`), rebase/reland on a non-self card (`:228-229`), `escalate` by a tm whose board is not in `BM_BOARDS` (`:230-231`), `Rule.of(kind)`, class check, then ledger caps (episode, card/day, card/life, caller/day, wake) counted per `by` and per `card`/`episode`.
- `BM_BOARDS = ("self",)` (`:79`): "the boards that have a Board Master". Two readers: `refusal` for `escalate` (`:230`) and `SupervisorVerbs._message` (`service/supervise_verbs.py:539-540`). Consequence today: a `tm-<board>-<n>` of a product board (e.g. `inklyne`) cannot `escalate` and cannot be `message`d by the Board Master.
- `acts_refusal(verb, kind, flag)` returns `""` for any kind other than BM (`:136-137`); `ACTS` (`:132`) is `off`/`talk`/`on` lists of verbs, BM-only.
- Ledger lines (`runtime/supervision/actions.jsonl`) carry `by` (the role), `verb`, `card`, `episode`, `run`, `result`; caps count by `by` string.
- `spent(family, ...)` sums a family's runs of the Paris day and ledger costs (`:174-`); `family_of` supplies the key.

### 3.2 The verb dispatcher (`service/supervise_verbs.py`)

- `VERBS = tuple(supervise_caps.RULES)` (`:89`): the CLI accepts any key of `RULES` (`api/cli/_supervise.py:82`, `:77`). A new verb is a new `RULES` key plus a method named `_<verb with - as _>` found by `getattr(self, "_" + ...)` (`service/supervise_verbs.py:213`).
- `call()` order (`:180-232`): unknown verb; argument faults (`_faults`, `:622-641`); caller from `supervisor_caller(...)` (`:188-189`); `kind = kind_of(who)`; no kind -> refused with the text "only a task-master's or the Board Master's session calls a supervisor verb" (`:196`); kind not in `rule.who` (`:197`); `acts_refusal` for SUP_BM_ACTS (`:199`); `NO_IMPROVE` -> refused (`:202-203`); for a card verb, the card must be a live orchestrated card, and `holder = custody.holder(card) if kind == TM else (who if scan.board == "self" else None)` (`:210`): the Board Master's "custody" is hard-coded as "any card of the self board"; then `refusal()` under `verbs.lock`; then the effect and the ledger line.
- PAUSE is not checked in `call` (only NO_IMPROVE, `:202`); PAUSE is enforced upstream by the wake gate and `limits` (section 7).
- `_INSTANCE = re.compile(r"tm-[a-z0-9]+-[0-9]+")` (`:90`) and `_faults` (`:622-624`): `--to` must be `tm-<board>-<n>` for `message` and `new` or `tm-<board>-<n>` for `reassign`; the error strings say `tm-<board>-<n>`.
- `_escalate` posts to the literal `"boardmaster"` inbox (`:377`) and words the answer by `SUP_BM` (`:378-382`).
- `_memo` writes `memory/log/supervision/<who>.md` and refuses a retired tm (`:346-350`); `_retired` reads the custody registry (`:354-356`).
- `_postmortem`: `who == BM` takes the oldest roll-up at `facts` (`:360-367`), otherwise the caller must be a retired tm and its own id is the report id (`:368-373`).
- `_incident` derives the incident board as `who.split("-")[1] if who.startswith("tm-") else "self"` (`:472`) and writes cause `tm-reported`, episode `<card>:tm-reported:<UTC stamp>` (`:471`).
- `_message` is bm-only and checks `live` instances from the custody registry (`:536-541`); `_aside_cap` picks `SUP_BM_DAY_USD` if `family == BM` else `SUP_TM_DAY_USD` (`:551`): any new family falls into the tm cap.
- `_tell_director` (`:501-`) writes the caller's outbox line, `Supervision.reply`.
- Proposals made by the Board Master enter the self board by `ProposalFlow ... mode="orchestrated", source="boardmaster"` (`:174`); `SOURCES = ("boardmaster", "retro", "production", "ux")` is the closed set of who may have proposed a card (`domain/card_log.py:66`, validated `:208-209`; `service/proposal_flow.py:645` maps the `boardmaster` source to origin `auto`).
- The CLI help text enumerates the verbs and which kind owns each (`api/cli/_supervise.py:1-24,38-65`).

### 3.3 Verbs a lane-level kind would find missing

No verb exists today that addresses anything but a single card, a kind-wide thing (`escalate`, `memo`, `report`, `tell-director`, `postmortem`) or a task-master instance (`message --to`, `reassign --to`). The rule argument vocabulary is `("card", "text", "topic", "run", "to")` (`service/supervise_verbs.py:624-625` `_faults`'s `given`, `Rule.needs` doc `domain/supervise_caps.py:84-86`); `docs/operating/session-module.md:~795` plans `session` as a fifth argument for the planned `close`/`cool` verbs, which are not in `RULES` yet.

## 4. Wake and brief

### 4.1 `Supervision.wake` (`service/supervision.py`)

- `_INSTANCE = re.compile(r"tm-[a-z0-9]+-[0-9]+|boardmaster")` (`:101`) gates `wake` (`:228-229`, error text "tm-<board>-<n> or boardmaster") and `post` (`_role`, `:656-659`). Any new role id must be added here, or both `wake()` and `post()` raise `ValueError`.
- `_kind(instance)` is `"boardmaster" if instance == "boardmaster" else "tm"` (`:744`): every non-BM id is silently treated as a task-master. It indexes `ROLE_PROMPTS` (`:91`), `_VERBS` (verb cheat-sheets per kind, `:111-140`), `_END` (`:142-143`), `PM_HEADERS` (`:144`), `_END_PM` (`:145-146`), and `_body` (`:661-671`, brief header: `## Cards in custody` for tm, `## The board` for bm).
- `ROLE_PROMPTS = {"tm": "core/prompts/taskmaster.md", "boardmaster": "core/prompts/boardmaster.md"}` (`:91`); fallback `_STUB_PROMPT` (`:102-107`) names both. A missing prompt falls back to the stub (`:509-512`).
- `CONTEXT_PROMPT` is appended for a `tm` whose `board_of != "self"` (`:509-510`).
- Gate order in `wake`: caller must not be a supervisor except `dispatch-*` (`:233-235`); `NO_IMPROVE` then `PAUSE` -> `Wake("held", cause=flag)` (`:240-242`); under `wake.lock` `_gate_and_open`.
- `_gate_and_open`: family cap `SUP_BM_DAY_USD if family == "boardmaster" else SUP_TM_DAY_USD` (`:249`), `SUP_WAKE_USD` per wake (`:250`), `incident.board supervisor-capped` once per Paris day (`_say_capped`); `SUP_CONCURRENT` counts non-resident running supervisor runs across all kinds (`:265-268`); resumable previous session via `_resumable` with `SUP_TM_CTX_MAX_PCT` (`:335-350`).
- `deliver=True` is tm-only: `_undeliverable` raises `ValueError("not a task-master: ...")` for anything else (`:352-355`).
- The wake record `runtime/supervision/wakes/<instance>.json` and inbox `runtime/supervision/inbox/<role>/`, outbox `.../outbox/<role>.jsonl` are keyed by the id string (`:81-86`), so a new id works there without change.
- Role -> model/effort: `core/etc/model-policy.json:17-18` has keys `tm` and `boardmaster`; role -> budget: `domain/role_settings.py:45` (`_WAKES = {"tm", "boardmaster"}`) and `:180` (`key in _WAKES or key.startswith("tm-")`).

### 4.2 The tick's wake logic

- Task-masters: `_tick_supervise._taskmasters` loops the custody registry's live instances, `domain/taskmaster_wake.decide` (wake when a held card enters a class needing judgment or an inbox message exists), `brief()` (`domain/taskmaster_wake.py:248-`). Failures: `FAILURES = supervision.FAILURES = 2` (`domain/taskmaster_wake.py:35`, `domain/supervision.py:54`); the second consecutive failed wake raises `incident.board supervisor-failed` and posts to the Board Master inbox (`_tick_supervise.py:287-294`, literal `"boardmaster"`).
- Board Master: `_tick_boardmaster.boardmaster()` is a separate module with its own constants (`BM`, `STATE`, `WAKE`, `DOWN`, `INBOX`, `BRIEF`, `CARDS`, `BOARD`, `MEMO`: `:36-44`), its own liveness (`_liveness`, `:160-194`), own failure counter and `boardmaster-down.json` (`:206-211`), digest/decide (`domain/boardmaster_wake.py:95-130`: `board_digest`, `decide`), brief (`:191-`) and post-mortem wake (`:127-157`). It filters `scans` to `s.board == "self"` (`_tick_boardmaster.py:65`, comment "the Board Master holds the self board only") and reads the custody registry for its brief (`:231-243`). Cost families in its brief: `("tm-self", "SUP_TM_DAY_USD"), (BM, "SUP_BM_DAY_USD")` (`:243`).
- `_tick_supervise.supervise` calls `_taskmasters`, then `boardmaster(...)` inside a try/except, then `postmortems(...)` (`:105-118`). A new kind's step would be a third call here; there is no registry of steps by kind.
- The tick's "nothing to do" test also names the BM inbox literally: `_names(p.home / INBOX.format("boardmaster"))` (`:80`).
- Step-line tail is assembled by hand: `f"{STEP}: {len(scans)} orchestrated card(s), {written} incident(s), {tail}" + bm + pm` (`:117-118`).
- Wake modes are per kind: `SUP_WAKE` for tm (and dispatchers' use), `SUP_BM` for the BM, `SUP_PM_TM` / `SUP_PM_BM` for post-mortems (`_tick_postmortem.py:35-60`). `guildery.conf:646-722` lists every `SUP_*` key; `instance/guildery/instance.conf:24-28` overrides `SUP_WAKE`, `SUP_BM`, `SUP_BM_ACTS` per instance.
- Brief sources are all card-centred: signals per card (`domain/supervision.Signals`), classes per card, journal tails. There is no lane/group-level signal in `Scan` (`service/supervision.py:~150`, fields `card_class, signals, at, board`).

## 5. Escalation routing

- Two separate mechanisms:
  1. The tick's own escalations about a card (kinds `card-blocked`, `card-capped`, `card-budget`, `land`): `domain/escalation.py:31` `KINDS`, `route()` `:47-54` returns `"governor"` or `"boardmaster"`; conditions: kind in KINDS, orchestrated card, `SUP_BM == on`, `SUP_BM_ACTS in (talk, on)`, `boardmaster-down.json` absent, not PAUSE, supervision port present. `service/_tick_escalate.py:33-36` constants name the BM inbox/wake files; `escalate()` posts `escalation.as_bm(...)` to the BM inbox with sender `cards` or `land` (`:51-62`); `sweep()` and `hand_over()` forward unread ones to `runtime/mailboxes/governor/` after `SUP_BM_ESCALATE_MIN` (30) or at once when the route flipped back (`:65-` , `domain/escalation.py` `forward_due`, `forwarded()` writes `forwarded: boardmaster`, `:85-86`). Callers: `_tick_cards` and `_tick_land` (`service/_tick_land.py:343-344`).
  2. A task-master's `supervise escalate` -> BM inbox, tm only, refused if `board_of(by) not in BM_BOARDS` (`domain/supervise_caps.py:230`), 3/day, 1500 chars. `_escalate` hard-codes the recipient `"boardmaster"` (`service/supervise_verbs.py:377`).
- Also upward by literal recipient `"boardmaster"`: `_tick_supervise._say_failed` (`:291`), `card_help` goes to the card's *holder* (tm) not upward (`service/card_help.py:73-78`).
- The terminal of all routes is the governor mailbox (`p.post("governor", ...)`) or the Director via `tell-director` (outbox). There is no field "escalates to" on an instance, a kind or a rule; each escalation edge is a separate hard-coded recipient (`"boardmaster"`, `"governor"`, `"director"`).
- `tell-director`: `Rule((TM, BM), ("text",), (), day=3, chars=1500)` (`domain/supervise_caps.py:123`); the console thread view reads `outbox/<role>.jsonl` and `inbox/<role>/` (`service/supervision_board.py:11-13`).
- Sender allow-lists that enumerate the two kinds: `session_life.SENDERS = ("director", "engine", "taskmaster", "boardmaster")` (`domain/session_life.py:18`); `service/sessions.py:79` (header text for `taskmaster` and `boardmaster`), `:82` `_QUOTED`, `:86-87` (`"taskmaster" if x == "boardmaster"`: both kinds speak as one voice in a resume header); `docs/operating/session-module.md:113,210` repeat the list.
- The card journal: `note` lines carry `from: taskmaster` and `by` (the signing instance); `fold` skips them (`domain/card_log.py:19-20,275`); the signer is `boardmaster` for BM and the instance for a tm in custody (`service/card_journal.py:66-77`), else the note is refused with "no supervisor session holds this card (task-master in custody, or the Board Master)" (`:271`). `NOTE_TOPICS` (`:67`), and `last_note` in `domain/supervision_board.py` filters `from == "taskmaster"` (`:58-70`), and `SupervisionBoard` instance detail does the same (`service/supervision_board.py:132`).
- Retry honoured only with a ledger `ok` line when `supervise_caps.kind_of(by)` is truthy (`service/_tick_cards.py:244-256`): generic over kinds via `kind_of`.

## 6. Supervision board and console panel

Python board (`service/supervision_board.py`, `domain/supervision_board.py`):
- `overview()` returns `{mode (SUP_WAKE), paused, down, costs, instances, board_master, asides, custody_faults}` (`:94-103`): the BM is a fixed top-level key, instances are the tm registry. Families are `[tm-<board> for each board in registry or {"self"}] + ["boardmaster"]` (`:99`). `down` appends `"boardmaster"` literally (`:98`).
- `instance(iid)`: `iid == "boardmaster"` branch vs registry lookup, `KeyError` otherwise (`:105-110`). `_cost` picks `SUP_BM_DAY_USD` vs `SUP_TM_DAY_USD` (`:184`). `_board_master` reads `WAKES.format("boardmaster")`, the BM outbox, `SUP_BM`, `ROLE_PROMPTS["boardmaster"]` and `board_master_state(...)` (`:190-203`).
- `domain/supervision_board.board_master_state` is BM-specific (`:36-43`); `down(failures)` uses `taskmaster_wake.FAILURES` (`:31-32`).

Gateway (`core/console2/gateway/guildery_gateway/`):
- `supervision.py:75,87,99`: `TO = re.compile(r"tm-[a-z0-9]+-[1-9][0-9]*|boardmaster")` validates `to` and the detail id; messages `id : un task-master (tm-<board>-<n>) ou boardmaster`. `send()` (`:105-119`): 409 if `operating/NO_IMPROVE`, `to != "boardmaster"` -> custody registry lookup (400 unknown, 409 retired), `Supervision.post(..., sender="director")`, then `_deliver` (tm only).
- `models.py`: `SupervisionCostView.family: str  # tm-<board> | boardmaster` (`:1069`), `BoardMasterView` / `BoardMasterReportView` (`:1074-1088`), `SupervisionView.paused: Literal["NO_IMPROVE","PAUSE"]`, `boardMaster: BoardMasterView` as a fixed field (`:1106-1110`), note line `by` (`:720`).

Contract and relay (TypeScript): `core/console2/contract-guildery/supervision.ts:6-7,53,59,73,89,110-120,175,230` (`BoardMasterState`, `from: director | tick | boardmaster | tm-…`, `family`, `paused`, `down: tm-…, then boardmaster`, `SupervisionMessage.to`); `core/console2/server/gateway/relay-supervision.ts:20,23` (`SUPERVISOR_ID = /^(tm-[a-z0-9]+-[1-9][0-9]*|boardmaster)$/`).

App (Vue/TS):
- `app/utils/supervision.ts:28,32-33,39,53-55,70,77`: `bmStateLabel`, `bmNote`, `who(id)` special-casing `boardmaster`, `paused` messages for NO_IMPROVE/PAUSE, recipient list `[...live, { id: "boardmaster", ... }]`, cost label `family === "boardmaster" ? "Board Master" : "Task-masters (...)"`.
- `app/utils/supervisionBoard.ts:19` (`kind: "tm" | "bm"` on a chip), `:58` (BM chip), `:72-85` (`SUP_ID` regex, `BM_TABS` vs `TM_TABS` chosen by `sup === "boardmaster"`), `:91`, `:202` (`tm-${i.board}` cost lookup), `:258-276` (escalations pending in the BM inbox grouped by `from`, `m.from.startsWith("tm-")`).
- `app/components/BoardSupervisors.vue:13,24` (cost family `startsWith("tm-")`, `c.kind === 'bm'` icon/tooltip), `BoardSupervisorFilter.vue`, `composables/useBoardSelection.ts`, `pages/board/[kind].vue`, `pages/control/supervision.vue:20` (toast `to === "boardmaster"`), `components/supervisor/Panel.vue:42` (`Coût tm-{{ inst.board }}`), `supervisor/BoardMaster.vue`, `supervisor/Actions.vue`, `Parler.vue`, `control/SupervisionComposer.vue`, `SupervisionThread.vue`, `ChatDock.vue`. The test fixtures `app/utils/supervisionBoard.fixture.ts`, `gateway/tests/supervision_fixture.py` embed the same two kinds.
- Post-mortem view: `gateway/postmortems.py`, `contract-guildery/postmortems.ts`, `supervisor/Postmortem.vue`; `service/postmortems.py:37` `_ID = tm-...|bm-<n>`, `:87` (id must start with `tm-` unless `NEXT`), `:120` (`writer = "boardmaster" if kind == "bm" else instance`), `:223`; `domain/postmortem.py:397` (BM acts by `a.get("by") == "boardmaster"`); `_tick_postmortem.py:53` (`i.startswith("tm-")`). Post-mortems are two-tier: per retired tm, roll-up per `SUP_PM_EVERY_TM` (5) tms for the BM.
- Panel contract documentation: `core/console2/MAPPING.md`; `docs/operating/architecture.md:109-118,162-166,201-202,211,243-258`.

## 7. NO_IMPROVE / PAUSE gating and quota

Single points of gating, all keyed on the role string:
- `limits.is_supervisor(role)` = `role.startswith(("tm-", "boardmaster", "dispatch-"))` (`domain/limits.py:53,192-194`). A new role id not starting with one of these prefixes is not a supervisor for: `supervisor_caller` (`service/switches.py:54-62`, uses `limits.is_supervisor`, also what makes a supervisor unable to speak as the Director: `service/sessions.py:474-476`, `service/identities.py:142-144`, `service/card_journal.py:256-258`, and to flip a switch: `Switches.turn` raises `Forbidden`, `switches.py:21,206`), the quota pre-emption `_supervisor(snap)` (paused first under NO_IMPROVE, PAUSE with no allow-list, hardstop, any non-ok reading: `domain/limits.py:305-325`), the upkeep classification (`:242`), `hung` (`_tick_supervise.py:264`), and `_stop_residents` role matching.
- A new id with prefix `tm-` would be parsed as a task-master by `kind_of`/`board_of`/`family_of`/`ID` (so `tm-lane-1` would collide with a board named `lane`); a prefix outside the three is not a supervisor anywhere.
- `Supervision.wake` holds on `NO_IMPROVE` then `PAUSE` (`service/supervision.py:240-242`); `_feed_message` (a message fed to a resident) holds on the same two (`:418`); `_tick_supervise.supervise` skips the whole step under either flag and stops all residents first (`:72-76`); `SupervisorVerbs.call` refuses every verb under NO_IMPROVE only (`service/supervise_verbs.py:202-203`); other NO_IMPROVE checks on supervision paths: `service/card_help.py:68`, `service/card_journal.py:259` (orchestrator/taskmaster lines), `service/_tick_cards.py:108`, `service/_tick_land.py:83`; the gateway refuses messages under NO_IMPROVE (409) and shows `paused` (`gateway/supervision.py:110`; `app/utils/supervision.ts:53-55`).
- Escalation route flips to the governor under PAUSE (`domain/escalation.py` route table; `paused` parameter), not under NO_IMPROVE (the supervise step is then skipped, so nothing consumes the BM inbox; `sweep` forwards after `SUP_BM_ESCALATE_MIN`).
- AGENTS.md (2026-10-08) states that NO_IMPROVE stops self-improvement of the Guildery; `docs/operating/session-module.md:733,811-812,10.6` says supervisors are "suspended under PAUSE and NO_IMPROVE and capped by their daily budget", and that the mechanical floor (`tend`, hosts) keeps running.
- Day caps: `SUP_TM_DAY_USD` (5) and `SUP_BM_DAY_USD` (6) (`guildery.conf:660-661`); `SUP_WAKE_USD` (1) per wake (`:662`); `SUP_CONCURRENT` (2) across all kinds (`:663`); `SUP_WAKE_MAX_MIN` (15) hung limit (`:664`); `SUP_FAIL_BACKOFF_MIN` (60) (`:683`). No `SUP_LANE_*` key exists.

## 8. Resident sessions

- Residency is a task-master property: `Supervision.wake` computes `wants = _kind(instance) == "tm" and not brief.startswith(PM_HEADERS["tm"]) and SUP_RESIDENT == "on"` (`service/supervision.py:257-259`); `post()` feeds a message into a live resident only when `_kind(role) == "tm"` (`:396`). `_feed_message` reads the tm day cap `SUP_TM_DAY_USD` and the tm end line `_END["tm"]` regardless of role (`:425,430`).
- FIFO `runtime/supervision/resident/<instance>.fifo` (`RESIDENT`, `:83`); resident markers in the wake file `{"turn": n, "resident": True}` (`:292`); `SUP_RESIDENT_MAX` (1) counted across all residents (`:271`), residents are excluded from `SUP_CONCURRENT` (`:265-268`); `run_usd` counts a running resident at its stream cost (`:724-731`).
- `_tick_supervise._stop_residents` (`:210-253`): stops a resident when `SUP_RESIDENT` or `SUP_WAKE` is not on (so even a BM-like kind running resident would depend on `SUP_WAKE`), the instance is retired (custody lookup), its family hit the cap (`_at_cap`, `:256-259`, `SUP_BM_DAY_USD if family == BM else SUP_TM_DAY_USD`), a Paris day changed, or older than `SUP_RESIDENT_MAX_H` (8).
- `supervisor_caller` and `supervise_verbs.call` read the wake record so that a resident's "wake" is `<session>#<turn>` and per-wake caps count per turn (`service/supervise_verbs.py:190-193`).
- Session-module rules table: `tm` is `fresh`, resident 15 min idle / 8 h max, no auto-close, `self_close: no`, tranche 3; `boardmaster` is `resume`, not resident, relève at 150k tokens / 24 h / 15 USD, permanent (`docs/operating/session-module.md:936-937`). The table has a row per role *key*; no `lane` row. Decision 11 (`:39`): tm parity then `resume` after a week of measure.

## 9. Session roles in `docs/operating/session-module.md`

- Decision 4 of the hierarchy of guarantees, floor 4: "maîtres de tâches (`tm-*`), Board Master" (`:733`).
- `10.4` "Qui balaie quoi" has one row per supervisor kind (tm row `:784`, BM row `:785`): scope, what each sees in its brief, what each does (`idle-open` close, global sweep of hosts). `:787`: BM "ne se ferme pas lui-même", tm never closes its own session.
- `10.5` planned verbs `close` and `cool` (`:798-799`) with `Qui` in `tm, bm`, and guards: permanent sessions `governor`, `committee`, `compact-*`, `boardmaster` and Director conversations `<role>@<thread>` are never closed by a supervisor (`:801-806`). Not implemented in `RULES` at `ed515734`.
- `10.6` flags table (`:811-816`): PAUSE, NO_IMPROVE, hardstop, day cap per family.
- `12.2` per-role policy table (`:928-946`): one row per role key; keys used by code are `tm`, `boardmaster`, `card`, `card-rebase`, `improve`, `@`, `@gov`, `release-manager`, ... (`domain/session_life.py` `DEFAULTS`).
- Senders list `("director", "engine", "taskmaster", "boardmaster")` at `:113,210`; error code 3 `supervisor` at `:301,310`.
- Gap rows G12-G15 (`:851-854`) reference tm and BM actions by name.
- Identity naming: `card-<id>`, `tm-self-3`, `boardmaster`, `governor@...` (`:51`). `Identities.list(role=prefix)` uses `card-`, `tm-` prefixes (`:353`).

## 10. Role prompts

- `core/prompts/taskmaster.md`: "task-master of the Guildery: one instance (`tm-<board>-<n>`)" (`:3`), inbox senders (`:32-35`), the `supervise escalate` channel "goes to the Board Master's inbox" (`:103-105`), with the SUP_BM-off fallback wording.
- `core/prompts/boardmaster.md`: "the board as a whole ... and the task-masters (`tm-<board>-<n>`) who each watch up to five of them" (`:4-5`), inbox senders (`:24-25`), `## The board` brief sections (`:30-37`), message/reassign flow (`:50-53`), `SUP_BM_ACTS` (`:89-`).
- `core/prompts/taskmaster-context.md`: appended for product boards.
- `core/prompts/postmortem.md`: shared post-mortem prompt.
- Prompt selection is in code (`ROLE_PROMPTS`, `service/supervision.py:91`); there is no per-instance prompt override in the supervision path (instance `departments/` and `operating/` prompts exist for other roles; not read by `Supervision._prompt`).

## 11. Summary table: two-kind assumptions that a third kind meets

| # | Where | Assumption |
|---|---|---|
| 1 | `domain/supervise_caps.py:74,78` | kind set `{tm, boardmaster}`; the wording table `_WHO` has two entries |
| 2 | `supervise_caps.py:107-127` | `Rule.who` lists kinds; one row per verb |
| 3 | `supervise_caps.py:146-170` | `kind_of`, `board_of`, `family_of` parse `tm-` and `boardmaster`; `dispatch-` handled in `family_of` only |
| 4 | `supervise_caps.py:79,230`; `supervise_verbs.py:539` | `BM_BOARDS = ("self",)`: escalate and message depend on "the board has a Board Master" |
| 5 | `supervise_caps.py:135-143` | `SUP_BM_ACTS` only ever holds the BM |
| 6 | `supervise_verbs.py:90,210,546-551,622-625` | tm id regex; BM custody = "self board"; cap key `SUP_BM_DAY_USD` else `SUP_TM_DAY_USD`; `--to` grammar |
| 7 | `supervise_verbs.py:202-203` | NO_IMPROVE gate yes, PAUSE gate not in `call` |
| 8 | `supervise_verbs.py:377` | `escalate` recipient hard-coded `boardmaster` |
| 9 | `domain/custody.py:38,91,105-117,191`; `service/custody.py:41` | registry is tm-only, id grammar `tm-<board>-<n>`, assignment unit = card, scope key = card's board |
| 10 | `service/supervision.py:91,101,111-146,228,351-355,656,744` | `_INSTANCE`, `_kind`, `ROLE_PROMPTS`, `_VERBS`, `_END`, `PM_HEADERS`, `_body`, `deliver`: two entries, anything not BM is tm |
| 11 | `service/supervision.py:249,257,396,425` | cap family, residency, message feed: tm-assumed |
| 12 | `service/_tick_supervise.py:80,105-118,259,291` | one hand-written call per kind in the step; literal `boardmaster` inbox; family cap choice |
| 13 | `service/_tick_boardmaster.py` (whole), `domain/boardmaster_wake.py` | BM is a separate module with its own state, liveness, backoff, down-file, brief, post-mortem; board filter `s.board == "self"` |
| 14 | `domain/escalation.py:31,47-54`; `service/_tick_escalate.py:33-36` | route table has two terminals (`governor`, `boardmaster`); BM files named literally |
| 15 | `domain/limits.py:53,192`; `service/switches.py:54-62` | supervisor = three prefixes |
| 16 | `domain/session_life.py:18`; `service/sessions.py:79,82,86-87` | sender enum `taskmaster`, `boardmaster` |
| 17 | `service/card_journal.py:66-77,271`; `domain/card_log.py:19,66,275` | note signer and `from: taskmaster`; `SOURCES` for card origin |
| 18 | `service/postmortems.py:37,87,120`; `_tick_postmortem.py:35-53` | `tm-` and `bm-` post-mortem kinds, `SUP_PM_TM`/`SUP_PM_BM` |
| 19 | `service/supervision_board.py:94-110,184,190-203`; `domain/supervision_board.py` | overview has a fixed `board_master` slot; families tm-per-board + `boardmaster` |
| 20 | Gateway `supervision.py:87,110-119`; `models.py:1069-1110`; contract `supervision.ts`; `relay-supervision.ts:20`; app utils/components (section 6) | id regex, `family` string, fixed `boardMaster`, `bm` chip kind, tabs, recipient list |
| 21 | `core/etc/model-policy.json:17-18`; `domain/role_settings.py:45,180` | model and budget keys `tm`, `boardmaster` |
| 22 | `guildery.conf:646-722`; `instance/guildery/instance.conf:24-28` | `SUP_WAKE`, `SUP_BM`, `SUP_BM_ACTS`, `SUP_TM_*`, `SUP_BM_*`, `SUP_PM_*`; no per-kind generic key |
| 23 | `docs/operating/session-module.md:733,784-787,798-806,936-937` | role rows and verb permissions per kind |
| 24 | `core/prompts/taskmaster.md`, `boardmaster.md` | prompts name the neighbouring kinds and `escalate`/`message` flow |

## 12. Existing extension points (data-driven or generic already)

- `RULES` keys drive `VERBS`, the CLI parser and the dispatcher: a new verb is a table row plus a `_<verb>` method (`service/supervise_verbs.py:89,213`).
- `Rule.by_kind` per-kind cap overrides; `Rule.who` per-verb kind lists.
- `custody.ended_as`, `FAIL_STATUSES`, `wake_ended` are used by both the tm liveness (`_tick_supervise._liveness`, `:177-`) and the BM liveness.
- `of_doc` / `to_doc` carry unknown keys in `extra`, and the registry takes a file per instance; `Custody.mark` writes a `wake` sub-document.
- The wake record, inbox, outbox, brief and memo paths are parameterised by the id string (`service/supervision.py:81-86`, `service/custody.py:43`).
- `supervise_caps.kind_of(by)` is the single predicate `_tick_cards._retry_refusal` uses to accept a supervisor retry (`:244-256`).
- `episodes` / ledger caps are keyed on `by`, `card`, `episode`, `run` strings, with `default_episode(c)` = `<card>:<class>:<key>` (`domain/supervise_caps.py:213-216`).
- Cost: `spent(family, runs, lines, ...)` and `family_of` are the one place a spending family is defined.
- Pure decide/brief modules (`taskmaster_wake`, `boardmaster_wake`) are per-kind siblings, not a shared interface; no common `Supervisor` protocol exists in the tree.

## 13. Not found / out of scope of this note

- No code or prompt mentions a lane/release grouping of cards; the card journal has `context` (board), `mode` (`orchestrated`), `armed_at`, `verdict`, but no lane id (`domain/card_log.py`, `domain/custody.py:70-75,242-252`).
- No config key, class, or incident cause yet names a lane-level event (`domain/supervision.py:48` `CLASSES`, `domain/incidents.py:37-38` `CAUSES`, `BOARD_CAUSES`).
- Tests were not run; the pinned-count and `impact.json` effects (`core/tests/impact.json`, `core/tests/test_taskmaster_prompt.py`, `core/console2/gateway/tests/test_supervision_*.py`, `test_roles.py`) were only located, not analysed.
