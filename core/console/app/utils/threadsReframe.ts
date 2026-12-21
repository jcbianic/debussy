export interface ThreadRowBox { key: string; top: number; bottom: number; reveal: () => void }
export interface ThreadsReframeEnv { rows: () => ThreadRowBox[]; height: () => number; settle: () => Promise<void> }

export async function closeThenReframe(key: string, close: () => Promise<boolean>, env: ThreadsReframeEnv): Promise<boolean> {
  const at = env.rows().findIndex((r) => r.key === key);
  if (!(await close())) return false;
  await env.settle();
  const rows = env.rows();
  if (!rows.length) return true;
  const h = env.height();
  if (rows.some((r) => r.bottom > 0 && r.top < h)) return true;
  rows[Math.min(Math.max(at, 0), rows.length - 1)]!.reveal();
  return true;
}

export const browserThreadsEnv = (): ThreadsReframeEnv => ({
  rows: () => [...document.querySelectorAll<HTMLElement>('[data-test="thread"]')].map((el) => {
    const r = el.getBoundingClientRect();
    return { key: el.dataset.key ?? "", top: r.top, bottom: r.bottom, reveal: () => el.scrollIntoView({ behavior: "smooth", block: "center" }) };
  }),
  height: () => window.innerHeight,
  settle: () => new Promise<void>((done) => requestAnimationFrame(() => done())),
});
