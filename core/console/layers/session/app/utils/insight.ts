// What a session's rail shows of what the runs did, without Vue or Nuxt: the context's level, the totals of the files changed. Tested by `pnpm
// test`.
import type { Tone } from "~/utils/tone";
import type { ChangeView, ContextView } from "./sessions.ts";

/** How full the context is, from 0 to 1 (beyond the window: 1). */
export const contextShare = (c: ContextView) => (c.window > 0 ? Math.min(1, c.used / c.window) : 0);

/** The tint of how full it is: calm up to 70 %, to watch up to 85 %, beyond it will have to compact or finish. */
export const contextTone = (share: number): Tone => (share >= 0.85 ? "bad" : share >= 0.7 ? "warn" : "ok");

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
