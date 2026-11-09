import { test } from "node:test";
import assert from "node:assert/strict";
import { createApp, defineComponent, nextTick, ref } from "vue";
import { useStickyScroll } from "./useStickyScroll.ts";

/** A scroller that records where it was told to go, mounted under a component so that `onMounted` runs. */
function mounted() {
  const calls: { top: number; behavior?: string }[] = [];
  const el = { scrollHeight: 900, scrollTop: 0, clientHeight: 400, scrollTo: (o: { top: number; behavior?: string }) => { calls.push(o); el.scrollTop = o.top; } };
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
  await nextTick();   // the first pass is done
  api.leave();
  el.scrollTop = 120;
  t.mock.timers.tick(150);
  await Promise.resolve();
  assert.deepEqual(calls.map((c) => c.top), [900]);   // the first pass alone
  assert.equal(el.scrollTop, 120);
});
