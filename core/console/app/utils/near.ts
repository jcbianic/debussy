// What a page draws by the hundred is drawn whole only near the screen (a board's tiles, components/base/NearTile.vue): `whenNear` says once when an
// element comes near it. One observer serves them all. Where the browser has none, everything is near.

/** How far from the screen an element is near it: more than a turn of the wheel, so that what comes into view is already whole. */
const NEAR = { rootMargin: "800px 400px" };

/** How many tiles of a list are drawn whole at once, seen or not: those a tall screen shows, folded or not. */
export const TILES_AT_ONCE = { open: 8, folded: 30 } as const;

const waiting = new Map<Element, () => void>();
let observer: IntersectionObserver | undefined;

function leave(el: Element) {
  if (!waiting.delete(el)) return;
  observer?.unobserve(el);
  if (!waiting.size) { observer?.disconnect(); observer = undefined; }
}

/** Calls `then` once, when `el` comes near the screen; the returned function waits no more. */
export function whenNear(el: Element, then: () => void): () => void {
  if (typeof IntersectionObserver === "undefined") { then(); return () => {}; }
  observer ??= new IntersectionObserver((seen) => {
    for (const { isIntersecting, target } of seen) {
      const near = isIntersecting ? waiting.get(target) : undefined;
      if (near) { leave(target); near(); }
    }
  }, NEAR);
  waiting.set(el, then);
  observer.observe(el);
  return () => leave(el);
}
