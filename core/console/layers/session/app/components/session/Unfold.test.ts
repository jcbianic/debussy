// 341:B1 — every place that draws a conversation unfolds a cut text: the panel of a thread (ThreadPane) and the inspector of a sub-session (Inspect), as the region does.
import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick, ref } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import Inspect from "./Inspect.vue";
import ThreadPane from "./ThreadPane.vue";

startEach(import.meta.url);

const WHOLE = "tout ce qui fut dit, jusqu'au bout";
const chat = {
  runs: [{ n: 1, id: "r1", status: "done", live: false, failed: false, start: "2026-01-01T00:00:00Z", end: "2026-01-01T00:01:00Z", cost: null, models: [], debussy: "", applied: null, turns: null, asked: [],
    result: "fini", steps: [{ say: "un extrait", say_size: 7412, say_cut: true, tool: null }] }],
  queue: [], last: null, persona: null, waiting: false,
} as never;
const serve = () => gateway.on("GET /api/sessions/s1/verbatim", { session: "s1", runs: [{ n: 1, id: "r1", read: true, told: [], result: "", steps: [{ i: 0, say: WHOLE, tool: null }] }] });
const unfold = async (find: (s: string) => Element | null) => {
  (find(".work__line") as HTMLElement).click();
  await nextTick();
  (find("[data-test=say-more]") as HTMLElement).click();
  await settle();
};

test("a thread's panel unfolds a cut say to its whole", async () => {
  (globalThis as Record<string, unknown>).useStickyScroll = () => ({ atBottom: ref(true), measure() {}, toBottom() {}, follow() {}, leave() {} });
  serve();
  const { find } = await mount(ThreadPane, { title: "t", session: "s1", chat, error: false, now: 0, persona: null });
  await unfold(find);
  assert.equal(gateway.to("GET /api/sessions/s1/verbatim").length, 1);
  assert.match(find(".say__text")?.textContent ?? "", /jusqu'au bout/);
});

test("the inspector of a sub-session unfolds a cut say to its whole", async () => {
  (globalThis as Record<string, unknown>).useStickyScroll = () => ({ atBottom: ref(true), measure() {}, toBottom() {}, follow() {}, leave() {} });
  serve();
  const { find } = await mount(Inspect, { id: "s1", name: "sous", chat, now: 0 });
  await unfold(find);
  assert.match(find(".say__text")?.textContent ?? "", /jusqu'au bout/);
});
