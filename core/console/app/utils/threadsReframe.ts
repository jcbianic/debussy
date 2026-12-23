// Where the Home's list and a conversation read keep their places: beside one another, or one in the other's place, and the reading's height.
export interface ReframeEnv { top: (key: string) => number | undefined; scrollBy: (dy: number) => void; lower: (px: number) => void; reveal: (key: string) => void; settle: () => Promise<void> }

/** The row clicked stays under the pointer, whatever the list beside the reading does to its height. Where the page cannot scroll that far back
 * (the replies above it folded, at its head), the list is lowered by the rest, while `lower` is asked. */
export async function openInPlace(key: string, open: () => void, env: ReframeEnv, lower = true): Promise<void> {
  const was = env.top(key);
  open();
  await env.settle();
  const now = env.top(key);
  if (was === undefined || now === undefined || now === was) return;
  env.scrollBy(now - was);
  const short = was - (env.top(key) ?? was);
  if (lower && short > 0.5) env.lower(short);
}

/** Stepped to from the keyboard or the pane: the row read stays in view. */
export async function stepInView(read: () => string | null, step: () => void, env: ReframeEnv): Promise<void> {
  step();
  await env.settle();
  const key = read();
  if (key) env.reveal(key);
}

/** A small screen: the reading takes the list's place. The focus and the height go with it. */
export interface AloneEnv { height: () => number; goTo: (y: number) => void; focusTitle: () => void; focusRow: (key: string) => void; settle: () => Promise<void> }

/** Opens the reading at its head, the focus on its title; returns the height the list was at. */
export async function openAlone(open: () => void, env: AloneEnv): Promise<number> {
  const was = env.height();
  open();
  await env.settle();
  env.goTo(0);
  env.focusTitle();
  return was;
}

/** The list comes back where it was left, the focus on the row read. */
export async function backToList(key: string, was: number, close: () => void, env: AloneEnv): Promise<void> {
  close();
  await env.settle();
  env.goTo(was);
  env.focusRow(key);
}

/** Échap closes the reading, unless a field or a dialog has it, or it is already taken. */
export const readingEscapes = (e: Pick<KeyboardEvent, "key" | "defaultPrevented" | "target">): boolean =>
  e.key === "Escape" && !e.defaultPrevented && !(e.target as Element | null)?.closest?.("input, textarea, select, [contenteditable], [role=dialog]");

/** Says whether the Home, inside `main` less the page's padding, is too narrow for the list and the reading side by side; returns what stops it. */
export function followAlone(main: () => HTMLElement | null, say: (alone: boolean) => void): () => void {
  const el = main();
  if (!el || typeof ResizeObserver === "undefined") return () => {};
  const seen = new ResizeObserver(() => say(el.clientWidth - 56 < 720));   // 56: the padding of `.page`; 720: home.css
  seen.observe(el);
  return () => seen.disconnect();
}

const DOCK = 120;   // where the pane sticks, under the bar and the compact head (home.css)
const readHeight = (top: number, window: number): number => Math.max(360, window - Math.max(top, DOCK) - 16);

/** Keeps `--sk-read-h` as the page scrolls and the window changes; returns what stops it. */
export function followHeight(el: () => HTMLElement | null): () => void {
  const fit = () => { const e = el(); e?.style.setProperty("--sk-read-h", `${readHeight(e.getBoundingClientRect().top, window.innerHeight)}px`); };
  fit();
  window.addEventListener("scroll", fit, { passive: true });
  window.addEventListener("resize", fit);
  return () => { window.removeEventListener("scroll", fit); window.removeEventListener("resize", fit); };
}

const row = (key: string) => document.querySelector<HTMLElement>(`.threads [data-test="thread"][data-key="${CSS.escape(key)}"]`);

const list = () => document.querySelector<HTMLElement>(".threads");

/** Lets go of what `lower` added. */
export const raiseList = (): void => { list()?.style.removeProperty("margin-top"); };

export const browserReframeEnv = (): ReframeEnv & AloneEnv => ({
  height: () => window.scrollY,
  goTo: (y) => window.scrollTo(0, y),
  focusTitle: () => document.querySelector<HTMLElement>(".home__read .read__title")?.focus({ preventScroll: true }),
  focusRow: (key) => row(key)?.querySelector<HTMLElement>(".thread__open")?.focus({ preventScroll: true }),
  lower: (px) => { const el = list(); if (el) el.style.marginTop = `${parseFloat(el.style.marginTop || "0") + px}px`; },
  top: (key) => row(key)?.getBoundingClientRect().top,
  scrollBy: (dy) => window.scrollBy(0, dy),
  reveal: (key) => row(key)?.scrollIntoView({ block: "nearest" }),
  settle: () => new Promise<void>((done) => requestAnimationFrame(() => done())),
});
