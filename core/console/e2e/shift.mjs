// `watch(context)` installs, in every page, an observer of the Layout Instability API that keeps the shifts with `hadRecentInput === false` (a shift within 500 ms of a trusted click or key is the Director's own), each with the nearest `data-test` ancestor (else `tag.class`) of what moved and how far. The rest is pure.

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
        sources: (e.sources || []).map((s) => ({ shell: !!s.node?.parentElement?.closest?.('.rail, .topbar') || (s.node?.nodeType === 1 && s.node.classList.contains('shell__col')), left: !!(s.node?.nodeType === 1 ? s.node : s.node?.parentElement)?.closest?.('[data-shift-left]'), node: name(s.node), dx: s.currentRect.x - s.previousRect.x, dy: s.currentRect.y - s.previousRect.y })),
      });
    }
  }).observe({ type: "layout-shift", buffered: true });
})();`;

export const watch = (context) => context.addInitScript(OBSERVER);

/** Marks the page about to be left (`data-shift-left`), so that the shifts of its own elements are told from the arriving page's. */
export const markLeaving = (page) => page.evaluate(() => document.querySelector(".page")?.setAttribute("data-shift-left", ""));

export const read = (page) => page.evaluate(() => window.__shifts ?? []);

const within = (entries, from, until) => entries.filter((e) => e.time >= from && e.time < until);

export const shiftScore = (entries, from, until) => within(entries, from, until).reduce((sum, e) => sum + e.value, 0);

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

export function shiftTable(rows) {
  const width = Math.max(...rows.map((r) => r.screen.length));
  return rows.map((r) => {
    const what = r.sources.length ? r.sources.map((s) => `${s.node} ${s.moved}px`).join(", ") : "-";
    return `${r.screen.padEnd(width)}  ${r.score.toFixed(3)}  ${what}`;
  }).join("\n");
}

/** The sidebar folds for a wide page as it arrives: that follows the click, it is not a defect. Dropped, and only it: the first shift after `from` (the click) that has the shell's column
 *  among its sources, when every source is the shell's (the column, the sidebar, the bar) or the page being left (`markLeaving`), none of the page that arrives. The shell may have moved
 *  before it, alone (its current entry and its crumbs go to the page asked for at the click, before the page comes): that is counted. What the fold took away since (a board's bars,
 *  beside its name) is gone (`?`) when its shift is read late: that shift is counted too, whatever moved, and only the fold is dropped. */
export function withoutArrivalFold(entries, from) {
  const since = entries.filter((e) => e.time >= from).sort((a, b) => a.time - b.time);
  const at = since.findIndex((e) => e.sources.some((s) => s.node === "div.shell__col"));
  const fold = at >= 0 && since.slice(0, at).every((e) => e.sources.length > 0 && e.sources.every((s) => s.shell || s.node === "?")) && since[at].sources.every((s) => s.shell || s.left) ? since[at] : undefined;
  return fold ? entries.filter((e) => e !== fold) : entries;
}
