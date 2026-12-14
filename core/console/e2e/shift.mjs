// The layout shifts the Director did not ask for (card 532): what the e2e's guard `layout-shift.e2e.test.mjs` measures. `watch(context)` installs, in every page,
// an observer of the browser's Layout Instability API that keeps the shifts with `hadRecentInput === false` (a shift within 500 ms of a trusted click or key is the
// Director's own), each with the nearest `data-test` ancestor (else `tag.class`) of what moved and how far. `read(page)` hands them back; the rest is pure.

const OBSERVER = `(() => {
  const name = (n) => {
    const el = n && n.nodeType === 1 ? n : n?.parentElement;
    const own = el?.closest?.("[data-test]");
    if (own) return own.getAttribute("data-test");
    return el ? el.tagName.toLowerCase() + (typeof el.className === "string" && el.className.trim() ? "." + el.className.trim().split(/\\s+/)[0] : "") : "?";
  };
  window.__shifts = [];
  new PerformanceObserver((list) => {
    for (const e of list.getEntries()) {
      if (e.hadRecentInput) continue;
      window.__shifts.push({
        value: e.value, time: e.startTime,
        sources: (e.sources || []).map((s) => ({ shell: !!s.node?.parentElement?.closest?.('.rail') || (s.node?.nodeType === 1 && s.node.classList.contains('shell__col')), left: !!(s.node?.nodeType === 1 ? s.node : s.node?.parentElement)?.closest?.('[data-shift-left]'), node: name(s.node), dx: s.currentRect.x - s.previousRect.x, dy: s.currentRect.y - s.previousRect.y })),
      });
    }
  }).observe({ type: "layout-shift", buffered: true });
})();`;

/** Installs the observer in every page of `context`, before the page's own scripts. */
export const watch = (context) => context.addInitScript(OBSERVER);

/** Marks the page about to be left (`data-shift-left`), so that the shifts of its own elements are told from the arriving page's. */
export const markLeaving = (page) => page.evaluate(() => document.querySelector(".page")?.setAttribute("data-shift-left", ""));

/** The shifts a page has seen so far: `[{ value, time, sources: [{ node, dx, dy }] }]`, `time` in ms from the page's origin. */
export const read = (page) => page.evaluate(() => window.__shifts ?? []);

const within = (entries, from, until) => entries.filter((e) => e.time >= from && e.time < until);

/** The cumulative score of the shifts in `[from, until[`. */
export const shiftScore = (entries, from, until) => within(entries, from, until).reduce((sum, e) => sum + e.value, 0);

/** The `n` nodes that moved most in `[from, until[`: `{ node, moved, shifts }`, `moved` the distance added up in px. */
export function shiftSources(entries, from, until, n = 3) {
  const by = new Map();
  for (const e of within(entries, from, until)) {
    for (const s of e.sources) {
      const has = by.get(s.node) ?? { node: s.node, moved: 0, shifts: 0 };
      has.moved += Math.round(Math.abs(s.dx) + Math.abs(s.dy));
      has.shifts += 1;
      by.set(s.node, has);
    }
  }
  return [...by.values()].sort((x, y) => y.moved - x.moved).slice(0, n);
}

/** The report: a line a measure, `screen  score  main sources`; `rows` are `{ screen, score, sources }`. */
export function shiftTable(rows) {
  const width = Math.max(...rows.map((r) => r.screen.length));
  return rows.map((r) => {
    const what = r.sources.length ? r.sources.map((s) => `${s.node} ${s.moved}px`).join(", ") : "-";
    return `${r.screen.padEnd(width)}  ${r.score.toFixed(3)}  ${what}`;
  }).join("\n");
}

/** The sidebar folds for a wide page as it arrives (459, 522): that follows the click, it is not a defect. Dropped, and only it: the first shift after `from` (the click) when the shell's column is
 *  among its sources and every source is the shell's (the column, the sidebar) or the page being left (`markLeaving`), none of the page that arrives. */
export function withoutArrivalFold(entries, from) {
  const first = entries.filter((e) => e.time >= from).sort((a, b) => a.time - b.time)[0];
  const fold = first && first.sources.some((s) => s.node === "div.shell__col") && first.sources.every((s) => s.shell || s.left);
  return fold ? entries.filter((e) => e !== first) : entries;
}
