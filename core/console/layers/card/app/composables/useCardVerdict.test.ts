import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useCardVerdict } from "./useCardVerdict.ts";

startEach(import.meta.url);

test("the verdict band is unfolded by default; the page folds, unfolds and toggles it, and another card opens it again", async () => {
  const id = ref("7");
  const { result, unmount } = await mountComposable(() => useCardVerdict(id));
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

test("the consequences are folded at first, and what the viewer chose holds from one card to another: it is a cookie, which the server reads", async () => {
  const id = ref("7");
  const first = await mountComposable(() => useCardVerdict(id));
  assert.equal(first.result.consequences.value, false);
  first.result.consequences.value = true;
  id.value = "8";
  await tick(0);
  assert.equal(first.result.consequences.value, true);
  const second = await mountComposable(() => useCardVerdict(ref("9")));   // another page, as after a reload: the cookie is read
  assert.equal(second.result.consequences.value, true);
  await second.unmount();
  await first.unmount();
});
