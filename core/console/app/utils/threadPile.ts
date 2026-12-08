// The pile of the Home's panel: the threads the Director steps through (↑ ↓) once the panel is open on one. A pure model, held by `useThreadPile`. The pile is the list seen
// when the panel opened, frozen: a reply or a new sort moves no thread in it. It holds keys, never positions: `at` is the thread shown.
import { homeOpensInPanel, type HomeThread } from "./home.ts";

export interface ThreadPile {
  /** The keys of the list seen at the opening, of every type, in its order. */
  rows: readonly string[];
  /** The thread shown. */
  at: string;
}

export interface PilePlace { at: number; of: number; prev: string | null; next: string | null }

/** The pile opened on a thread, over the rows the list showed. */
export const pileOpen = (rows: readonly Pick<HomeThread, "key">[], at: string): ThreadPile => ({ rows: rows.map((r) => r.key), at });

/** What can be stepped through: the pile's threads that open in the panel and that the reads still know (a thread lost by a read is shown as it was last known). */
export const pileSuite = (pile: ThreadPile, known: ReadonlyMap<string, HomeThread>): string[] =>
  pile.rows.filter((key) => { const th = known.get(key); return !!th && homeOpensInPanel(th); });

/** Where a thread stands in the suite, counted from 1, and its neighbours; null when it is not in it. */
export function pilePlace(suite: readonly string[], at: string): PilePlace | null {
  const i = suite.indexOf(at);
  return i < 0 ? null : { at: i + 1, of: suite.length, prev: suite[i - 1] ?? null, next: suite[i + 1] ?? null };
}

/** The thread one step further (+1) or back (−1): the same one at an end. */
export const pileStep = (suite: readonly string[], at: string, step: 1 | -1): string => {
  const i = suite.indexOf(at);
  return suite[i + step] ?? at;
};
