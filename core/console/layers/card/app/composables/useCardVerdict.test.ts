import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, tick, startEach } from "../../../../test/composable.ts";
import { AWAITED, GROUPS, detail } from "../../test/fixtures.ts";
import { useCardVerdict, useCardVerdictBand } from "./useCardVerdict.ts";

startEach(import.meta.url);

const answered = GROUPS.map((g) => ({ ...g, types: g.types.map((t) => ({ ...t, open: 0 })) }));
const serve = (id: number, more = {}) => gateway.on(`GET /api/cards/${id}`, detail({ card: { ...detail().card, id }, groups: answered, awaited: [AWAITED], ...more }));

test("the band is unfolded by default; the page folds, unfolds and toggles it, and another card opens it again", async () => {
  serve(7); serve(8);
  const id = ref("7");
  const { result, unmount } = await mountComposable(() => useCardVerdictBand(() => id.value));
  await settle();
  assert.equal(result.open.value, true);
  result.toggle();
  assert.equal(result.open.value, false);
  result.unfold();
  assert.equal(result.open.value, true);
  result.toggle();
  id.value = "8";
  await tick(0);
  assert.equal(result.open.value, true, "folded on a card, it is not folded on the next");
  await unmount();
});

test("560:C6 the band waits by cardVerdictWaits and is shown while it waits; with no decision awaited it is not", async () => {
  serve(7); serve(8, { awaited: [] });
  const id = ref("7");
  const { result, unmount } = await mountComposable(() => useCardVerdictBand(() => id.value));
  await settle();
  assert.deepEqual([result.waits.value, result.shown.value], [true, true]);
  id.value = "8";
  await settle();
  assert.deepEqual([result.waits.value, result.shown.value], [false, false]);
  await unmount();
});

test("the consequences are folded at first, and what the viewer chose holds from one card to another: it is a cookie, which the server reads", async () => {
  serve(7); serve(8); serve(9);
  const id = ref("7");
  const first = await mountComposable(() => useCardVerdict(() => id.value));
  await settle();
  assert.equal(first.result.consequences.value, false);
  first.result.consequences.value = true;
  id.value = "8";
  await tick(0);
  assert.equal(first.result.consequences.value, true);
  const second = await mountComposable(() => useCardVerdict(() => "9"));   // another page, as after a reload: the cookie is read
  assert.equal(second.result.consequences.value, true);
  await second.unmount();
  await first.unmount();
});
