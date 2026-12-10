// Matching a typed query against a text, ignoring case and accents and forgiving a small typo, without Vue or Nuxt. Tested by `pnpm test`.

/** The text lowercased with its accents removed. */
export function fold(text: string): string {
  return text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

/** How many typos a query word of this length forgives: none up to 3 letters, one from 4 to 7, two beyond. */
export function allowedTypos(length: number): number {
  return length <= 3 ? 0 : length <= 7 ? 1 : 2;
}

/** The edit distance between two strings (a letter inserted, removed, substituted, or two neighbours swapped). */
export function distance(a: string, b: string): number {
  const rows: number[][] = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array<number>(b.length).fill(0)]);
  for (let j = 1; j <= b.length; j++) rows[0]![j] = j;
  for (let i = 1; i <= a.length; i++) {
    for (let j = 1; j <= b.length; j++) {
      const same = a[i - 1] === b[j - 1] ? 0 : 1;
      let d = Math.min(rows[i - 1]![j]! + 1, rows[i]![j - 1]! + 1, rows[i - 1]![j - 1]! + same);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d = Math.min(d, rows[i - 2]![j - 2]! + 1);
      rows[i]![j] = d;
    }
  }
  return rows[a.length]![b.length]!;
}

/** 0 when `text` has the query inside (case and accents ignored), 1 when only a typo away from one of its words (or the start of one), null otherwise. */
export function matchRank(text: string, query: string): 0 | 1 | null {
  const q = fold(query);
  const t = fold(text);
  if (t.includes(q)) return 0;
  const max = allowedTypos(q.length);
  if (!max) return null;
  for (const word of t.split(/[^\p{L}\p{N}]+/u)) {
    if (word && (distance(q, word) <= max || distance(q, word.slice(0, q.length)) <= max)) return 1;
  }
  return null;
}
