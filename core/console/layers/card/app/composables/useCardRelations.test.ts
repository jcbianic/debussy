import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, tick, startEach } from "../../../../test/composable.ts";
import { useCardRelations } from "./useCardRelations.ts";

startEach(import.meta.url);

const PATH = "GET /api/cards/42/relations";
const reading = (state: string) => ({ card: 42, start: "", end: "", live: true, root: "assignment:1", root_name: "card-42", messages: [], exchanges: [], parties: [{ key: "assignment:1", states: [{ at: "", state }] }] });

test("the relations are read once the Relations view is the one shown, and not before", async () => {
  gateway.on(PATH, reading("done"));
  const open = ref(false);
  const { result, unmount } = await mountComposable(() => useCardRelations(() => "42", () => open.value, () => null));
  await settle();
  assert.equal(gateway.to(PATH).length, 0, "another view is open");
  assert.equal(result.relations.value === null, true);
  open.value = true;
  await settle();
  assert.equal(gateway.to(PATH).length, 1);
  assert.equal(result.relations.value?.card, 42);
  await unmount();
});

test("read again while a party runs, no more once none does", async () => {
  gateway.on(PATH, reading("running"));
  const { unmount } = await mountComposable(() => useCardRelations(() => "42", () => true, () => null));
  await settle();
  await tick(2000);
  await tick(2000);
  assert.equal(gateway.to(PATH).length, 3, "a read, then one per tick while it runs");
  gateway.on(PATH, reading("done"));
  await tick(2000);
  assert.equal(gateway.to(PATH).length, 4, "the tick that sees it done is the last");
  await tick(2000);
  await tick(2000);
  assert.equal(gateway.to(PATH).length, 4, "at rest, nothing is read");
  await unmount();
});

test("read again when the card says its orchestrator's runs changed, even at rest: a delegate born appears without a reload", async () => {
  gateway.on(PATH, reading("done"));
  const moved = ref("1:done");
  const { unmount } = await mountComposable(() => useCardRelations(() => "42", () => true, () => moved.value));
  await settle();
  assert.equal(gateway.to(PATH).length, 1);
  moved.value = "2:running";
  await settle();
  assert.equal(gateway.to(PATH).length, 2);
  await unmount();
});
