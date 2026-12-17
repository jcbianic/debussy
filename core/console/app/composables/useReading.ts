// What is being read in a long page: of a list of elements, the last whose head reached the reading line (`Reading.at`, by `readingAt`), whether
// that head has since gone above it (`past`) and whether the end of the document is on screen (`end`). Watched with IntersectionObserver, as AppPage
// does, and no listener on `window`: the targets by a one-pixel band on the line, the end by the viewport. The line is the page's `scroll-padding-top`
// (where a jump puts a target) unless `line` says another. Without an observer (a test's DOM, the server) nothing moves: `{ at: 0, past: false, end: false }`.
import { readingAt, type Reading } from "../utils/reading";

const REST: Reading = { at: 0, past: false, end: false };

export function useReading(targets: () => readonly Element[], options: { line?: () => number; end?: () => Element | null | undefined } = {}): Readonly<Ref<Reading>> {
  const reading = ref<Reading>({ ...REST });
  const observers: IntersectionObserver[] = [];
  const stop = () => observers.splice(0).forEach((o) => o.disconnect());
  function follow() {
    stop();
    const els = targets();
    if (typeof IntersectionObserver === "undefined" || !els.length) { reading.value = { ...REST }; return; }   // else what was read stays read until the observer's first report names every target (card 549)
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
        if (i < 0) continue;
        crossing[i] = e.isIntersecting;
        reached[i] = e.isIntersecting || e.boundingClientRect.top < line + 1;
      }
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
  }
  onMounted(follow);
  watch(() => targets(), () => nextTick(follow));
  onBeforeUnmount(stop);
  return reading;
}
