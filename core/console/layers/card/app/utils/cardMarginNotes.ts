// The DOM side of the margin notes (`cardMargin.ts` is the arithmetic). Named like `trackCardTextSelection`: a util of the card layer, not a composable with effects,
// which a presenter does not make. The CSS puts a thread under its line by itself (its static position), so the server's render never moves text; from the
// sheet's margin on (`position: absolute`) this writes each inset's `top` and its `data-docked` (↑ / ↓), `data-hidden` and `data-rank`. It listens to the table,
// its insets, the scroll and the size of the window (passively), and lays out once a frame, all the reads before the writes.
import { cardMarginStack, cardMarginLayout, cardMarginCurrent, type MarginFil, type MarginItem } from "./cardMargin.ts";

const GAP = 8;   // px between two notes of the margin
const ROW = 30;   // px of a docked line (`.source__inset[data-docked]`, card-artifact.css)
const MAX = 4;   // docked lines shown by edge
const BAR = 32;   // px of the bar « Fil k sur N » (`.source__margin-bar`, card-artifact.css)

/** What the margin gives its caller: `bring(k)` scrolls the passage of thread `k` to the first third of the visible band; `stop()` ends it all. */
export type CardMargin = { bring: (k: number) => void; stop: () => void };

/** The element that scrolls `el`'s page: the nearest ancestor that scrolls on its own (the artifact page does, on a tall screen), else the window (`null`). */
function scroller(el: HTMLElement): HTMLElement | null {
  for (let p = el.parentElement; p && p !== document.documentElement; p = p.parentElement) if (/^(auto|scroll)$/.test(getComputedStyle(p).overflowY)) return p;
  return null;
}

/** The visible band, in the viewport's coordinates: what scrolls the text shows, from what sticks at its top (the scroll-padding) to its bottom. It starts the first third. */
function band(by: HTMLElement | null): { top: number; bottom: number } {
  if (by) { const r = by.getBoundingClientRect(); return { top: r.top + (parseFloat(getComputedStyle(by).scrollPaddingTop) || 0), bottom: r.bottom }; }
  return { top: parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0, bottom: window.innerHeight };
}

