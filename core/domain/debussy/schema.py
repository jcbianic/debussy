"""schema: Debussy's one ledger, `runtime/debussy.sqlite`. Every brick's tables live in it, so a card can reference its session and
its board, a read can join them, and one transaction can span them.

Its history is `MIGRATIONS`, in order, across bricks: each entry is one brick's change, whose SQL the brick exports from its package
(`debussy.session.SCHEMA_V1`, `SCHEMA_V2`…). A schema change is a new constant in the brick and a new entry at the END of this tuple, never an edit
of an old one (its fingerprint is in `core/domain/tests/schema.lock`, and a new one adds its line there); the file's `user_version` counts the entries applied (`kernel.sqlite.Ledger`).

Each table belongs to one brick (or to a module: the runtime's, the instance's mode on this machine; Artefact's, its artifacts; Journal's, the journals), and only its store writes it. Another brick may reference it (a foreign key on its id) and
read it in a join; it changes it only through the owner's interface."""

from __future__ import annotations

from pathlib import Path

from debussy import account, agent, artifact, board, card, host, ids, journal, plan, queue, runners, runtime, session
from debussy.kernel.sqlite import Ledger

# The lanes were removed (the Director's decision, to start again from zero), and with them the four entries that made their tables.
# Those entries are history: a file migrated past them never sees them again, so they stay here, word for word, in their place in
# `MIGRATIONS`, and `LANES_DROPPED` is the entry that ends them.
_LANES_V1 = """
    CREATE TABLE lanes (
      id TEXT PRIMARY KEY, board TEXT NOT NULL, type TEXT NOT NULL, title TEXT NOT NULL, brief TEXT NOT NULL DEFAULT '',
      destination TEXT NOT NULL DEFAULT '', branch TEXT NOT NULL, state TEXT NOT NULL, created_at TEXT NOT NULL);
    CREATE INDEX lanes_board ON lanes(board);
    CREATE TABLE lane_journal (
      id INTEGER PRIMARY KEY AUTOINCREMENT, lane_id TEXT NOT NULL REFERENCES lanes(id) ON DELETE CASCADE, at TEXT NOT NULL,
      actor_kind TEXT NOT NULL CHECK (actor_kind IN ('director', 'session', 'engine')), actor_ref TEXT NOT NULL DEFAULT '',
      kind TEXT NOT NULL, text TEXT NOT NULL DEFAULT '');
    CREATE INDEX lane_journal_lane ON lane_journal(lane_id, id);
"""
_LANES_V2 = "ALTER TABLE lanes ADD COLUMN archived_at TEXT;"
_LANES_V3 = """
    CREATE TABLE lane_cards (
      lane_id TEXT NOT NULL REFERENCES lanes(id) ON DELETE CASCADE, card INTEGER NOT NULL, seen TEXT NOT NULL DEFAULT '',
      PRIMARY KEY (lane_id, card));
    CREATE INDEX lane_cards_card ON lane_cards(card);
"""
_LANES_V4 = """
    ALTER TABLE lanes ADD COLUMN seen TEXT NOT NULL DEFAULT '';
    UPDATE lanes SET seen = CASE WHEN archived_at IS NULL THEN state ELSE '@archived' END;
"""
LANES_DROPPED = """
    DROP TABLE lane_cards;
    DROP TABLE lane_journal;
    DROP TABLE lanes;
"""

