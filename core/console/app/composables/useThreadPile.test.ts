import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, settle, startEach } from "../../test/composable.ts";
import type { HomeThread } from "../utils/home.ts";
import { useThreadPile } from "./useThreadPile.ts";

startEach(import.meta.url);

const th = (key: string, o: Partial<HomeThread> = {}): HomeThread => ({ key, type: "conversation", state: "director", agent: "Ravel", title: key, place: "", since: "", minutes: 1, session: `s-${key}`, ...o });
const from = { scope: "" as const, types: ["conversation", "board", "instance", "learning", "request"] as const };

const setup = async (initial: HomeThread[]) => {
  const threads = ref(initial);
  const keep = ref(true);
  const m = await mountComposable(() => useThreadPile({ threads: () => threads.value, keep: () => keep.value }));
  return { ...m, threads, keep };
};

test("showing a thread opens the panel on it, and says its place in the suite; a step changes the thread without closing", async () => {
  const { result: p, unmount, threads } = await setup([th("a"), th("b"), th("c")]);
  assert.equal(p.open.value, false);
  assert.equal(p.current.value, null);
  p.show(threads.value[0]!, from);
  assert.equal(p.open.value, true);
  assert.equal(p.current.value!.key, "a");
  assert.deepEqual(p.place.value, { at: 1, of: 3, prev: null, next: "b" });
  p.step(1);
  assert.equal(p.current.value!.key, "b");
  assert.equal(p.open.value, true);
  p.step(-1);
  p.step(-1);
  assert.equal(p.current.value!.key, "a", "stays at the first");
  await unmount();
});

test("the suite follows the filter of the opening: only what the list showed", async () => {
  const { result: p, unmount, threads } = await setup([th("a"), th("b", { state: "agent" }), th("c")]);
  p.show(threads.value[0]!, { scope: "hand", types: from.types });
  assert.equal(p.place.value!.of, 2);
  p.step(1);
  assert.equal(p.current.value!.key, "c");
  await unmount();
});

test("a draft is kept by thread: found again after +1 then −1, and forgotten when the Home is left", async () => {
  const { result: p, unmount, threads, keep } = await setup([th("a"), th("b")]);
  p.show(threads.value[0]!, from);
  p.draft.value = "à moitié écrit";
  p.step(1);
  assert.equal(p.draft.value, "");
  p.step(-1);
  assert.equal(p.draft.value, "à moitié écrit");
  keep.value = false;
  await settle();
  assert.equal(p.draft.value, "");
  await unmount();
});

test("a thread that a later read loses is still shown as it was last known", async () => {
  const { result: p, unmount, threads } = await setup([th("a"), th("b")]);
  p.show(threads.value[0]!, from);
  threads.value = [th("a")];
  await settle();
  assert.equal(p.place.value!.of, 2);
  p.step(1);
  assert.equal(p.current.value!.title, "b");
  await unmount();
});

test("a reply that changes the state of the thread leaves the suite where it was", async () => {
  const { result: p, unmount, threads } = await setup([th("a"), th("b"), th("c")]);
  p.show(threads.value[0]!, from);
  threads.value = [th("b"), th("c"), th("a", { state: "agent" })];
  await settle();
  assert.deepEqual(p.place.value, { at: 1, of: 3, prev: null, next: "b" });
  await unmount();
});

test("after a closing the current thread is the next one; at the end of the pile there is none and `end` is true, with the tally", async () => {
  const { result: p, unmount, threads } = await setup([th("a"), th("b"), th("c")]);
  p.show(threads.value[1]!, from);
  p.replied("b");
  p.closed("b", "done");
  assert.equal(p.current.value!.key, "c");
  assert.deepEqual(p.place.value, { at: 2, of: 2, prev: "a", next: null });
  assert.equal(p.end.value, false);
  p.closed("c", "dropped");
  assert.equal(p.current.value, null);
  assert.equal(p.end.value, true);
  assert.equal(p.open.value, true);
  assert.equal(p.left.value, 1);
  assert.deepEqual(p.tally.value, { done: 1, dropped: 1, replied: ["b"] });
  p.step(-1);
  assert.equal(p.current.value!.key, "a");
  assert.equal(p.end.value, false);
  await unmount();
});
