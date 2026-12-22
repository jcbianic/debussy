import type { Tone } from "~/utils/tone";
import type { ChangeView, ContextView } from "./sessions.ts";

/** The tint of how full the context is: the brick judges it (`level`), this only maps it to a tone. */
export const contextTone = (level: ContextView["level"]): Tone => (level === "unknown" ? "neutral" : level);

export const changeTotals = (changes: readonly ChangeView[]) => ({
  files: changes.length,
  added: changes.reduce((t, c) => t + c.added, 0),
  removed: changes.reduce((t, c) => t + c.removed, 0),
});

export function splitPath(path: string): { name: string; dir: string } {
  const i = path.lastIndexOf("/");
  return i < 0 ? { name: path, dir: "" } : { name: path.slice(i + 1), dir: path.slice(0, i) };
}