# The ids the system emitted take the place of the boards' and the agents' (ADR 0076, H7 and H8; ADR 0062 amended: a migration may change
# the key of a line's owner, never its content). `ids.SCHEMA_V2` drew them into `id_rekey`; this entry reads that correspondence and
# rewrites every column that cites one: the boards' own and their settings, the owners `board:<id>` and `agent:<id>`, the pending jobs'
# group, the roles, the proposals' agents and the threads `about:<agent>`. The journal's two triggers go and come back identical, so that
# the lines keep their places and their sequence. The history stays word for word: what an assignment was born of, the texts and data of
# the journal, the names. `card_watch` is emptied: the task stewards are born again at the next stop.
REKEYED = """
    UPDATE boards SET id = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = boards.id) WHERE id IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_capacity SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_capacity.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_clones SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_clones.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_issue_groups SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_issue_groups.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_pause SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_pause.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_preset SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_preset.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_queue_share SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_queue_share.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_repository_clones SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_repository_clones.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_state_capacity SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_state_capacity.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_state_pause SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_state_pause.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE card_off SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = card_off.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE cards SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = cards.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE jobs SET group_key = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = jobs.group_key) WHERE group_key IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE sessions SET owner_ref = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = sessions.owner_ref) WHERE owner_kind = 'board' AND owner_ref IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE assignments SET owner_ref = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = assignments.owner_ref) WHERE owner_kind = 'board' AND owner_ref IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE artifacts SET owner_ref = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = artifacts.owner_ref) WHERE owner_kind = 'board' AND owner_ref IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE assignments SET owner_ref = (SELECT new FROM id_rekey WHERE kind = 'agent' AND old = assignments.owner_ref) WHERE owner_kind = 'agent' AND owner_ref IN (SELECT old FROM id_rekey WHERE kind = 'agent');
    UPDATE assignments SET role = (SELECT new FROM id_rekey WHERE kind = 'agent' AND old = assignments.role) WHERE role IN (SELECT old FROM id_rekey WHERE kind = 'agent');
    UPDATE sessions SET role = (SELECT new FROM id_rekey WHERE kind = 'agent' AND old = sessions.role) WHERE role IN (SELECT old FROM id_rekey WHERE kind = 'agent');
    UPDATE agent_proposals SET agent = (SELECT new FROM id_rekey WHERE kind = 'agent' AND old = agent_proposals.agent) WHERE agent IN (SELECT old FROM id_rekey WHERE kind = 'agent');
    UPDATE assignments SET thread = 'about:' || (SELECT new FROM id_rekey WHERE kind = 'agent' AND old = substr(assignments.thread, 7))
      WHERE thread LIKE 'about:%' AND substr(thread, 7) IN (SELECT old FROM id_rekey WHERE kind = 'agent');
    DELETE FROM card_watch;
    DROP TRIGGER journal_never_rewritten;
    DROP TRIGGER journal_never_removed;
    UPDATE journal SET owner_ref = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = journal.owner_ref) WHERE owner_kind = 'board' AND owner_ref IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE journal SET owner_ref = (SELECT new FROM id_rekey WHERE kind = 'agent' AND old = journal.owner_ref) WHERE owner_kind = 'agent' AND owner_ref IN (SELECT old FROM id_rekey WHERE kind = 'agent');
    CREATE TRIGGER journal_never_rewritten BEFORE UPDATE ON journal
      BEGIN SELECT RAISE(ABORT, 'a line of a journal is never rewritten'); END;
    CREATE TRIGGER journal_never_removed BEFORE DELETE ON journal
      WHEN NOT EXISTS (SELECT 1 FROM journal_purged WHERE owner_kind = OLD.owner_kind AND owner_ref = OLD.owner_ref)
      BEGIN SELECT RAISE(ABORT, 'a line of a journal is never removed'); END;
"""

