# Skill isolation of an agent's session (card 2)

Tried for real with Claude Code 2.1.325, headless (`-p --output-format stream-json`), the instance's `CLAUDE_CONFIG_DIR`
(login works). The `init` message lists the skills the session sees; a `Skill` call proves which ones resolve.

| Launch | Repo `.claude/skills` | Instance/user skills and plugins | Injected plugin | Repo `CLAUDE.md` |
|---|---|---|---|---|
| default | seen | seen (account plugins) | n/a | loaded |
| `--setting-sources user` | gone | seen | seen | **gone** |
| `--setting-sources "" --plugin-dir P` | gone, `Skill repo-skill` -> Unknown skill | gone | `plugin:skill` seen and invoked | **gone** |
| same, nested `sub/.claude/skills` after reading a file there | not discovered | | | |
| `--setting-sources project` | seen | | | loaded |

- A plugin passed with `--plugin-dir` (a folder with `.claude-plugin/plugin.json` and `skills/<name>/SKILL.md`) is loaded and its
  skills are namespaced `<plugin>:<skill>`.
- Isolation is possible: `--setting-sources "" --plugin-dir <assembled plugin>`.
- Cost: the repo's skills and its `CLAUDE.md` hang on the same `project` source, so `CLAUDE.md` (and project settings, hooks)
  go too. The CLAUDE.md can be given back with `--append-system-prompt-file <repo>/CLAUDE.md` (tested: read by the session); `@imports`
  are not expanded that way, to be handled by the core (or the agent reads AGENTS.md itself).
- Not removable: Claude Code's bundled skills (`deep-research`, `verify`, `debug`, `code-review`, ...) stay listed; they are not the repo's.
  `--disallowedTools "Skill(x)"` can deny one by name.
- `--bare` also isolates but drops the login (OAuth): unusable.
