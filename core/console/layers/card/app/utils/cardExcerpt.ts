// The words a Director selected, found again in the text of a unit, without Vue or the DOM: the page that draws them (`ArtifactSource`) turns the bounds into a highlight. Tested by `pnpm test`.
// Both ways live here, so that the rank a selection is sent with (`cardExcerptNth`) and the passage it is found again at (`cardExcerptSpan`) count the same.

/** `text` with runs of white space as one blank, and `at`: the index in `text` of each character of `squashed`. */
function squash(text: string): { squashed: string; at: number[] } {
  const chars: string[] = [];
  const at: number[] = [];
  for (let i = 0; i < text.length; i++) {
    const blank = /\s/.test(text[i]!);
    if (blank && chars.at(-1) === " ") continue;
    chars.push(blank ? " " : text[i]!);
    at.push(i);
  }
  return { squashed: chars.join(""), at };
}

/** The indexes in `squashed` where `want` occurs, the next search starting after the previous find: occurrences that overlap do not count. */
function occurrences(squashed: string, want: string): number[] {
  const found: number[] = [];
  for (let i = squashed.indexOf(want); i >= 0; i = squashed.indexOf(want, i + want.length)) found.push(i);
  return found;
}

const wanted = (excerpt: string) => excerpt.trim().replace(/\s+/g, " ");

/** The bounds `[start, end)` of the `nth` occurrence (from 1) of `excerpt` in `text`, as `text` writes it: runs of white space count as one on both sides, so a selection that crossed a line or a block is found again;
 *  `null` when the text does not hold it (the words changed, the unit is not the one it was made on, or there are fewer than `nth` occurrences). */
export function cardExcerptSpan(text: string, excerpt: string, nth = 1): { start: number; end: number } | null {
  const want = wanted(excerpt);
  if (!want) return null;
  const { squashed, at } = squash(text);
  const found = occurrences(squashed, want)[nth - 1];
  if (found === undefined) return null;
  return { start: at[found]!, end: at[found + want.length - 1]! + 1 };
}

/** The rank (from 1) of the occurrence of `excerpt` in `text` a selection that starts at the index `from` of `text` is on: 1 plus the occurrences that begin before it. */
export function cardExcerptNth(text: string, excerpt: string, from: number): number {
  const want = wanted(excerpt);
  if (!want) return 1;
  const { squashed, at } = squash(text);
  return 1 + occurrences(squashed, want).filter((i) => at[i]! < from).length;
}
