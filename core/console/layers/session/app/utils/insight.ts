// What a session's rail shows of what the runs did, without Vue or Nuxt: the context's level, the totals of the files changed. Tested by `pnpm
// test`.
import type { Tone } from "~/utils/tone";
import type { ChangeView, ContextView } from "./sessions.ts";

/** The tint of how full the context is: the brick judges it (`level`), this only maps it to a tone. */
export const contextTone = (level: ContextView["level"]): Tone => (level === "unknown" ? "neutral" : level);

/** What the runs changed, in all: the files, the lines added, the lines removed. */
export const changeTotals = (changes: readonly ChangeView[]) => ({
  files: changes.length,
  added: changes.reduce((t, c) => t + c.added, 0),
  removed: changes.reduce((t, c) => t + c.removed, 0),
});

/** A file's name and its folder, to show them one under the other. */
export function splitPath(path: string): { name: string; dir: string } {
  const i = path.lastIndexOf("/");
  return i < 0 ? { name: path, dir: "" } : { name: path.slice(i + 1), dir: path.slice(0, i) };
}
