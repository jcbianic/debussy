import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, nuxt, settle, shallowRef, startEach } from "../../../../test/composable.ts";
import { useCardView } from "./useCardView.ts";

startEach(import.meta.url);

test("415:C8 ?view=source survives a reload: the address is the view", async () => {
  nuxt.route.query = { view: "source" };
  const { result, unmount } = await mountComposable(() => useCardView(() => ["formatted", "source"]));
  assert.equal(result.view.value, "source");
  assert.equal(nuxt.navigations.length, 0);
  await unmount();
});

test("an unknown value in the address reads as Formatted, and is not rewritten", async () => {
  nuxt.route.query = { view: "nonsense" };
  const { result, unmount } = await mountComposable(() => useCardView(() => ["formatted", "source"]));
  assert.equal(result.view.value, "formatted");
  assert.equal(nuxt.navigations.length, 0);
  await unmount();
});

test("choosing a view writes it next to the rest of the address, and Formatted takes it out", async () => {
  nuxt.route.query = { vue: "cadrage", v: "2" };
  const { result, unmount } = await mountComposable(() => useCardView(() => ["formatted", "source", "changes"]));
  result.view.value = "changes";
  assert.deepEqual(nuxt.navigations.at(-1), { query: { vue: "cadrage", v: "2", view: "changes" } });
  result.view.value = "formatted";
  assert.deepEqual(nuxt.navigations.at(-1), { query: { vue: "cadrage", v: "2", view: undefined } });
  await unmount();
});

test("415:C8 ?view=changes survives a reload while the source is not read yet", async () => {
  nuxt.route.query = { view: "changes" };
  const offered = shallowRef<("formatted" | "source" | "changes")[] | null>(null);
  const { result, unmount } = await mountComposable(() => useCardView(() => offered.value));
  assert.equal(result.view.value, "changes");   // not read: the address is believed
  assert.equal(nuxt.navigations.length, 0);   // and kept
  offered.value = ["formatted", "source", "changes"];
  await settle();
  assert.equal(result.view.value, "changes");
  assert.equal(nuxt.navigations.length, 0);
  await unmount();
});

test("a view the version does not offer, once its source is read, falls back on Formatted and the address follows", async () => {
  nuxt.route.query = { vue: "cadrage", view: "changes" };
  const offered = shallowRef<("formatted" | "source" | "changes")[] | null>(null);
  const { result, unmount } = await mountComposable(() => useCardView(() => offered.value));
  offered.value = ["formatted", "source"];
  await settle();
  assert.equal(result.view.value, "formatted");
  assert.deepEqual(nuxt.navigations.at(-1), { query: { vue: "cadrage", view: undefined } });
  await unmount();
});
