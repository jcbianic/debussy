import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { useCardVersion } from "./useCardVersion.ts";

startEach(import.meta.url);

const shelf = { versions: [{ n: 1 }, { n: 2 }, { n: 3 }] };

test("the version shown is read from ?v=, else the newest, and an unknown or unreadable one is the newest", async () => {
  const { result, unmount } = await mountComposable(() => useCardVersion(() => shelf));
  assert.equal(result.shown.value, 3);
  nuxt.route.query = { v: "1" };
  assert.equal(result.shown.value, 1);
  for (const v of ["7", "abc", ""]) { nuxt.route.query = { v }; assert.equal(result.shown.value, 3, v); }
  await settle();
  await unmount();
});

test("no shelf, nothing shown", async () => {
  const { result, unmount } = await mountComposable(() => useCardVersion(() => undefined));
  assert.equal(result.shown.value, 0);
  await unmount();
});

test("showing a version writes it in the address, replacing the entry and keeping the rest", async () => {
  nuxt.route.query = { vue: "framing" };
  const { result, unmount } = await mountComposable(() => useCardVersion(() => shelf));
  await result.show(2);
  assert.deepEqual(nuxt.navigations.at(-1), { query: { vue: "framing", v: "2" } });
  await unmount();
});

test("what arrives after the type was opened is fresh and moves nothing, and showing it makes it known", async () => {
  const live = ref({ versions: [{ n: 1 }, { n: 2 }] });
  const { result, unmount } = await mountComposable(() => useCardVersion(() => live.value, () => "1/demo"));
  assert.deepEqual([result.shown.value, result.fresh.value], [2, []]);
  live.value = { versions: [{ n: 1 }, { n: 2 }, { n: 3 }] };
  await settle();
  assert.deepEqual([result.shown.value, result.fresh.value], [2, [3]]);
  live.value = { versions: [{ n: 1 }, { n: 2 }, { n: 3 }, { n: 4 }] };
  await settle();
  assert.deepEqual([result.shown.value, result.fresh.value], [2, [3, 4]]);
  nuxt.route.query = { v: "3" };
  await settle();
  assert.deepEqual([result.shown.value, result.fresh.value], [3, [4]], "showing 3 knows 3, not 4");
  nuxt.route.query = { v: "1" };
  await settle();
  assert.deepEqual(result.fresh.value, [4], "an older version takes no mark away");
  nuxt.route.query = { v: "4" };
  await settle();
  assert.deepEqual(result.fresh.value, []);
  await unmount();
});

test("another tab or card starts afresh on its newest, with nothing new", async () => {
  nuxt.route.query = {};
  const live = ref({ versions: [{ n: 1 }, { n: 2 }] });
  const scope = ref("1/demo");
  const { result, unmount } = await mountComposable(() => useCardVersion(() => live.value, () => scope.value));
  live.value = { versions: [{ n: 1 }, { n: 2 }, { n: 3 }] };
  await settle();
  assert.deepEqual(result.fresh.value, [3]);
  scope.value = "1/other";
  await settle();
  assert.deepEqual([result.shown.value, result.fresh.value], [3, []]);
  await unmount();
});

test("a type that is empty when opened pins on its first version, which is not new", async () => {
  nuxt.route.query = {};
  const live = ref<{ versions: { n: number }[] }>({ versions: [] });
  const { result, unmount } = await mountComposable(() => useCardVersion(() => live.value, () => "1/demo"));
  live.value = { versions: [{ n: 1 }] };
  await settle();
  assert.deepEqual([result.shown.value, result.fresh.value], [1, []]);
  await unmount();
});
