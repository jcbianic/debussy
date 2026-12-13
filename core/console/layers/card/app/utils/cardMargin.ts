// The threads of the Formatted view that sit in the sheet's right margin (CSS decides when: `position: absolute`, from 940 px of sheet) are each level with
// their passage and pushed down so as not to cover the one before: this is the arithmetic; `trackCardMarginNotes` (cardMarginNotes.ts) reads and writes the DOM.

/** Where each note goes: level with its block (`wants`), or under the note before it (`heights`) and the gap, whichever is lower. In document order. */
export function cardMarginStack(wants: readonly number[], heights: readonly number[], gap: number): number[] {
  const tops: number[] = [];
  wants.forEach((want, i) => tops.push(i ? Math.max(want, tops[i - 1]! + heights[i - 1]! + gap) : want));
  return tops;
}
