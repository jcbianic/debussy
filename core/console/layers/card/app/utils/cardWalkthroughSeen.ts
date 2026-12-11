// What the Director has re-read of a card's walkthrough (card 458, T5): a step is read while its text and the rows its anchors designate are those it was read with. Pure: the
// fingerprint and the format of what the browser keeps (the list of fingerprints, not a step's index: a step inserted or moved unchecks no other) are this file's alone.
import type { CardWalkStep } from "./cardWalkthrough.ts";

/** The fingerprints of the steps read. */
export type CardWalkSeen = readonly string[];

const MAX = 40;   // the steps a walkthrough holds: what is kept stays within it

/** Where a card's read steps are kept. */
export const cardWalkthroughSeenStore = (card: string) => `debussy:card:${card}:walk-seen`;

/** The step as read: its title, why and attention, and for each anchor its place, its state and the kind and text of the rows it designates (not the hunk around). FNV-1a, 32 bits, in base 36. */
function fingerprint(s: CardWalkStep): string {
  const anchors = s.anchors.map((a) => [a.path, a.side, a.line, a.end, a.state, ...a.rows.map((r) => `${r.kind}\u0001${r.text}`)].join("\u0001")).join("\u0002");
  const contexts = s.contexts.map((c) => [c.path, c.line, c.end, c.body].join("\u0001")).join("\u0002");
  let h = 0x811c9dc5;
  for (const ch of [s.title, s.why, s.attention, anchors, contexts].join("\u0000")) h = Math.imul(h ^ ch.charCodeAt(0), 0x01000193) >>> 0;
  return h.toString(36);
}

/** What was kept; unreadable, or not a list, is nothing read, and what is not a string is dropped. */
export function cardWalkSeenRead(raw: string | null): CardWalkSeen {
  if (!raw) return [];
  try {
    const v: unknown = JSON.parse(raw);
    return Array.isArray(v) ? v.filter((x): x is string => typeof x === "string").slice(0, MAX) : [];
  } catch { return []; }
}

export const cardWalkIsSeen = (seen: CardWalkSeen, s: CardWalkStep): boolean => seen.includes(fingerprint(s));

/** The steps read, with the step `i` of `steps` marked (`on`) or unmarked. The fingerprints no step displayed matches are kept (the diff not read yet shows every anchor missing: those checks come back with it), the newest within `MAX`. */
export const cardWalkSeenWith = (seen: CardWalkSeen, steps: readonly CardWalkStep[], i: number, on: boolean): CardWalkSeen => {
  const shown = steps.map(fingerprint);
  const rest = seen.filter((f) => !shown.includes(f));
  return [...rest, ...shown.filter((f, k) => (k === i ? on : seen.includes(f)))].slice(-MAX);
};

/** How many of the steps are read as they are now. */
export const cardWalkSeenCount = (steps: readonly CardWalkStep[], seen: CardWalkSeen): number => steps.filter((s) => cardWalkIsSeen(seen, s)).length;
