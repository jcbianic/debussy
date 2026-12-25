import { test } from "node:test";
import assert from "node:assert/strict";
import { createSSRApp, defineComponent, h } from "vue";
import { renderToString } from "vue/server-renderer";
import { idling } from "../../test/idle.ts";
import { mount } from "../../test/mount.ts";
import { firstRows, fromTop, listsDrawnTo, wholeOnDemand } from "./fromTop.ts";

const List = defineComponent({
  props: { n: { type: Number, required: true } },
  setup(p) {
    const drawn = fromTop(() => p.n, { first: 4, step: 2 });
    return () => h("ul", Array.from({ length: drawn.value }, (_, i) => h("li", { key: i }, `rang ${i}`)));
  },
});

const rows = (m: Awaited<ReturnType<typeof mount>>) => m.findAll("li").length;

test("a long list is drawn from its top, on the server too, then by slices at the browser's idle turns until it is whole", async (t) => {
  const idle = idling(t);
  assert.equal((await renderToString(createSSRApp(List, { n: 9 }))).match(/<li>/g)!.length, 4);
  const m = await mount(List, { n: 9 });
  const drawn = [rows(m)];
  while (idle.asked.size) { idle.turn(); await m.set({}); drawn.push(rows(m)); }
  assert.deepEqual(drawn, [4, 6, 8, 9]);
  m.unmount();
});

test("a short list is whole at once and asks nothing of the browser", async (t) => {
  const idle = idling(t);
  const m = await mount(List, { n: 4 });
  assert.deepEqual([rows(m), idle.asked.size], [4, 0]);
  m.unmount();
});

test("a whole list that a poll makes longer or shorter by a few rows stays whole; a long one in its place starts from its top", async (t) => {
  const idle = idling(t);
  const m = await mount(List, { n: 9 });
  await listsDrawnTo();
  const drawn = [rows(m)];
  for (const n of [10, 8, 0, 30]) { await m.set({ n }); drawn.push(rows(m)); }
  assert.deepEqual(drawn, [9, 10, 8, 0, 4]);
  idle.turn();
  await m.set({});
  assert.equal(rows(m), 6);
  m.unmount();
});

test("before the page is scrolled to a row, every list of it is drawn whole; one that is gone asks nothing more of the browser", async (t) => {
  const idle = idling(t);
  const [one, other] = [await mount(List, { n: 9 }), await mount(List, { n: 30 })];
  await listsDrawnTo();
  assert.deepEqual([rows(one), rows(other)], [9, 30]);
  one.unmount(); other.unmount();
  idle.turn();
  const gone = await mount(List, { n: 9 });
  assert.equal(idle.asked.size, 1);
  gone.unmount();
  assert.equal(idle.asked.size, 0);
});

test("before the page is scrolled to a place, each of its lists is drawn a screen past it and no further, whatever stands under it", async (t) => {
  idling(t);
  const screen = window.innerHeight;
  const [m, low] = [await mount(List, { n: 30 }), await mount(List, { n: 30 })];
  const ends = (list: typeof m, from: number) => { list.find("ul")!.getBoundingClientRect = () => new DOMRect(0, from, 0, rows(list) * screen / 4); };   // four rows a screen
  ends(m, 0);
  ends(low, 3 * screen);
  const drawn: number[][] = [];
  for (const place of [0, screen, 2.5 * screen, 90 * screen]) { await listsDrawnTo(place); drawn.push([rows(m), rows(low)]); }
  assert.deepEqual(drawn, [[4, 4], [8, 4], [14, 4], [30, 30]]);
  m.unmount(); low.unmount();
});

test("a list that is gone is asked for nothing more", async (t) => {
  idling(t);
  let asked = 0;
  const m = await mount(defineComponent({ setup() { const drawn = fromTop(() => { asked++; return 9; }, { first: 4 }); return () => h("p", drawn.value); } }));
  m.unmount();
  const before = asked;
  await listsDrawnTo();
  assert.equal(asked, before);
});

test("the end of the page, the browser's search, a selection of all and a print find every list whole; another key does not", async (t) => {
  idling(t);
  const page = new EventTarget();
  wholeOnDemand(page);
  const after = async (e: Event) => { const m = await mount(List, { n: 30 }); page.dispatchEvent(e); await m.set({}); await new Promise((r) => setTimeout(r)); const n = rows(m); m.unmount(); return n; };
  const key = (key: string, mods: KeyboardEventInit = {}) => after(new KeyboardEvent("keydown", { key, ...mods }));
  assert.deepEqual([await key("End"), await key("f", { ctrlKey: true }), await key("F", { metaKey: true }), await key("a", { metaKey: true }), await key("ArrowDown", { metaKey: true }), await after(new Event("beforeprint"))], [30, 30, 30, 30, 30, 30]);
  assert.deepEqual([await key("f"), await key("ArrowDown"), await key("k", { metaKey: true })], [4, 4, 4]);
});

test("where the browser gives no idle turn (Safari), the slices come by a timer", async () => {
  const m = await mount(List, { n: 9 });
  for (let i = 0; i < 500 && rows(m) < 9; i++) await new Promise((r) => setTimeout(r, 10));
  assert.equal(rows(m), 9);
  m.unmount();
});

test("a list in groups is cut in the group its rows end in, and the groups below are not drawn", () => {
  const days = [{ day: "mardi", lines: [1, 2, 3] }, { day: "lundi", lines: [4, 5] }, { day: "dimanche", lines: [6] }];
  assert.deepEqual(firstRows(days, "lines", 4), [{ day: "mardi", lines: [1, 2, 3] }, { day: "lundi", lines: [4] }]);
  assert.deepEqual(firstRows(days, "lines", 3).map((d) => d.day), ["mardi"]);
  assert.deepEqual(firstRows(days, "lines", 60), days);
});
