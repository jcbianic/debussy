// The environment the e2e hands to `debussy start`: the shell's, less what ties Debussy to another checkout or instance (`DEBUSSY_*`, a session's, and `VIRTUAL_ENV`).
export function cleanEnv(shell) {
  return Object.fromEntries(Object.entries(shell).filter(([name]) => !name.startsWith("DEBUSSY_") && name !== "VIRTUAL_ENV"));
}

// The key the console's `meta` shortcuts answer to in the browser the e2e drives: ⌘ on macOS, Ctrl elsewhere.
export function metaKey(platform = process.platform) {
  return platform === "darwin" ? "Meta" : "Control";
}
