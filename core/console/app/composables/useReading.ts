// What is being read in a long page: of a list of elements, the last whose head reached the reading line (`Reading.at`, by `readingAt`), whether
// that head has since gone above it (`past`) and whether the end of the document is on screen (`end`). Watched with IntersectionObserver, as AppPage
// does, and no listener on `window`: the targets by a one-pixel band on the line, the end by the viewport. The line is the page's `scroll-padding-top`
// (where a jump puts a target) unless `line` says another. The targets are watched again, and the line read again, when they change, and when
// the page draws them anew (the same targets, new elements: a text drawn again in another form): a change of the document's tree that leaves
// `targets` other elements than those watched. Each time the band sees a head come or go, every head is placed from where it is (a jump carries
// heads past the band without touching it). Without an observer (a test's DOM, the server) nothing moves: `{ at: 0, past: false, end: false }`.
import { readingAt, type Reading } from "../utils/reading";

const REST: Reading = { at: 0, past: false, end: false };

export function useReading(targets: () => readonly Element[], options: { line?: () => number; end?: () => Element | null | undefined } = {}): Readonly<Ref<Reading>> {
  const reading = ref<Reading>({ ...REST });
  const observers: { disconnect(): void }[] = [];
  const stop = () => observers.splice(0).forEach((o) => o.disconnect());
  function follow() {
    stop();
    const els = targets();
    reading.value = { ...REST };
    if (typeof IntersectionObserver === "undefined") return;
    if (typeof MutationObserver !== "undefined") {
      const redrawn = new MutationObserver(() => {
        const now = targets();
        if (now.length !== els.length || now.some((el, i) => el !== els[i])) follow();
      });
      observers.push(redrawn);
      redrawn.observe(document.body, { childList: true, subtree: true });
    }
    if (!els.length) return;
    const line = options.line?.() ?? (parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0);
    const reached = els.map(() => false);
    const crossing = els.map(() => false);   // the head is on the line now
    let end = false;
    const settle = () => {
      const at = readingAt(reached, end);
      reading.value = { at, past: !!reached[at] && !crossing[at], end };
    };
    const indexOf = (target: Element) => els.findIndex((el) => el === target || (!!el.id && el.id === target.id));
    const heads = new IntersectionObserver((seen) => {
      for (const e of seen) {
        const i = indexOf(e.target);
        if (i >= 0) crossing[i] = e.isIntersecting;
      }
      // A jump (a link, a key) carries heads past the band without touching it, which no entry tells: each head is placed from where it is now.
      els.forEach((el, i) => { reached[i] = !!crossing[i] || el.getBoundingClientRect().top < line + 1; });
      settle();
    }, { rootMargin: `-${line + 1}px 0px -${Math.max(0, window.innerHeight - line - 2)}px 0px` });
    observers.push(heads);
    for (const el of els) heads.observe(el);
    const last = options.end?.();
    if (last) {
      const ending = new IntersectionObserver(([e]) => { end = !!e?.isIntersecting; settle(); });
      observers.push(ending);
      ending.observe(last);
    }
    settle();
  }
  onMounted(follow);
  watch(() => targets(), () => nextTick(follow));
  onBeforeUnmount(stop);
  return reading;
}
