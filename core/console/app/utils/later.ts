// A component whose server's HTML is made live a little after the page: `later(component)` draws as `component` does, at the server, at a
// navigation, in a test; but when the page hydrates, one on screen is hydrated at once, and each of the others when it is about to be seen or
// when the browser is idle, whichever comes first. For what a page draws by the hundred (a board's tiles): hydrated in one go, they hold the
// page still for as long as they are many. What such a component draws first must be what the server drew: hydrated later, it takes of the time
// what the page was hydrated with (`TILE_DRAWN_AT`, utils/tile.ts).
import { defineAsyncComponent, hydrateOnIdle, hydrateOnVisible, type Component, type HydrationStrategy } from "vue";

/** How far below or beside the screen a component is hydrated ahead of being seen: what a turn of the wheel shows. */
const AHEAD = { rootMargin: "300px" };

const soon: HydrationStrategy = (hydrate, forEach) => {
  const waits: (() => void)[] = [];
  let done = false;
  const wait = (on: HydrationStrategy) => { const off = on(once, forEach); if (off) waits.push(off); };
  const stop = () => { done = true; for (const off of waits) off(); };
  const once = () => { if (done) return; stop(); hydrate(); };
  wait(hydrateOnVisible(AHEAD));
  if (!done) wait(hydrateOnIdle());
  return stop;
};

/** `component`, hydrated `soon`. It says the `events` of `component` (or those it is given: a component that hands its listeners down says none), so that Vue draws it again for its props alone, not for a listener its page made anew. */
export function later<C extends Component>(component: C, events = (component as { emits?: string[] }).emits): C {
  const drawn = defineAsyncComponent({ loader: () => Promise.resolve(component), hydrate: soon, delay: 0, suspensible: false });
  return Object.assign(drawn, { emits: events }) as unknown as C;
}
