// What the Director has read of a card's Diff (card 201, T2): a file is seen while its lines and counts are those it was seen with. Pure: the fingerprint
// and the format of what the browser keeps (path → fingerprint) are this file's alone.
import type { CardChange } from "./cards.ts";

export type CardDiffSeen = Readonly<Record<string, string>>;

/** Where a card's seen files are kept. */
export const cardDiffSeenStore = (card: string) => `debussy:card:${card}:diff-seen`;

/** The file as read: every line's type and text, its counts (which go past the cut) and whether it was cut. FNV-1a, 32 bits, in base 36. */
function fingerprint(c: CardChange): string {
  let h = 0x811c9dc5;
  for (const ch of `${c.added}\u0000${c.removed}\u0000${c.truncated}\u0000${c.rows.map((r) => `${r.kind}\u0001${r.text}`).join("\u0002")}`) {
    h = Math.imul(h ^ ch.charCodeAt(0), 0x01000193) >>> 0;
  }
  return h.toString(36);
}

/** What was kept; unreadable, or not a record, is nothing seen, and a value that is not a string is dropped. */
export function cardDiffSeenRead(raw: string | null): CardDiffSeen {
  if (!raw) return {};
  try {
    const v: unknown = JSON.parse(raw);
    if (!v || typeof v !== "object" || Array.isArray(v)) return {};
    return Object.fromEntries(Object.entries(v).filter((e): e is [string, string] => typeof e[1] === "string"));
  } catch { return {}; }
}

/** What a file is kept under: its path on the default read (the marks kept before card 319 stay), `pull|path` on a pull request the Director chose. */
const seenKey = (c: CardChange) => (c.pull ? `${c.pull}|${c.path}` : c.path);

export const cardDiffIsSeen = (seen: CardDiffSeen, c: CardChange): boolean => seen[seenKey(c)] === fingerprint(c);

/** The seen files with this one marked (`on`) or unmarked. */
export function cardDiffSeenWith(seen: CardDiffSeen, c: CardChange, on: boolean): CardDiffSeen {
  const { [seenKey(c)]: _, ...rest } = seen;
  return on ? { ...rest, [seenKey(c)]: fingerprint(c) } : rest;
}

/** How many of the files are seen as they are now. */
export const cardDiffSeenCount = (files: readonly CardChange[], seen: CardDiffSeen): number => files.filter((c) => cardDiffIsSeen(seen, c)).length;

/** Every file is seen: with no file, there is nothing to have seen. */
export const cardDiffSeenAll = (files: readonly CardChange[], seen: CardDiffSeen): boolean => files.length > 0 && cardDiffSeenCount(files, seen) === files.length;
