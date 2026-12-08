// The pile of the Home's panel: the threads the Director steps through (↑ ↓) once the panel is open on one. A pure model, held by `useThreadPile`. The pile is the list seen
// when the panel opened, frozen: a reply or a new sort moves no thread in it. It holds keys, never positions: `at` is the thread shown.
import { homeOpensInPanel, type HomeThread } from "./home.ts";

export interface ThreadPile {
  /** The keys of the list seen at the opening, of every type, in its order. */
  rows: readonly string[];
  /** The threads closed from the panel: they never come back in the suite. */
  out: readonly string[];
  /** The thread shown; null at the end of the pile. */
  at: string | null;
  /** What the Director did on the way, for the end of the pile. */
  tally: { done: number; dropped: number; replied: readonly string[] };
}

export interface PilePlace { at: number; of: number; prev: string | null; next: string | null }

/** The pile opened on a thread, over the rows the list showed. */
export const pileOpen = (rows: readonly Pick<HomeThread, "key">[], at: string): ThreadPile => ({ rows: rows.map((r) => r.key), out: [], at, tally: { done: 0, dropped: 0, replied: [] } });

/** What can be stepped through: the pile's threads that open in the panel and that the reads still know (a thread lost by a read is shown as it was last known), less the ones closed from the panel. */
export const pileSuite = (pile: ThreadPile, known: ReadonlyMap<string, HomeThread>): string[] =>
  pile.rows.filter((key) => { const th = known.get(key); return !pile.out.includes(key) && !!th && homeOpensInPanel(th); });

/** Where a thread stands in the suite, counted from 1, and its neighbours; null when it is not in it. */
export function pilePlace(suite: readonly string[], at: string): PilePlace | null {
  const i = suite.indexOf(at);
  return i < 0 ? null : { at: i + 1, of: suite.length, prev: suite[i - 1] ?? null, next: suite[i + 1] ?? null };
}

/** The thread one step further (+1) or back (−1): the same one at an end. From the end of the pile (null), back is the last thread left, and further stays at the end. */
export function pileStep(suite: readonly string[], at: string | null, step: 1 | -1): string | null {
  if (at === null) return step === -1 ? suite[suite.length - 1] ?? null : null;
  const i = suite.indexOf(at);
  return suite[i + step] ?? at;
}

/** A thread closed from the panel: it leaves the suite, and the one after it is shown (the end of the pile when it was the last). `suite` is the one before the closing. */
export function pileClose(pile: ThreadPile, suite: readonly string[], key: string, outcome: "done" | "dropped"): ThreadPile {
  const tally = { ...pile.tally, [outcome]: pile.tally[outcome] + 1 };
  return { ...pile, out: [...pile.out, key], tally, at: pile.at === key ? suite[suite.indexOf(key) + 1] ?? null : pile.at };
}

/** A reply sent in a thread, counted once for the tally. */
export const pileReplied = (pile: ThreadPile, key: string): ThreadPile =>
  pile.tally.replied.includes(key) ? pile : { ...pile, tally: { ...pile.tally, replied: [...pile.tally.replied, key] } };
