// Pure: what `pages.timing.mjs` does with its measures, without a browser. The thresholds of the hypotheses 3 to 5 of the framing are named here.

export const CONTENTION_RATIO = 3;        // H3: a shell read this many times slower in the burst of a reload than alone
export const WAITS_SLOW_MS = 300;         // H4: the slowest read the page waited on is at least this long (else nothing to wait for)
export const BUNDLE_COLD_GAP_MS = 500;    // H5: a cold reload this much slower than a warm one
export const BUNDLE_CLIENT_MS = 1000;     // H5: the content shows this long after the document's first byte

export function median(xs) {
  if (!xs.length) return null;
  const s = [...xs].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

export const summary = (xs) => ({ median: median(xs), max: xs.length ? Math.max(...xs) : null });

const MODES = ["full", "nav", "cold"];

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

export const contention = (alone, burst) => Object.keys(alone).filter((k) => k in burst).map((read) => {
  const a = median(alone[read]), b = median(burst[read]);
  const one = (x) => Math.round(x * 10) / 10;
  return { read, alone: one(a), burst: one(b), ratio: one(b / a) };
});

export const verdictH3 = (rows) => rows.length
  ? { confirmed: rows.some((r) => r.ratio >= CONTENTION_RATIO), worst: rows.reduce((w, r) => (!w || r.ratio > w.ratio ? r : w), null) }
  : { confirmed: null, worst: null };

/** H4, the page waits for all its reads: if it waits, the content never shows before the end of the slowest read, so `gap` (content - slowest end) is not negative; `confirmed` when that read is itself at least WAITS_SLOW_MS long. The polls that started once the content showed are left out; `null` when no read started before the content. */
export function verdictH4({ content, reads }) {
  const before = reads.filter((r) => r.start < content);
  if (!before.length) return { gap: null, slowest: null, confirmed: null };
  const slowest = Math.max(...before.map((r) => r.end));
  const gap = content - slowest;
  return { gap, slowest, confirmed: gap >= 0 && slowest >= WAITS_SLOW_MS };
}

export function verdictH5({ cold, warm, content, responseStart }) {
  const coldGap = cold - warm, clientTime = content - responseStart;
  return { coldGap, clientTime, confirmed: coldGap >= BUNDLE_COLD_GAP_MS || clientTime >= BUNDLE_CLIENT_MS };
}
