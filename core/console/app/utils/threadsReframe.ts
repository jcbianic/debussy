// After a conversation is closed from its panel, the list is shorter and the page may stay scrolled past it: when no row is left in the window, bring the row that took the closed one's place (or the nearest) into view.
export interface ThreadRowBox { key: string; top: number; bottom: number; reveal: () => void }
export interface ThreadsReframeEnv { rows: () => ThreadRowBox[]; height: () => number; settle: () => Promise<void> }

export async function closeThenReframe(key: string, close: () => Promise<boolean>, env: ThreadsReframeEnv): Promise<boolean> {
  const at = env.rows().findIndex((r) => r.key === key);
  if (!(await close())) return false;   // a refusal touches nothing
  await env.settle();
  const rows = env.rows();
  if (!rows.length) return true;
  const h = env.height();
  if (rows.some((r) => r.bottom > 0 && r.top < h)) return true;   // some row is already in the window
  rows[Math.min(Math.max(at, 0), rows.length - 1)]!.reveal();
  return true;
}

// The browser's side: the rows are the list's `data-test="thread"` items; the scroll is smooth, and centred on the row.
export const browserThreadsEnv = (): ThreadsReframeEnv => ({
  rows: () => [...document.querySelectorAll<HTMLElement>('[data-test="thread"]')].map((el) => {
    const r = el.getBoundingClientRect();
    return { key: el.dataset.key ?? "", top: r.top, bottom: r.bottom, reveal: () => el.scrollIntoView({ behavior: "smooth", block: "center" }) };
  }),
  height: () => window.innerHeight,
  settle: () => new Promise<void>((done) => requestAnimationFrame(() => done())),   // the list re-rendered
});
