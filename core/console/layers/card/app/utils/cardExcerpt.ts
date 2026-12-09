// The words a Director selected, found again in the text of a unit, without Vue or the DOM: the page that draws them (`ArtifactSource`) turns the bounds into a highlight. Tested by `pnpm test`.

/** The bounds `[start, end)` of `excerpt` in `text`, as `text` writes it: runs of white space count as one on both sides, so a selection that crossed a line or a block is found again;
 *  `null` when the text does not hold it (the words changed, or the unit is not the one it was made on). */
export function cardExcerptSpan(text: string, excerpt: string): { start: number; end: number } | null {
  const want = excerpt.trim().replace(/\s+/g, " ");
  if (!want) return null;
  const squashed: string[] = [];
  const at: number[] = [];   // the index in `text` of each character of `squashed`
  for (let i = 0; i < text.length; i++) {
    const blank = /\s/.test(text[i]!);
    if (blank && squashed.at(-1) === " ") continue;
    squashed.push(blank ? " " : text[i]!);
    at.push(i);
  }
  const found = squashed.join("").indexOf(want);
  if (found < 0) return null;
  return { start: at[found]!, end: at[found + want.length - 1]! + 1 };
}
