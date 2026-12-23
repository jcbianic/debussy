import { afterEach, test } from "node:test";
import assert from "node:assert/strict";
import { createSSRApp, defineComponent, h, nextTick, ref, type App, type Component } from "vue";
import { renderToString } from "vue/server-renderer";
import { later } from "./later.ts";
import { allNear } from "./near.ts";
import { mount } from "../../test/mount.ts";

// What is seen is said by the test. The browser's idle turn is Vue's own stand-in where there is no `requestIdleCallback` (happy-dom, Safari): a timer of 1 ms.
let seen: (() => void)[] = [], app: App | undefined;
const idle = () => new Promise((r) => setTimeout(r, 10));
afterEach(() => { app?.unmount(); app = undefined; delete (globalThis as Record<string, unknown>).IntersectionObserver; document.body.innerHTML = ""; });

let setups = 0;
const Tile = defineComponent({
  name: "Tile",
  props: { n: { type: Number, required: true } }, emits: ["pick"],
  setup: (p, { emit }) => { setups += 1; return () => h("button", { "data-far": p.n > 8 ? "" : undefined, onClick: () => emit("pick", p.n) }, `tuile ${p.n}`); },
});

/** The page the server drew, hydrated: `n` its tile's number. */
async function hydrated(component: Component, first = 1) {
  // Set by the test that hydrates, never by a root `beforeEach`: without isolation that one runs before every test of the process, the other files' too.
  seen = [];
  Object.assign(globalThis, {
    IntersectionObserver: class { on = new Set<Element>(); constructor(cb: (e: { isIntersecting: boolean; target: Element }[]) => void) { seen.push(() => cb([...this.on].map((target) => ({ isIntersecting: true, target })))); } observe(el: Element) { this.on.add(el); } unobserve(el: Element) { this.on.delete(el); } disconnect() { this.on.clear(); } },
  });
  const n = ref(first), picked: number[] = [];
  const page = () => createSSRApp({ render: () => h("main", [h(component, { n: n.value, onPick: (x: number) => picked.push(x) })]) });
  const el = document.createElement("div");
  el.innerHTML = await renderToString(page());
  document.body.append(el);
  setups = 0;
  app = page();
  app.mount(el);
  await nextTick();
  return { n, picked, button: () => el.querySelector("button")!, click: () => el.querySelector("button")!.dispatchEvent(new Event("click")) };
}

test("the server's HTML stands until it is about to be seen, then it is live, once", async () => {
  const { button, click, picked } = await hydrated(later(Tile));
  const drawn = button();
  assert.deepEqual([drawn.textContent, setups], ["tuile 1", 0]);
  seen[0]!();
  await idle();
  assert.deepEqual([button() === drawn, setups], [true, 1], "the same element, and the idle turn makes it not again");
  click();
  assert.deepEqual(picked, [1]);
});

test("never seen, it is live at the browser's first idle turn", async () => {
  const { click, picked } = await hydrated(later(Tile));
  assert.equal(setups, 0);
  await idle();
  assert.equal(setups, 1);
  seen[0]!();
  assert.equal(setups, 1, "seen after that, it is not made again");
  click();
  assert.deepEqual(picked, [1]);
});

test("drawn far from the screen by the server, the browser's idle turn leaves it be: it is live once near", async () => {
  const { click, picked } = await hydrated(later(Tile), 9);
  await idle();
  assert.equal(setups, 0);
  seen[0]!();
  assert.equal(setups, 1);
  click();
  assert.deepEqual(picked, [9]);
});

test("called near with the others, it is live, though not seen and before any idle turn: a page about to scroll to it can light it", async () => {
  const { click, picked } = await hydrated(later(Tile));
  await allNear();
  assert.equal(setups, 1);
  click();
  assert.deepEqual(picked, [1]);
});

test("a prop that changes before draws it anew, live", async () => {
  const { n, button, click, picked } = await hydrated(later(Tile));
  n.value = 2;
  await nextTick();
  assert.equal(button().textContent, "tuile 2");
  click();
  assert.deepEqual(picked, [2]);
});

test("gone before it was live, it waits for nothing", async () => {
  await hydrated(later(Tile));
  app!.unmount(); app = undefined;
  seen[0]!();
  await idle();
  assert.equal(setups, 0);
});

test("elsewhere than on a page that hydrates, it is drawn as the component is, and again for its props alone", async () => {
  const { find, set, updates } = await mount(defineComponent({ props: { n: { type: Number, required: true }, other: Number }, setup: (p) => () => h(Soon, { n: p.n, onPick: () => p.other }) }), { n: 1, other: 1 });
  assert.equal(find("button")!.textContent, "tuile 1");
  updates();
  await set({ other: 2 });
  const drawn = updates();
  assert.deepEqual([drawn.Tile, drawn.AsyncComponentWrapper], [undefined, undefined], "a listener its page made anew draws it not again");
});
const Soon = later(Tile);
