import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, nuxt, settle, startEach } from "../../test/composable.ts";
import { useListPage } from "./useListPage.ts";

startEach(import.meta.url);

test("show and resize rewrite the address, and resize goes back to the first page", async () => {
  nuxt.route.query = { view: "x", page: "3", size: "25" };
  const { result, unmount } = await mountComposable(() => useListPage());
  assert.deepEqual(result.at.value, { page: 3, size: 25 });
  await result.show(4);
  assert.deepEqual(nuxt.route.query, { view: "x", page: "4", size: "25" });
  await result.resize(100);
  assert.deepEqual(nuxt.route.query, { view: "x", size: "100" });
  await unmount();
});

test("a prefix touches only its own keys", async () => {
  nuxt.route.query = { given_page: "2", received_page: "5" };
  const { result, unmount } = await mountComposable(() => useListPage("given_"));
  assert.deepEqual(result.at.value, { page: 2, size: 50 });
  await result.show(3);
  assert.deepEqual(nuxt.route.query, { given_page: "3", received_page: "5" });
  await unmount();
});

test("a page beyond the last goes back to the last, as soon as the total is known", async () => {
  nuxt.route.query = { page: "9", size: "25" };
  const total = ref(0);
  const known = ref(false);
  const { result, unmount } = await mountComposable(() => {
    const list = useListPage();
    return { list, bounds: list.bound(() => (known.value ? total.value : undefined)) };
  });
  await settle();
  assert.equal(nuxt.route.query.page, "9", "nothing moves while the total is unknown");
  total.value = 60;
  known.value = true;
  await settle();
  assert.equal(nuxt.route.query.page, "3");
  assert.equal(result.bounds.value.page, 3);
  await unmount();
});

test("a total already known when the page is opened brings the address back at once", async () => {
  nuxt.route.query = { page: "9", size: "25" };
  const { unmount } = await mountComposable(() => { const l = useListPage(); l.bound(() => 60); return l; });
  await settle();
  assert.equal(nuxt.route.query.page, "3");
  await unmount();
});
