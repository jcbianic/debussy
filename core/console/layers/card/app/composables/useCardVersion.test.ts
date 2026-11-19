import { test } from "node:test";
import assert from "node:assert/strict";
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
