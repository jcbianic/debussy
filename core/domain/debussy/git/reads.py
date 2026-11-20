"""reads: what a read-only agent may run (card 42, ADR 0075), as the patterns Claude Code takes for a tool: the commands that read a
repository, GitHub and Debussy, and none that writes. Kept here, the one place the core names a git command to anyone (ADR 0063): the
composition root hands them to Agent, which names none. Declared, not proven: under `bypassPermissions` a Bash pattern leaves Bash
whole (measured 2026-11-19), so these say what the agent is meant to run, and the brief of its conversation asks it to write nothing.
The `debussy` patterns are wildcards (`debussy * show *`): they name no brick, and cover every `show`, `list` and `journal` of the CLI."""

READS = (
    "Bash(git log *)",
    "Bash(git show *)",
    "Bash(git diff *)",
    "Bash(git status *)",
    "Bash(gh issue view *)",
    "Bash(gh pr view *)",
    "Bash(gh pr diff *)",
    "Bash(debussy * show *)",
    "Bash(debussy * list *)",
    "Bash(debussy * journal *)",
)
