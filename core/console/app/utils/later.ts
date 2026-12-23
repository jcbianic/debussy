// A component whose server's HTML is made live a little after the page: `later(component)` draws as `component` does, at the server, at a
// navigation, in a test; but when the page hydrates, one is hydrated when it is about to be seen or when the browser is idle, whichever comes
// first; and one the server drew far from the screen (`data-far`, NearTile.vue), whose HTML is a link that works alone, only once it is near. For what
// a page draws by the hundred (a board's tiles): hydrated in one go, they hold the page still for as long as they are many. What such a component
// draws first must be what the server drew: hydrated later, it takes of the time what the page was hydrated with (`TILE_DRAWN_AT`, utils/tile.ts).
import { defineAsyncComponent, hydrateOnIdle, type Component, type HydrationStrategy } from "vue";
import { whenNear, whenSoonSeen } from "./near.ts";

const soon: HydrationStrategy = (hydrate, forEach) => {
  const waits: (() => void)[] = [];
  let done = false, far = true;
  const stop = () => { done = true; for (const off of waits) off(); };
  const once = () => { if (done) return; stop(); hydrate(); };
  forEach((el) => { if (!(el instanceof Element)) return; const away = el.hasAttribute("data-far"); far &&= away; if (!done) waits.push((away ? whenNear : whenSoonSeen)(el, once)); });
  if (!done && !far) { const off = hydrateOnIdle()(once, forEach); if (off) waits.push(off); }
  return stop;
};

/** `component`, hydrated `soon`. It says the `events` of `component` (or those it is given: a component that hands its listeners down says none), so that Vue draws it again for its props alone, not for a listener its page made anew. */
export function later<C extends Component>(component: C, events = (component as { emits?: string[] }).emits): C {
  const drawn = defineAsyncComponent({ loader: () => Promise.resolve(component), hydrate: soon, delay: 0, suspensible: false });
  return Object.assign(drawn, { emits: events }) as unknown as C;
}
