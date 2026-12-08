// The Changements view's rows, folded and marked, without Vue or Nuxt: what `cardRevisionFold` hides of the lines that did not change, and where the changed words of a pair cut the tokens `highlight` made. Tested by `pnpm test`.

/** What the fold reads of a row of the revision. */
type FoldRow = { kind: string; text: string };
/** A row kept (by its index in the rows), or a band of unchanged rows folded (`from` to `to`, both included): what it hides says `title`. */
export type CardRevisionItem = { row: number } | { fold: true; from: number; to: number; count: number; title: string | null };

const HEADING = /^#{1,6}\s+/;
const heading = (text: string) => (HEADING.test(text) ? text.replace(HEADING, "").trim() : null);

/** The rows to draw: those within `context` lines of a change stay, and a run of at least `least` others folds into a band. A band names the headings it hides (joined by « · »), else the section around it. */
export function cardRevisionFold(rows: readonly FoldRow[], { context, least }: { context: number; least: number }): CardRevisionItem[] {
  const near = rows.map(() => false);
  rows.forEach((r, i) => {
    if (r.kind === "ctx") return;
    for (let k = Math.max(0, i - context); k <= Math.min(rows.length - 1, i + context); k++) near[k] = true;
  });
  const items: CardRevisionItem[] = [];
  let start = -1;
  const flush = (end: number) => {
    if (start < 0) return;
    if (end - start + 1 >= least) items.push({ fold: true, from: start, to: end, count: end - start + 1, title: titleOf(rows, start, end) });
    else for (let i = start; i <= end; i++) items.push({ row: i });
    start = -1;
  };
  rows.forEach((_, i) => {
    if (near[i]) { flush(i - 1); items.push({ row: i }); }
    else if (start < 0) start = i;
  });
  flush(rows.length - 1);
  return items;
}

function titleOf(rows: readonly FoldRow[], from: number, to: number): string | null {
  const inside = rows.slice(from, to + 1).map((r) => heading(r.text)).filter((h): h is string => !!h);
  if (inside.length) return inside.join(" · ");
  for (let k = from - 1; k >= 0; k--) { const h = heading(rows[k]!.text); if (h) return h; }
  return null;
}

/** The tokens of a line cut at the bounds of its changed `words` (`[start, end)` in the text), the pieces inside them marked `changed`; the same text once glued back. */
export function cardTokensMarked<T extends { text: string }>(tokens: readonly T[], words: readonly (readonly [number, number])[]): (T & { changed?: true })[] {
  if (!words.length) return [...tokens];
  const out: (T & { changed?: true })[] = [];
  let at = 0;
  for (const tok of tokens) {
    const end = at + tok.text.length;
    const cuts = [...new Set([at, end, ...words.flatMap(([s, e]) => [s, e]).filter((c) => c > at && c < end)])].sort((a, b) => a - b);
    for (let i = 0; i + 1 < cuts.length; i++) {
      const [s, e] = [cuts[i]!, cuts[i + 1]!];
      const changed = words.some(([ws, we]) => s >= ws && e <= we);
      out.push({ ...tok, text: tok.text.slice(s - at, e - at), ...(changed ? { changed: true as const } : {}) });
    }
    at = end;
  }
  return out;
}
