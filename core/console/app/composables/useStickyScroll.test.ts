import { test } from "node:test";
import assert from "node:assert/strict";
import { createApp, defineComponent, nextTick, ref } from "vue";
import { useStickyScroll } from "./useStickyScroll.ts";

function mounted() {
  const calls: { top: number; behavior?: string }[] = [];
  const el = { scrollHeight: 900, scrollTop: 0, clientHeight: 400, scrollTo: (o: { top: number; behavior?: string }) => { calls.push(o); el.scrollTop = Math.min(o.top, el.scrollHeight - el.clientHeight); } };
  let api!: ReturnType<typeof useStickyScroll>;
  const Probe = defineComponent({ setup() { api = useStickyScroll(ref(el as unknown as HTMLElement)); return () => null; } });
  createApp(Probe).mount(document.createElement("div"));
  return { api, calls, el };
}

test("a thread opens at its bottom, and again a moment later when the layout may have grown", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { calls } = mounted();
  await Promise.resolve();
  t.mock.timers.tick(150);
  await Promise.resolve();
  assert.deepEqual(calls.map((c) => c.top), [900, 900]);
});

test("a reader who jumped elsewhere within that moment is not pulled back down", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { api, calls, el } = mounted();
  await nextTick();
  await nextTick();
  api.leave();
  el.scrollTop = 120;
  t.mock.timers.tick(150);
  await Promise.resolve();
  assert.deepEqual(calls.map((c) => c.top), [900]);
  assert.equal(el.scrollTop, 120);
});

test("a thread that loses height stays on its end; one the reader went up in is left where it is", async () => {
  let resized!: () => void;
  const watched: unknown[] = [];
  const was = globalThis.ResizeObserver;
  (globalThis as Record<string, unknown>).ResizeObserver = class { constructor(seen: () => void) { resized = seen; } observe(e: unknown) { watched.push(e); } disconnect() {} };
  try {
    const { api, el, calls } = mounted();
    await nextTick();
    await nextTick();
    assert.deepEqual(watched, [el]);
    api.measure();
    el.clientHeight = 300;
    resized();
    await nextTick();
    assert.equal(calls.at(-1)!.top, 900);
    el.scrollTop = 100;   // the reader goes up
    api.measure();
    const before = calls.length;
    resized();
    await nextTick();
    assert.equal(calls.length, before);
  } finally { globalThis.ResizeObserver = was; }
});

test("the scroll toBottom made, its event coming after the thread has grown, does not let go of the end", async () => {
  const { api, el } = mounted();
  await nextTick();
  await nextTick();
  api.follow();
  await nextTick();
  el.scrollHeight = 1200;
  api.measure();
  assert.equal(api.atBottom.value, true);
});

test("a reader who goes down in what they unfolded is left there", async () => {
  const { api, el, calls } = mounted();
  await nextTick();
  await nextTick();
  api.measure();
  el.scrollHeight = 2000;   // unfolded under the reader
  el.scrollTop = 700;
  api.measure();
  const before = calls.length;
  api.follow();
  await nextTick();
  assert.equal(api.atBottom.value, false);
  assert.equal(calls.length, before);
});

test("a jump to a run lands at once and holds: what arrives before its scroll is heard of does not pull the reader back; at the end again, they are followed again", async () => {
  const { api, el, calls } = mounted();
  await nextTick();
  await nextTick();
  api.leave();
  el.scrollTop = 40;
  api.follow();   // a read arrives
  await nextTick();
  assert.deepEqual([calls.length, el.scrollTop], [1, 40]);
  api.measure();
  assert.equal(api.atBottom.value, false);
  await api.toBottom();
  api.measure();
  assert.deepEqual([api.atBottom.value, calls.at(-1)], [true, { top: 900 }], "no glide is asked for");
});
