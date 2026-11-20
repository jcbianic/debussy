import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, tick, startEach } from "../../../../test/composable.ts";
import { relationsFixture } from "../../../../test/relations.ts";
import { useCardInstruments } from "./useCardInstruments.ts";

startEach(import.meta.url);

const PATH = "GET /api/cards/42/instruments";
const wanted = (...p: [string, string][]) => p.map(([party, signature]) => ({ party, signature }));

test("the tools of the centre are read once its view is shown, and not before", async () => {
  gateway.on(PATH, relationsFixture.instruments());
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useCardInstruments(() => "42", () => wanted(["assignment:1", "1:done"]), () => shown.value));
  await settle();
  assert.equal(gateway.to(PATH).length, 0);
  shown.value = true;
  await settle();
  assert.equal(gateway.to(PATH).length, 1);
  assert.equal(result.reads.value["assignment:1"]?.tools.length, 2);
  await unmount();
});

test("a delegate that is chosen is read too, once; the centre is not read again for it", async () => {
  gateway.on(PATH, relationsFixture.instruments());
  const who = ref(wanted(["assignment:1", "1:done"]));
  const { unmount } = await mountComposable(() => useCardInstruments(() => "42", () => who.value, () => true));
  await settle();
  who.value = wanted(["assignment:1", "1:done"], ["assignment:3", "1:done"]);
  await settle();
  assert.deepEqual(gateway.to(PATH).map((c) => c.query?.party), ["assignment:1", "assignment:3"]);
  await unmount();
});

test("read again when the runs of a party change, never on a tick", async () => {
  gateway.on(PATH, relationsFixture.instruments());
  const who = ref(wanted(["assignment:1", "1:running"]));
  const { unmount } = await mountComposable(() => useCardInstruments(() => "42", () => who.value, () => true));
  await settle();
  await tick(2000);
  await tick(10_000);
  assert.equal(gateway.to(PATH).length, 1, "a run that goes on is not read in a loop");
  who.value = wanted(["assignment:1", "2:done"]);
  await settle();
  assert.equal(gateway.to(PATH).length, 2);
  who.value = wanted(["assignment:1", "2:done"]);
  await settle();
  assert.equal(gateway.to(PATH).length, 2, "the same runs: the same reading");
  await unmount();
});

test("a reading that fails is shown unreadable, not as nothing", async () => {
  gateway.on(PATH, () => { throw gateway.failure(500, "no trace"); });
  const { result, unmount } = await mountComposable(() => useCardInstruments(() => "42", () => wanted(["assignment:1", "1:done"]), () => true));
  await settle();
  assert.equal(result.reads.value["assignment:1"]?.readable, false);
  await unmount();
});
