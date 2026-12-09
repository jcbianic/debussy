# Whole plugins in an agent's session: several `--plugin-dir` (card 427, T0)

Tried for real with Claude Code 2.1.339, headless (`-p --output-format stream-json --verbose`), model `haiku`, the instance's
`CLAUDE_CONFIG_DIR` (login works), `--setting-sources ""`, `--permission-mode bypassPermissions`, in a throwaway folder
(`/tmp/t0/work`, one `a.html`). Same method as `skills-isolation.md`.

Plugins used (all passed whole, by folder, nothing translated):

| Plugin | What it is |
|---|---|
| `debussy` | stand-in for the assembled plugin: one skill `ping`, no hooks |
| `impeccable` | the real `plugin/` folder of `pbakaus/impeccable`, exported at `160d91b474822861cdc0613f3d5d65738c2d97ac` (v4.13.1): 1 skill, 3 hooks (SessionStart, PostToolUse `Edit\|Write`, Stop), 5 agents |
| `second` | minimal: 1 skill `hello`, 3 hooks that append to a log file; the SessionStart one also writes a file inside its own folder |
| `other` | a second plugin whose manifest says `name: second` (M8) |
| `dup` | a plugin whose manifest says `name: debussy`, with one hook (M8) |

Reference launch (`run.sh`, the prompt asks for one `Edit` of `a.html`):

```
claude -p "$PROMPT" --output-format stream-json --verbose --setting-sources "" \
  --agents '{"x":{"description":"test agent","prompt":"You are a terse test agent. Do exactly what is asked."}}' --agent x \
  --permission-mode bypassPermissions --model haiku [--include-hook-events] \
  --plugin-dir debussy --plugin-dir impeccable --plugin-dir second
```

Verdict words: **measured** (seen in a run), **read** (from the code or the help, not run), **not measured**.

## Gate

| # | Verdict | Result |
|---|---|---|
| M1 | **measured: GO** | Several `--plugin-dir` are accepted. `init.plugins` lists `debussy`, `impeccable`, `second` (each `source: <name>@inline`, `path` = the folder given, `version` from its manifest), after no builtin of ours. |
| M2 | **measured: GO** | Under `--setting-sources ""`, the hooks of a plugin run: SessionStart, PostToolUse after an `Edit`, Stop, for `second` **and** for `impeccable` (its PostToolUse answers `additionalContext: "[impeccable@1] Design hook scanned /tmp/t0/work/a.html. No deterministic design-quality issues found…"`). |

M1 and M2 pass: nothing blocks T1.

## The rest