MIGRATIONS: tuple[str, ...] = (
    session.SCHEMA_V1,  # 1. sessions, runs, messages, events
    session.SCHEMA_V2,  # 2. sessions.title; messages.sender_kind and sender_ref
    card.SCHEMA_V1,  # 3. cards, card_journal
    session.SCHEMA_V3,  # 4. an owner's kind is any word (Session names no other brick); messages.sender dropped
    board.SCHEMA_V1,  # 5. boards
    card.SCHEMA_V2,  # 6. cards.archived_at: a card is archived, never deleted
    board.SCHEMA_V2,  # 7. board_clones: the path designated for a board's clone, a path of this machine
    host.SCHEMA_V1,  # 8. host_samples
    session.SCHEMA_V4,  # 9. runs.rate_limits and rate_limits_at: what a run saw of the account's rate limits
    card.SCHEMA_V3,  # 10. card_journal.data: a deposit's type and file, a decision's option and note
    account.SCHEMA_V1,  # 11. quota_samples: the quota's history
    card.SCHEMA_V4,  # 12. cards.type: a card's type on its board
    account.SCHEMA_V2,  # 13. account: the account the instance expects, and the one Claude Code was last seen logged in to
    card.SCHEMA_V5,  # 14. cards.state_at: when a card entered its state
    card.SCHEMA_V6,  # 15. card_journal.state: the state the card was at once the line was written
    agent.SCHEMA_V1,  # 16. agents: a role held for an owner, played by sessions; the sessions a brick above owned are adopted
    card.SCHEMA_V7,  # 17. cards.issue: the issue a card was armed from
    board.SCHEMA_V3,  # 18. board_issue_groups: a board's issue groups and their filters, this machine's
    runtime.SCHEMA_V1,  # 19. instance_mode: the instance's mode on this machine (dev from a checkout, or production), the runtime's
    board.SCHEMA_V4,  # 20. board_capacity: how many cards a board lets work at once, this machine's
    session.SCHEMA_V5,  # 21. sessions.args: what a session's starter adds to each run's command line, never read
    agent.SCHEMA_V2,  # 22. agents.args: an agent's declared role in Claude Code's words, given to each session it starts
    board.SCHEMA_V5,  # 23. board_journal: what happened to a board, each line signed
    board.SCHEMA_V6,  # 24. board_state_capacity: how many cards a board lets be at one of its states, this machine's
    card.SCHEMA_V8,  # 25. card_in_line: a card told it waits in line at a state, until it is told its turn
    board.SCHEMA_V7,  # 26. board_state_pause: a state paused, since when, this machine's
    account.SCHEMA_V3,  # 27. quota_probe: the probe's last reading and how it went, once in <runtime>/quota.json
    card.SCHEMA_V9,  # 28. card_stage_told: a card told to the stage steward of the state it entered, once per entry
    board.SCHEMA_V8,  # 29. board_issue_groups.status: the status on a GitHub Project an arming dialog first shows
    card.SCHEMA_V10,  # 30. cards.routine: the routine a card was opened by; card_routine_off: the routines switched off, this machine's
    _LANES_V1,  # 31. lanes, lane_journal
    session.SCHEMA_V6,  # 32. messages.files: the files attached to a message, kept in the media
    agent.SCHEMA_V3,  # 33. agents become assignments: the table, and the kind `assignment` of the owner of their sessions
    _LANES_V2,  # 34. lanes.archived_at: when a lane was archived
    session.SCHEMA_V7,  # 35. sessions.context_used, context_window, context_model: how full its context was at its last run's end
    agent.SCHEMA_V4,  # 36. assignments.agent: the agent an assignment was born of, whole, from which its version is read
    _LANES_V3,  # 37. lane_cards: which cards a lane holds, an index of its journal
    agent.SCHEMA_V5,  # 38. assignments.threshold: the threshold of the post an assignment was born at
    agent.SCHEMA_V6,  # 39. assignments.relief: its post relieves it at its threshold, rather than it starting a new session
    agent.SCHEMA_V7,  # 40. agent_proposals: what a learning proposes of an agent's file, for the Director to accept or refuse
    agent.SCHEMA_V8,  # 41. assignment_ended: where the Agent brick's pass read the runs that ended up to
    board.SCHEMA_V9,  # 42. board_pause: a board paused, since when, this machine's
    card.SCHEMA_V11,  # 43. card_watch, card_watch_told: the task steward that keeps a stalled card, and the stop it was last told of (ADR 0046)
    session.SCHEMA_V8,  # 44. session_ceilings: the caps on this machine's runs, set from the console (ADR 0049)
    session.SCHEMA_V9,  # 45. session_ceilings.budget_usd, budget_period: the budget over a sliding period (ADR 0049, D5)
    _LANES_V4,  # 46. lanes.seen: the last state of a lane settled toward the handler of the lane it lands in
    queue.SCHEMA_V1,  # 47. jobs: the long commands asked to run, in line (ADR 0052)
    queue.SCHEMA_V2,  # 48. queue_ceilings: the cap, the default timeout and the holding level, the Director's to set (ADR 0052)
    board.SCHEMA_V10,  # 49. board_queue_share: how many of a board's jobs the queue lets run at once, this machine's (ADR 0052)
    queue.SCHEMA_V3,  # 50. jobs.group_share: the share of its group's jobs running at once that a job was born with (ADR 0052)
    queue.SCHEMA_V4,  # 51. jobs.env: the environment a job was asked in, given back to it when it starts (ADR 0052)
    session.SCHEMA_V10,  # 52. run_models: what each model served of a run, written when it ends
    board.SCHEMA_V11,  # 53. board_preset: the last preset applied to a board, this machine's (ADR 0054)
    board.SCHEMA_V12,  # 54. board_repository_clones: the path designated for a board's clone, by repository; board_clones' rows taken over (ADR 0056)
    board.SCHEMA_V13,  # 55. board_issue_groups.repository: the repository an issue group reads, the default one when empty (ADR 0056)
    card.SCHEMA_V12,  # 56. card_pause: a card put aside by the Director, since when, why, and what was held for its handler (ADR 0059)
    artifact.SCHEMA_V1,  # 57. artifacts: a row per deposit, known by its owner and its place in the owner's journal (ADR 0060)
    card.SCHEMA_V13,  # 58. the cards' deposits so far copied into artifacts, their lines kept as they are (ADR 0060, D9)
    session.SCHEMA_V11,  # 59. a run's cost is its own: sessions.cost_base_usd, session_model_base; the costs so far rewritten as deltas
    journal.SCHEMA_V1,  # 60. journal: a line per row, owned by an opaque `<kind>:<ref>`, one sequence of places, never rewritten (ADR 0062)
    card.SCHEMA_V14,  # 61. the cards' journals handed to journal, every line at its place; card_journal dropped (ADR 0062)
    board.SCHEMA_V14,  # 62. the boards' journals handed to journal, owned by `board:<id>`, with no state; board_journal dropped (ADR 0065, D7)
    card.SCHEMA_V15,  # 63. card_told: what the pass told about a card, once per entry, in one table; card_in_line, card_stage_told, card_watch_told copied
    card.SCHEMA_V16,  # 64. card_in_line, card_stage_told, card_watch_told dropped: card_told holds what they held
    journal.SCHEMA_V2,  # 65. a journal may be purged with its deleted owner, announced to the trigger by journal_purged
    LANES_DROPPED,  # 66. lanes, lane_journal, lane_cards dropped: the lanes are gone
    session.SCHEMA_V12,  # 67. messages.lead: how much of a body is the instructions its start put before the text
    card.SCHEMA_V17,  # 68. cards.parent: the card a card was born of by a split, fixed at birth (ADR 0069)
    queue.SCHEMA_V5,  # 69. jobs.mem_limit_mib, peak_mib, stopped_by: a job's memory limit, its peak and why the queue stopped it (ADR 0052, D9)
    queue.SCHEMA_V6,  # 70. queue_ceilings.mem_mib: the memory limit the Director sets for the jobs queued next (ADR 0052, D9)
    session.SCHEMA_V13,  # 71. runs.expects and runs.missing: the tools a run's owner expected of it, and those its init lacked
    card.SCHEMA_V18,  # 72. card_off: what this machine switched off, a routine, the watch, a stage steward; card_routine_off copied
    card.SCHEMA_V19,  # 73. card_routine_off dropped: card_off holds what it held
    queue.SCHEMA_V7,  # 74. jobs.detached and jobs.told_at: a detached job's end is told to its owner, once (ADR 0052)
    card.SCHEMA_V20,  # 75. the card's orchestrator is its handler: the role `card-orchestrator` of assignments and sessions becomes `card-handler` (ADR 0073)
    board.SCHEMA_V15,  # 76. the four posts are stewards: the roles of the four posts and the names the core composed for their conversations (ADR 0074)
    runtime.SCHEMA_V2,  # 77. debussy_engine: the Debussy that serves the ledger, its root, version and commit (card 77)
    session.SCHEMA_V14,  # 78. runs.debussy: the Debussy that launched a run, its version and commit (card 77)
    agent.SCHEMA_V9,  # 79. assignments.thread: what its owner gave an assignment to hold, filled from the names it had (ADR 0076, H6)
    ids.SCHEMA_V1,  # 80. ids: the ids the system emitted, each with its kind (ADR 0076, D5)
    ids.SCHEMA_V2,  # 81. id_rekey: an emitted id drawn for each board and agent the ledger cites, but those already emitted (ADR 0076, H8)
    REKEYED,  # 82. the ledger rewritten under them: owners and keys, the journal in place, its content never (ADR 0076, H7; ADR 0062 amended)
    agent.SCHEMA_V10,  # 83. assignments.read_only: an assignment born read-only stays so at every launch (ADR 0079)
    queue.SCHEMA_V8,  # 84. jobs.label: a few words that say what a job is for, null for the jobs born before
    session.SCHEMA_V15,  # 85. runs_live, runs_started, messages_session: the live runs, a period's spend and a session's messages read by an index
    queue.SCHEMA_V9,  # 86. jobs_state, jobs_untold: the line and the detached jobs not told read by an index, not every job that ever ran
    card.SCHEMA_V21,  # 87. cards.brief_files: the files a card is created with, kept in its media (ADR 0080)
    queue.SCHEMA_V10,  # 88. queue_ceilings.paused_at: since when the Director holds the line (ADR 0052, amended)
    queue.SCHEMA_V11,  # 89. jobs.owner_name, owner_where: who a job is for, as a person reads it, copied at its deposit (ADR 0052, card 88)
    session.SCHEMA_V16,  # 90. messages_sender: the messages a session sent read by an index (card 97)
    host.SCHEMA_V2,  # 91. host_samples.cpu_c, nvme_c, pressure: the hottest CPU and NVMe and the thermal pressure of a sample (card 107)
    account.SCHEMA_V4,  # 92. quota_pace: the pace the Director asks of the quota, a mode on a window (card 109)
    session.SCHEMA_V17,  # 93. sessions.kit: what a session is given to run on, in no harness's words; `args` no longer written (ADR 0083)
    agent.SCHEMA_V11,  # 94. assignments.kit: what an assignment was given at its birth, in no harness's words; `args` no longer written (ADR 0083)
    session.SCHEMA_V18,  # 95. sessions.harness and native: the harness a session runs on, fixed at its birth, and the id it gave the session (ADR 0090)
    session.SCHEMA_V19,  # 96. run_skills: the skills a run called, kept once its stream was read after its end (card 113)
    queue.SCHEMA_V12,  # 97. jobs_owner: the jobs of a card's sessions read by an index, for its timeline (card 108)
    journal.SCHEMA_V3,  # 98. journal_kind: the lines of some kinds read by an index, a page filtered by kind (ADR 0070, D3; card 116)
    agent.SCHEMA_V12,  # 99. assignments.outcome: how a conversation was closed, done or dropped (ADR 0092, card 125)
    card.SCHEMA_V22,  # 100. cards.learns: the agent a card makes learn, fixed at its birth (card 168)
    agent.SCHEMA_V13,  # 101. agent_proposals dropped: an agent learns through a card of the instance's own board (card 168)
    session.SCHEMA_V20,  # 102. runs.servers and run_servers: what a run said of each MCP server, kept at its end (card 185)
    runtime.SCHEMA_V3,  # 103. instance_mode dropped: the dev mode is gone (ADR 0064 D2, card 190)
    agent.SCHEMA_V14,  # 104. assignments_role: an agent's assignments found by its role, for the delegations counted by partner (card 194)
    session.SCHEMA_V21,  # 105. runs.instructions, runs.resumed and instructions: the text each run was given, kept once by fingerprint, and whether it resumed (card 199)
    card.SCHEMA_V23,  # 106. cards.asked_from: where a request for an evolution was asked from, fixed at birth; a learning card gets `agent:<id>` (ADR 0101, card 206)
    session.SCHEMA_V22,  # 107. sessions.hold_code, hold_why, hold_at: the last verdict of the barriers over a message that waits, kept to say why a card waits (card 227, T7a-1)
    session.SCHEMA_V23,  # 108. runs.token_hash: the SHA-256 of a run's token, kept for the one who will check it, never the token (card 221)
    card.SCHEMA_V24,  # 109. cards.director: the login of a card's Director, fixed at birth, empty for a shared card (ADR 0102, card 222)
    runners.SCHEMA_V1,  # 110. runners: the places where runs happen, the Hub's own first (shared work, ADR 0106, card 248)
    session.SCHEMA_V24,  # 111. sessions.runner: the runner a session is born at, fixed at its birth, `''` the Hub's; the index counts a runner's sessions (ADR 0106, card 248)
    board.SCHEMA_V16,  # 112. board_routine_off: the routines a board switched off, Board's since it runs them (ADR 0065, D5); the `routine:` rows of card_off taken over
    session.SCHEMA_V25,  # 113. session_ceilings per runner: its key, the one row the Hub's, each setting signed (ADR 0106, D5, card 225)
    card.SCHEMA_V25,  # 114. cards.theme: the subject of the product a card moved forward, one short line, empty for the cards before it (ADR 0111, card 280)
    board.SCHEMA_V17,  # 115. board_hidden: the boards a Director hid from their own sidebar, by login; only the hidden ones are kept (card 287)
    plan.SCHEMA_V1,  # 116. plan_intakes, plan_definition: the ideas taken into the plan and sorted, the horizons' last valid definition (ADR 0110, card 265)
    plan.SCHEMA_V2,  # 117. plan_features, plan_blocks, plan_intakes.feature: the features that gather intakes under a destination, and the dependencies' table (ADR 0110, card 265)
    plan.SCHEMA_V3,  # 118. plan_releases, plan_features.release: the releases that gather features, ordered, delivered by the Director (ADR 0110, card 265)
    account.SCHEMA_V5,  # 119. quota_probe, quota_samples rebuilt with a harness: the rows they held are `claude`'s (card 286)
    runners.SCHEMA_V2,  # 120. orders: what a runner is told to do, given in order, taken once under a secret kept as a hash, ended once (ADR 0106, card 300)
    agent.SCHEMA_V15,  # 121. assignments.runner: the runner an agent is born at, kept for its sessions and its delegations, `''` the Hub's (ADR 0106, card 300)
    session.SCHEMA_V26,  # 122. runs.tools, run_tools: what each run called of each MCP server's tools, kept with its end, and whether it kept the detail (ADR 0098, D11, card 307)
    card.SCHEMA_V26,  # 123. cards.tuning: what a card asked of its handler's agent at its creation, the values chosen alone as JSON, empty for the cards before it (ADR 0115, card 353)
    board.SCHEMA_V18,  # 124. board_post_off: the stewards' posts a board switched off, Board's since it runs them; the rows of card_off that are no routine's taken over (card 410, T1)
    card.SCHEMA_V27,  # 125. card_off dropped: its rows are Board's (card 410, T1)
    board.SCHEMA_V19,  # 126. board_told: what Board's stewards were told of its cards, once per entry; the `stage` rows of card_told taken over (card 410, T2)
    card.SCHEMA_V28,  # 127. the `stage` rows of card_told dropped: they are Board's (card 410, T2)
    board.SCHEMA_V20,  # 128. board_watch and the `watch` and `target-*` proofs in board_told: the task stewards' memory, taken over from Card (card 410, T3)
    card.SCHEMA_V29,  # 129. the `watch` and `target-*` rows of card_told and card_watch dropped: they are Board's (card 410, T3)
    plan.SCHEMA_V4,  # 130. plan_intakes.addressee: the login of the Director an intake's card is born in the name of, empty for whoever arms it (card 424)
    card.SCHEMA_V30,  # 131. cards.pull: the pull request a card takes up, `owner/name#42`; empty for any other (card 442)
    board.SCHEMA_V21,  # 132. board_issue_groups.kind, labels: a group reads pull requests by their labels as well as issues (card 442, T4)
    session.SCHEMA_V27,  # 133. runs.sleep_cut: 1 when the machine's sleep cut the run, kept with its end, 0 for the runs before it (card 466, T1)
    account.SCHEMA_V6,  # 134. account_providers, account_seed: the providers an instance has added, and the mark of a ledger that had served before them (card 463, T3a)
    card.SCHEMA_V31,  # 135. card_follow: who follows whom, and the position of the followed card at the last message told (card 531)
    board.SCHEMA_V22,  # 136. board_lots: the lots a board declares, release targets kept by the ledger like its issue groups (card 568, T1)
    card.SCHEMA_V32,  # 137. cards.lot: the name of the lot of its board that carries a card, empty for the cards before it (card 568, T2)
)


def open_ledger(path: Path | str, *, migrate: bool = False) -> Ledger:
    """The ledger at `path`: created at `MIGRATIONS` if new, refused if behind them unless `migrate` (only `build.init_ledger`, which
    `debussy start` calls while the instance is down). `:memory:` is a private one, for a test."""
    return Ledger(path, MIGRATIONS, migrate=migrate)
