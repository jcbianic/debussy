// The threads of the Formatted view that sit in the sheet's right margin (CSS decides when: `position: absolute`, from 940 px of sheet), each level with
// its passage and pushed down so as not to cover the one before. Named like `trackCardTextSelection`: a DOM util of the card layer, not a composable
// with effects, which a presenter does not make. The CSS puts a thread under its line by itself (its static position), so the server's render never moves text.

const GAP = 8;   // px between two notes of the margin

/** Where each note goes: level with its block (`wants`), or under the note before it (`heights`) and the gap, whichever is lower. In document order. */
export function cardMarginStack(wants: readonly number[], heights: readonly number[], gap: number): number[] {
  const tops: number[] = [];
  wants.forEach((want, i) => tops.push(i ? Math.max(want, tops[i - 1]! + heights[i - 1]! + gap) : want));
  return tops;
}

/** Lays the margin notes of `root`'s table out now and whenever the table, a note or the list of rows changes. Returns what stops it. */
export function trackCardMarginNotes(root: HTMLElement): () => void {
  const table = root.querySelector<HTMLElement>(".source__table");
  if (!table || typeof ResizeObserver === "undefined") return () => {};
  let frame = 0;
  const layout = () => {
    frame = 0;
    const insets = [...table.querySelectorAll<HTMLElement>(":scope > .source__inset")].filter((n) => getComputedStyle(n).position === "absolute");
    const origin = table.getBoundingClientRect().top;
    const wants = insets.map((n) => (n.previousElementSibling?.getBoundingClientRect().top ?? origin) - origin);
    const heights = insets.map((n) => n.offsetHeight);
    const tops = cardMarginStack(wants, heights, GAP);
    insets.forEach((n, i) => { const top = `${tops[i]}px`; if (n.style.top !== top) n.style.top = top; });
    const rows = [...table.children].filter((n) => !insets.includes(n as HTMLElement));
    const natural = rows.length ? rows[rows.length - 1]!.getBoundingClientRect().bottom - origin : 0;
    const needed = insets.length ? tops[tops.length - 1]! + heights[heights.length - 1]! : 0;
    const min = needed > natural ? `${Math.ceil(needed)}px` : "";
    if (table.style.minHeight !== min) table.style.minHeight = min;
  };
  const soon = () => { if (!frame) frame = requestAnimationFrame(layout); };
  const resize = new ResizeObserver(soon);
  const watch = () => { resize.disconnect(); resize.observe(table); table.querySelectorAll(":scope > .source__inset").forEach((n) => resize.observe(n)); };
  const mutation = new MutationObserver(() => { watch(); soon(); });
  mutation.observe(table, { childList: true });
  watch();
  layout();
  return () => { resize.disconnect(); mutation.disconnect(); if (frame) cancelAnimationFrame(frame); table.style.minHeight = ""; };
}
