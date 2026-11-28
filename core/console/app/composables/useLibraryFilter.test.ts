import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, nuxt, settle, shallowRef, startEach } from "../../test/composable.ts";
import { useLibraryFilter } from "./useLibraryFilter.ts";

startEach(import.meta.url);

test("the source is the address's; choosing one writes it there and keeps the rest of the query, and none removes it", async () => {
  nuxt.route.query = { x: "1" };
  const { result, unmount } = await mountComposable(() => useLibraryFilter(() => ["acme/s"]));
  assert.deepEqual(result.filter.value, { source: "" });
  await result.setSource("acme/s");
  assert.deepEqual(nuxt.route.query, { x: "1", source: "acme/s" });
  assert.deepEqual(result.filter.value, { source: "acme/s" });
  await result.setSource("");
  assert.deepEqual(nuxt.route.query, { x: "1" });
  await unmount();
});

test("a source no longer plugged is taken out of the address once the sources are read", async () => {
  nuxt.route.query = { source: "gone/s", x: "1" };
  const known = shallowRef<string[] | null>(null);
  const { unmount } = await mountComposable(() => useLibraryFilter(() => known.value));
  assert.deepEqual(nuxt.route.query, { source: "gone/s", x: "1" }, "nothing is known yet: nothing is taken out");
  known.value = ["acme/s"];
  await settle();
  assert.deepEqual(nuxt.route.query, { x: "1" });
  await unmount();
});

test("a source still plugged stays in the address, and so does one while the sources could not be read", async () => {
  nuxt.route.query = { source: "acme/s" };
  const known = shallowRef<string[] | null | undefined>(undefined);
  const { unmount } = await mountComposable(() => useLibraryFilter(() => known.value));
  known.value = null;   // a failed read: no list
  await settle();
  assert.deepEqual(nuxt.route.query, { source: "acme/s" });
  known.value = ["acme/s", "b/t"];
  await settle();
  assert.deepEqual(nuxt.route.query, { source: "acme/s" });
  await unmount();
});