| # | Verdict | Result | What depends on it |
|---|---|---|---|
| M3 | **measured** | By default the stream carries the hook events of **SessionStart only** (`hook_started` / `hook_response`). PostToolUse and Stop appear only with `--include-hook-events` (`claude --help`: "Include all hook lifecycle events"; needs `--output-format stream-json`). Events carry `hook_id`, `hook_name` (`PostToolUse:Edit`), `hook_event`, `outcome`, `exit_code`, `stdout`, `stderr`. **They do not name the plugin**: the output (`[impeccable@1]`) is the only clue. | T2: a kit with a plugin must pass `--include-hook-events` for criterion 3 to be seen in the stream. A `test_a_kit_with_a_plugin_asks_the_stream_for_its_hook_events` is justified. |
| M4 | **measured** | Every run above defines the main agent with `--agents` + `--agent x`: the hooks of the three plugins ran (PostToolUse after the `Edit`, Stop at the end). | criterion 3 holds for a restricted agent |
| M5 | **measured** (path and write), **not measured** (cold start) | `${CLAUDE_PLUGIN_ROOT}` resolves to the folder given to `--plugin-dir`, as is (`root=/tmp/t0/plugins/second`; the `impeccable` hook finds `skills/impeccable/scripts/impeccable` under it). **A hook can write inside that folder**: the `second` SessionStart hook created `written-by-hook.txt` there (3 files before, 4 after). The impeccable hooks alone did not: fingerprint of its 71 files identical before and after a run. That run used the engine already installed in `~/.impeccable/bin/0.1.36`; the folder has no `bin/` (the export is from git). A cold machine, where the launcher downloads the engine, was not run. | A4 holds for a plugin that does not write; the risk "a hook writes in the pinned folder" is **real in principle** (one probe did). Keep the fallback of the plan (a copy per content) in mind, and note that the pinned folder is shared by every agent that installs the plugin. |
| M6 | **measured** | `--resume <id>` without `--plugin-dir`: `init.plugins` has no inline plugin, no skill, no agent, no hook. `--resume <id>` **with** the same three `--plugin-dir`: all three plugins, their skills, agents and hooks are back (SessionStart, PostToolUse, Stop all ran). So plugins are **not** kept in the session: every launch, including a resume, must pass them again. | T2: the Kit is rebuilt for every run, which it already is; no change, but it is now a measured requirement. |
| M7 | **measured** | `init.agents` lists `impeccable:impeccable-asset-producer`, `…-documenter`, `…-finish-reviewer`, `…-manual-edit-applier`, `…-motion-reviewer` (5, namespaced). `init.skills` and `slash_commands` list `impeccable:impeccable`. | criterion 8; the `Agent` tool is still the Director's decision (the `init.tools` of the agent `x` shows `Task`, not `Agent`: not tried further) |
| M8 | **measured** | Two plugins with the same `name`: **both load, no error, no warning**. `init.plugins` has two entries named `second` (their paths differ), and their skills merge in one namespace (`second:hello`, `second:o`). Same for a second plugin named `debussy`: two `debussy` entries, `debussy:ping` and `debussy:dskill`, and the hook of the duplicate **ran**. The instance hooks given by `--settings '{"hooks":…}'` still ran in both runs. Two skills with the same name in the same namespace: **not measured**. | A3: the harness does not refuse anything, so the refusal of the name `debussy` (and of a name the catalogue holds) is ours alone. |
| M9 | **measured** (warm), **not measured** (cold) | Hook duration, `hook_started` to `hook_response`, with the engine installed: impeccable PostToolUse 62 ms and 40 ms; the other of each pair (the `second` one) 34 and 16 ms; Stop pairs 42/71 and 29/52 ms (the impeccable one is attributed by being the slower one, **read**, since the event does not name its plugin). The launcher by hand, three runs: 48, 34, 42 ms. Far under the 5 s and 30 s timeouts. The first run on a machine without the engine (download, checksum) was not run. | risk "Time": a first figure, warm only. The first card of Chopin gives the real one (`debussy timing top`). |

## Other things seen

- The skill of a plugin is called `<plugin>:<skill>`: `impeccable:impeccable`, so `bare()` has to cut the plugin name (A6).
- With the plugins, `init.agents` also holds `claude`, `Explore`, `general-purpose`, `Plan`, `statusline-setup`, `web-fetch`: bundled, not ours.
- `init.plugins` also lists the Claude Code builtins (`cc-plugin-*@builtin`, `path: builtin`): anything that reads that list must keep
  only `source` ending in `@inline`.
- Not run: the `impeccable` skill itself, so the answer `MANUAL_DETECTOR_REQUIRED` (criterion 3) is **not measured**; only the hook is.
  The demo on medicis settles it.
- `parse_stream` (`debussy.session.stream`) reads the recorded stream, hook events included, without error.

## Recorded stream

`core/domain/tests/fixtures/claude/plugins/two-plugins-init-and-hooks.jsonl`: the run of M3 (`--include-hook-events`, three plugins,
agent `x`, one `Edit`), 23 lines: the `init` with the three plugins, 5 agents and the namespaced skills, then the hook events
of SessionStart, PostToolUse and Stop (two each), then the `Edit` and the result. Cleaned of the account's connectors
(`mcp__*` tools, `mcp_servers`), of the memory path and of the socket path; nothing else touched.
