// Where the Director reads in the Home's list: the conversations drawn, in the order they are drawn (`useThreadHold` keeps it still while one is read), stepped through one by one.
// A pure model, held by `useThreadPile`. It holds keys, never positions.
import { homeOpensInPanel, type HomeThreadGroup } from "./home.ts";

export interface PilePlace { at: number; of: number; prev: string | null; next: string | null }

/** The conversations the list draws: a card opens on its page, and a folded group draws none. */
export const pileShown = (groups: readonly HomeThreadGroup[], folded: readonly string[]): string[] =>
  groups.filter((g) => !folded.includes(g.key)).flatMap((g) => g.rows).filter(homeOpensInPanel).map((r) => r.key);

/** What is stepped through: those drawn, less those closed while reading (`out`). The one read (`at`) is in it, after the one it followed in the last suite (`seen`); `seen` null: it is apart, a filter started again without it. */
export function pileSuite(shown: readonly string[], out: ReadonlySet<string>, at: string | null, seen: readonly string[] | null): string[] {
  const suite = shown.filter((k) => k === at || !out.has(k));
  if (at === null || seen === null || suite.includes(at)) return suite;
  const before = seen.slice(0, Math.max(0, seen.indexOf(at))).reverse().find((k) => suite.includes(k));
  suite.splice(before === undefined ? 0 : suite.indexOf(before) + 1, 0, at);
  return suite;
}

/** `at` 0: the one read is apart from the suite, whose first is the way in. */
export function pilePlace(suite: readonly string[], at: string): PilePlace {
  const i = suite.indexOf(at);
  return { at: i + 1, of: suite.length, prev: i > 0 ? suite[i - 1]! : null, next: suite[i + 1] ?? null };
}
