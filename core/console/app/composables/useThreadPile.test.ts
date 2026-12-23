import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, settle, startEach } from "../../test/composable.ts";
import type { HomeThread, HomeThreadGroup } from "../utils/home.ts";
import { useThreadPile } from "./useThreadPile.ts";

startEach(import.meta.url);

const th = (key: string, o: Partial<HomeThread> = {}): HomeThread => ({ key, type: "conversation", state: "director", agent: "Ravel", title: `Titre ${key}`, place: "", since: "", minutes: 1, session: `s-${key}`, ...o });
const group = (key: string, rows: HomeThread[]) => ({ key, rows }) as unknown as HomeThreadGroup;

const setup = async (rows: HomeThread[], other: HomeThread[] = []) => {
  const groups = ref([group("board:x", rows), group("off", other)]);
  const folded = ref<string[]>([]);
  const threads = ref([...rows, ...other]);
  const gone = ref<Record<string, HomeThread>>({});
  const filter = ref(0);
  const m = await mountComposable(() => useThreadPile({ groups: () => groups.value, folded: () => folded.value, threads: () => threads.value, gone: () => gone.value, filter: () => filter.value }));
  return { ...m, p: m.result, groups, folded, threads, gone, filter };
};

test("631:C5 next goes to the conversation drawn just after, in another group too; on the last there is none", async () => {
  const { p, unmount } = await setup([th("a"), th("card:1", { card: 1 })], [th("c")]);
  assert.equal(p.at.value, null);
  p.show("a");
  assert.equal(p.current.value!.title, "Titre a");
  assert.deepEqual(p.place.value, { at: 1, of: 2, prev: null, next: "c" });
  p.step(1);
  assert.equal(p.at.value, "c");
  assert.equal(p.place.value!.next, null);
  p.step(1);
  assert.equal(p.at.value, "c");
  p.hide();
  assert.equal(p.current.value, null);
  await unmount();
});

test("631:C7 closing the one read shows the next and remembers it; the last one stays", async () => {
  const { p, unmount } = await setup([th("a"), th("b")]);
  p.show("a");
  p.closed("a", "done");
  assert.equal(p.at.value, "b");
  assert.deepEqual(p.last.value, { key: "a", title: "Titre a", outcome: "done" });
  assert.deepEqual(p.place.value, { at: 1, of: 1, prev: null, next: null });
  p.closed("b", "dropped");
  assert.equal(p.at.value, "b", "nothing after it: it stays");
  assert.equal(p.last.value, null);
  p.show("a");
  assert.equal(p.place.value!.of, 2, "read again, it is back in the suite");
  await unmount();
});

test("631:C7 closing another row from the list takes it out of the suite and moves nothing", async () => {
  const { p, unmount } = await setup([th("a"), th("b"), th("c")]);
  p.show("a");
  p.closed("b", "done");
  assert.equal(p.at.value, "a");
  assert.equal(p.place.value!.next, "c");
  await unmount();
});

test("a conversation that left the list is still read, at its place; held closed, it is read closed", async () => {
  const { p, unmount, groups, gone } = await setup([th("a"), th("b"), th("c")]);
  p.show("b");
  assert.equal(p.place.value!.at, 2);
  gone.value = { b: th("b", { state: "closed", outcome: "done", trace: "closed" }) };
  assert.equal(p.current.value!.state, "closed");
  gone.value = {};
  groups.value = [group("board:x", [th("a"), th("c")])];
  await settle();
  assert.deepEqual(p.place.value, { at: 2, of: 3, prev: "a", next: "c" });
  await unmount();
});

test("a change of filter starts the suite again: what was closed is no longer set aside", async () => {
  const { p, unmount, filter } = await setup([th("a"), th("b")]);
  p.show("a");
  p.closed("a", "done");
  filter.value++;
  await settle();
  assert.equal(p.last.value, null);
  assert.equal(p.place.value!.of, 2);
  await unmount();
});

test("a filter that does not list the one read starts from zero: still read, apart from the suite, and next leads to the first", async () => {
  const { p, unmount, filter, groups } = await setup([th("a"), th("b")]);
  p.show("b");
  groups.value = [group("board:x", [th("x"), th("y")])];
  filter.value++;
  await settle();
  assert.equal(p.current.value!.key, "b");
  assert.deepEqual(p.place.value, { at: 0, of: 2, prev: null, next: "x" });
  p.step(1);
  assert.deepEqual(p.place.value, { at: 1, of: 2, prev: null, next: "y" });
  await unmount();
});
