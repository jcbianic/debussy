// The pile of the Home's panel: the threads the Director steps through (↑ ↓) once the panel is open on one. A pure model, held by `useThreadPile`. The pile is the list seen
// when the panel opened, frozen: a reply or a new sort moves no thread in it. It holds keys, never positions: `at` is the thread shown.
import { homeOpensInPanel, type HomeThread } from "./home.ts";

export interface ThreadPile {
  rows: readonly string[];
  out: readonly string[];
  at: string | null;
  tally: { done: number; dropped: number; replied: readonly string[] };
}

export interface PilePlace { at: number; of: number; prev: string | null; next: string | null }

export const pileOpen = (rows: readonly Pick<HomeThread, "key">[], at: string): ThreadPile => ({ rows: rows.map((r) => r.key), out: [], at, tally: { done: 0, dropped: 0, replied: [] } });

export const pileSuite = (pile: ThreadPile, known: ReadonlyMap<string, HomeThread>): string[] =>
  pile.rows.filter((key) => { const th = known.get(key); return !pile.out.includes(key) && !!th && homeOpensInPanel(th); });

export function pilePlace(suite: readonly string[], at: string): PilePlace | null {
  const i = suite.indexOf(at);
  return i < 0 ? null : { at: i + 1, of: suite.length, prev: suite[i - 1] ?? null, next: suite[i + 1] ?? null };
}

export function pileStep(suite: readonly string[], at: string | null, step: 1 | -1): string | null {
  if (at === null) return step === -1 ? suite[suite.length - 1] ?? null : null;
  const i = suite.indexOf(at);
  return suite[i + step] ?? at;
}

export function pileClose(pile: ThreadPile, suite: readonly string[], key: string, outcome: "done" | "dropped"): ThreadPile {
  const tally = { ...pile.tally, [outcome]: pile.tally[outcome] + 1 };
  return { ...pile, out: [...pile.out, key], tally, at: pile.at === key ? suite[suite.indexOf(key) + 1] ?? null : pile.at };
}

export const pileReplied = (pile: ThreadPile, key: string): ThreadPile =>
  pile.tally.replied.includes(key) ? pile : { ...pile, tally: { ...pile.tally, replied: [...pile.tally.replied, key] } };

export function pileArrive(pile: ThreadPile, view: readonly string[], known: ReadonlyMap<string, HomeThread>): ThreadPile {
  const fresh = view.filter((key) => !pile.rows.includes(key));
  if (!fresh.length) return pile;
  const next = { ...pile, rows: [...pile.rows, ...fresh] };
  return pile.at === null ? { ...next, at: fresh.find((key) => { const th = known.get(key); return !!th && homeOpensInPanel(th); }) ?? null } : next;
}
