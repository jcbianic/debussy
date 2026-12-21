// Without Vue or the DOM. Both ways live here, so that the rank a selection is sent with (`cardExcerptNth`) and the passage it is found again at (`cardExcerptSpan`) count the same.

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

/** Occurrences that overlap do not count. */
function occurrences(squashed: string, want: string): number[] {
  const found: number[] = [];
  for (let i = squashed.indexOf(want); i >= 0; i = squashed.indexOf(want, i + want.length)) found.push(i);
  return found;
}

const wanted = (excerpt: string) => excerpt.trim().replace(/\s+/g, " ");

/** Runs of white space count as one on both sides, so a selection that crossed a line or a block is found again. */
export function cardExcerptSpan(text: string, excerpt: string, nth = 1): { start: number; end: number } | null {
  const want = wanted(excerpt);
  if (!want) return null;
  const { squashed, at } = squash(text);
  const found = occurrences(squashed, want)[nth - 1];
  if (found === undefined) return null;
  return { start: at[found]!, end: at[found + want.length - 1]! + 1 };
}

export function cardExcerptNth(text: string, excerpt: string, from: number): number {
  const want = wanted(excerpt);
  if (!want) return 1;
  const { squashed, at } = squash(text);
  return 1 + occurrences(squashed, want).filter((i) => at[i]! < from).length;
}
