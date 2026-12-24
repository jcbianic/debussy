// What a page draws by the hundred is drawn whole only near the screen (a board's tiles, components/base/NearTile.vue): `whenNear` says once when an
// element comes near it, `whenSoonSeen` when it is about to be seen. One observer serves all who ask one of them. Where the browser has none, everything is near.
import { nextTick } from "vue";

/** How far down a column its tiles are drawn whole at once, seen or not: a tall screen's height, in folded tiles, an open one being as high as `OPEN_TILE` of them. */
const COLUMN_AT_ONCE = 30, OPEN_TILE = 5;

/** Of the tiles of a column, from its head down, those drawn whole at once. */
export function wholeAtOnce<T>(tiles: readonly T[], folded: (tile: T) => boolean): T[] {
  let above = 0;
  return tiles.filter((tile) => { const at = above; above += folded(tile) ? 1 : OPEN_TILE; return at < COLUMN_AT_ONCE; });
}

/** And how many rows of the Home's list of threads, all its groups together (components/home/ThreadRow.vue). */
export const ROWS_AT_ONCE = 12;

/** Calls `then` once, when `el` comes within `rootMargin` of the screen; the returned function waits no more. `now`: all who wait are called. */
function watching(rootMargin: string) {
  const waiting = new Map<Element, () => void>();
  let observer: IntersectionObserver | undefined;
  function leave(el: Element) {
    if (!waiting.delete(el)) return;
    observer?.unobserve(el);
    if (!waiting.size) { observer?.disconnect(); observer = undefined; }
  }
  const come = (el: Element) => { const then = waiting.get(el); if (then) { leave(el); then(); } };
  return {
    when(el: Element, then: () => void): () => void {
      if (typeof IntersectionObserver === "undefined") { then(); return () => {}; }
      observer ??= new IntersectionObserver((seen) => { for (const { isIntersecting, target } of seen) if (isIntersecting) come(target); }, { rootMargin });
      waiting.set(el, then);
      observer.observe(el);
      return () => leave(el);
    },
    now() { for (const el of [...waiting.keys()]) come(el); },
  };
}

const near = watching("800px 400px");   // more than a turn of the wheel, so that what comes into view is already whole
const soonSeen = watching("300px");

export const whenNear = near.when;
export const whenSoonSeen = soonSeen.when;
/** Everything that waits to be near, or about to be seen, is, and drawn so: before the page scrolls by itself to one of them. Twice: what the server drew far is made live,
 * then drawn whole. */
export async function allNear(): Promise<void> {
  for (let i = 0; i < 2; i += 1) { near.now(); soonSeen.now(); await nextTick(); }
}
