import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useCardLinks } from "./useCardLinks.ts";

startEach(import.meta.url);

const merged = { links: [{ id: 7, kind: "pull", state: "merged", title: "Le tableau" }] };

test("the links are read once the page shows them, again when one is deposited and when the Director asks, never with no link", async () => {
  gateway.on("GET /api/cards/1/links", merged);
  const shown = ref<number[]>([]);
  const { result, unmount } = await mountComposable(() => useCardLinks(() => "1", () => shown.value));
  await settle();
  assert.equal(gateway.to("GET /api/cards/1/links").length, 0, "nothing deposited, nothing asked");
  shown.value = [7];
  await settle();
  assert.deepEqual(result.states.value, { 7: { id: 7, kind: "pull", state: "merged", title: "Le tableau" } });
  await settle();
  assert.equal(gateway.to("GET /api/cards/1/links").length, 1, "read once, not on every tick");
  shown.value = [7, 9];
  await settle();
  assert.equal(gateway.to("GET /api/cards/1/links").length, 2);
  gateway.on("GET /api/cards/1/links", { links: [{ id: 7, kind: "pull", state: "closed", title: "" }] });
  await result.read();
  assert.equal(result.states.value[7]!.state, "closed");
  shown.value = [];
  await settle();
  assert.deepEqual(result.states.value, {});
  await unmount();
});

test("a read that fails says why and leaves the states as they were", async () => {
  gateway.on("GET /api/cards/1/links", merged);
  const { result, unmount } = await mountComposable(() => useCardLinks(() => "1", () => [7]));
  await settle();
  gateway.on("GET /api/cards/1/links", () => { throw gateway.failure(404, "pas de carte 1"); });
  assert.equal(await result.read(), false);
  assert.equal(result.failure.value, "pas de carte 1");
  assert.equal(result.states.value[7]!.state, "merged");
  await unmount();
});

test("the links are read without fresh when the page shows them, and with fresh=1 when the Director asks", async () => {
  gateway.on("GET /api/cards/1/links", merged);
  const { result, unmount } = await mountComposable(() => useCardLinks(() => "1", () => [7]));
  await settle();
  assert.equal(gateway.to("GET /api/cards/1/links")[0]?.query?.fresh, undefined);
  await result.refresh();
  assert.deepEqual(gateway.to("GET /api/cards/1/links")[1]?.query, { fresh: 1 });
  await unmount();
});