/** Lays the margin notes of `root`'s table out now and whenever the table, a note, the scroll or the window changes. `fils` is read at each layout. */
export function trackCardMarginNotes(root: HTMLElement, fils: () => readonly MarginFil[], said: (current: number) => void = () => {}): CardMargin {
  const table = root.querySelector<HTMLElement>(".source__table");
  if (!table || typeof ResizeObserver === "undefined") return { bring: () => {}, stop: () => {} };
  let frame = 0;
  let current = -2;   // the current thread last said (-1: before the first)
  let pin: { k: number; at: number } | null = null;   // the thread a step led to, while the page has not moved since: at either end of the text the scroll cannot go so far that it is the last above the first third
  let fresh = false;   // the window was resized: the docked lines are unfolded again to be measured
  const whole = new WeakMap<HTMLElement, number>();   // the whole height of an inset, taken while it is whole (docked, it is a line)
  const rowAt = (from: number) => table.querySelector<HTMLElement>(`:scope > .source__row[data-from="${from}"]`);
  const layout = () => {
    frame = 0;
    const all = [...table.querySelectorAll<HTMLElement>(":scope > .source__inset")];
    if (fresh) { fresh = false; all.forEach((n) => { n.removeAttribute("data-docked"); n.removeAttribute("data-hidden"); }); }
    const insets = all.filter((n) => getComputedStyle(n).position === "absolute");
    all.filter((n) => !insets.includes(n)).forEach((n) => { for (const a of ["data-docked", "data-hidden", "data-rank", "data-current"]) n.removeAttribute(a); if (n.style.top) n.style.top = ""; });
    const origin = table.getBoundingClientRect().top;
    const list = fils();
    const info = insets.map((n) => {
      const prev = n.previousElementSibling as HTMLElement | null;
      const key = Number(prev?.getAttribute("data-from"));
      const fil = list.find((f) => f.key === key);
      const first = (fil ? rowAt(fil.at) : prev)?.getBoundingClientRect();
      const last = (fil ? rowAt(fil.last) : prev)?.getBoundingClientRect();
      const top = (first?.top ?? origin) - origin;
      let height = whole.get(n);
      if (n.hasAttribute("data-docked") ? height === undefined : true) { height = n.offsetHeight; if (!n.hasAttribute("data-docked")) whole.set(n, height); }
      return { n, fil, top, bottom: (last?.bottom ?? origin) - origin, height: height!, line: fil?.line ?? key };
    }).sort((a, b) => a.line - b.line);
    const rows = [...table.children].filter((n) => !insets.includes(n as HTMLElement));
    const natural = rows.length ? rows[rows.length - 1]!.getBoundingClientRect().bottom - origin : 0;
    const stack = cardMarginStack(info.map((x) => x.top), info.map((x) => x.height), GAP);
    const needed = info.length ? stack[stack.length - 1]! + info[info.length - 1]!.height : 0;
    const min = needed > natural ? Math.ceil(needed) : 0;
    const seen = band(scroller(root));
    const top = Math.max(0, seen.top - origin);
    const bottom = Math.max(top, Math.min(seen.bottom - origin, Math.max(natural, min)));
    const items: MarginItem[] = info.map((x) => ({ top: x.top, bottom: x.bottom, height: x.height, keep: !x.fil }));
    const trait = seen.top + (seen.bottom - seen.top) / 3 - origin + 1;   // the first third of the screen, a pixel of tolerance for the scroll's rounding
    const scrolled = (scroller(root) ?? document.scrollingElement)?.scrollTop ?? 0;
    if (pin && (Math.abs(scrolled - pin.at) > 1 || pin.k >= list.length)) pin = null;
    const now = pin ? pin.k : list.length ? cardMarginCurrent(list.map((f) => (rowAt(f.at)?.getBoundingClientRect().top ?? origin) - origin), trait) : -1;
    if (now !== current) { current = now; said(now); }
    const currentItem = now < 0 ? -1 : info.findIndex((x) => x.fil === list[now]);
    const bar = root.querySelector<HTMLElement>(":scope > .source__margin-bar");
    const barred = !!bar && info.length > 0 && getComputedStyle(bar).position === "absolute";
    const slots = cardMarginLayout(items, { top, bottom }, { bar: barred ? BAR : 0, row: ROW, gap: GAP, max: MAX, current: currentItem });
    if (bar) { const px = barred ? `${table.offsetTop + top}px` : ""; if (bar.style.top !== px) bar.style.top = px; }
    info.forEach(({ n }, i) => {
      const s = slots[i]!;
      const set = (a: string, v: string | undefined) => { if (v === undefined) { if (n.hasAttribute(a)) n.removeAttribute(a); } else if (n.getAttribute(a) !== v) n.setAttribute(a, v); };
      const px = `${s.top}px`;
      if (n.style.top !== px) n.style.top = px;
      set("data-docked", s.dock);
      set("data-hidden", s.hidden ? "" : undefined);
      set("data-rank", s.rank ? String(s.rank) : undefined);
      set("data-current", i === currentItem ? "" : undefined);
    });
    const minHeight = min ? `${min}px` : "";
    if (table.style.minHeight !== minHeight) table.style.minHeight = minHeight;
  };
  const soon = () => { if (!frame) frame = requestAnimationFrame(layout); };
  const resized = () => { fresh = true; soon(); };
  const resize = new ResizeObserver(soon);
  const watch = () => { resize.disconnect(); resize.observe(table); table.querySelectorAll(":scope > .source__inset").forEach((n) => resize.observe(n)); };
  const mutation = new MutationObserver(() => { watch(); soon(); });
  mutation.observe(table, { childList: true });
  document.addEventListener("scroll", soon, { capture: true, passive: true });   // the window's and the page's own scroller's: a scroll does not bubble
  window.addEventListener("resize", resized, { passive: true });
  watch();
  layout();
  return {
    bring(k) {
      const fil = [...fils()][k];
      const el = fil && rowAt(fil.at);
      if (!el) return;
      const by = scroller(root);
      const seen = band(by);
      (by ?? window).scrollBy({ top: el.getBoundingClientRect().top - (seen.top + (seen.bottom - seen.top) / 3), behavior: "instant" });
      pin = { k, at: (by ?? document.scrollingElement)?.scrollTop ?? 0 };
      soon();   // at an end of the text the scroll may not move, and no `scroll` comes to say the thread is the current one
    },
    stop() {
      resize.disconnect(); mutation.disconnect();
      document.removeEventListener("scroll", soon, true); window.removeEventListener("resize", resized);
      if (frame) cancelAnimationFrame(frame);
      table.style.minHeight = "";
    },
  };
}
