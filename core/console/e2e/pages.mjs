// The pure part of the page timing (card 577, T0): what `pages.timing.mjs` does with its measures, without a browser. The median and max of a series, the page × mode table,
// the alone / burst ratio of the shell's reads, and the verdicts of the hypotheses 3 to 5 of the framing, with their thresholds named here.

export const CONTENTION_RATIO = 3;        // H3: a shell read this many times slower in the burst of a reload than alone
export const WAITS_SLOW_MS = 300;         // H4: the slowest read the page waited on is at least this long (else nothing to wait for)
export const BUNDLE_COLD_GAP_MS = 500;    // H5: a cold reload this much slower than a warm one
export const BUNDLE_CLIENT_MS = 1000;     // H5: the content shows this long after the document's first byte

/** The median of a series (the mean of the two middle values when even), `null` when empty. */
export function median(xs) {
  if (!xs.length) return null;
  const s = [...xs].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

/** `{ median, max }` of a series. */
export const summary = (xs) => ({ median: median(xs), max: xs.length ? Math.max(...xs) : null });

const MODES = ["full", "nav", "cold"];

/** The report: a line a page, a column a mode (`median / max` in ms, `-` when not measured); `rows` are `{ page, mode, median, max }`. */
export function pagesTable(rows) {
  const pages = [...new Set(rows.map((r) => r.page))];
  const cell = (page, mode) => {
    const r = rows.find((x) => x.page === page && x.mode === mode);
    return r ? `${Math.round(r.median)} / ${Math.round(r.max)}` : "-";
  };
  const lines = [["page", ...MODES], ...pages.map((p) => [p, ...MODES.map((m) => cell(p, m))])];
  const widths = lines[0].map((_, i) => Math.max(...lines.map((l) => l[i].length)));
  return lines.map((l) => l.map((c, i) => c.padEnd(widths[i])).join("  ").trimEnd()).join("\n");
}

/** Each read measured alone and in the burst: `{ read, alone, burst, ratio }` (medians in ms, ratio to one decimal); the series are `{ read: [ms…] }`. */
export const contention = (alone, burst) => Object.keys(alone).filter((k) => k in burst).map((read) => {
  const a = median(alone[read]), b = median(burst[read]);
  const one = (x) => Math.round(x * 10) / 10;
  return { read, alone: one(a), burst: one(b), ratio: one(b / a) };
});

/** H3, the contention: confirmed when one read of the shell takes CONTENTION_RATIO times longer in the burst than alone; `null` (not measured) when no read was measured both ways. */
export const verdictH3 = (rows) => rows.length
  ? { confirmed: rows.some((r) => r.ratio >= CONTENTION_RATIO), worst: rows.reduce((w, r) => (!w || r.ratio > w.ratio ? r : w), null) }
  : { confirmed: null, worst: null };

/**
 * H4, the page waits for all its reads. `content` is the ms to the content from the click, `reads` the `{ start, end }` (ms from the click, `end` at the end of the body) of the page's `/api` reads.
 * The polls that started once the content showed are left out. If the page waits, the content never shows before the end of the slowest read: `gap` (content - slowest end) is not negative,
 * and `confirmed` when that read is itself at least WAITS_SLOW_MS long. `null` when no read started before the content.
 */
export function verdictH4({ content, reads }) {
  const before = reads.filter((r) => r.start < content);
  if (!before.length) return { gap: null, slowest: null, confirmed: null };
  const slowest = Math.max(...before.map((r) => r.end));
  const gap = content - slowest;
  return { gap, slowest, confirmed: gap >= 0 && slowest >= WAITS_SLOW_MS };
}

/** H5, the bundle: the cold reload against the warm one, and the content against the document's first byte. */
export function verdictH5({ cold, warm, content, responseStart }) {
  const coldGap = cold - warm, clientTime = content - responseStart;
  return { coldGap, clientTime, confirmed: coldGap >= BUNDLE_COLD_GAP_MS || clientTime >= BUNDLE_CLIENT_MS };
}
