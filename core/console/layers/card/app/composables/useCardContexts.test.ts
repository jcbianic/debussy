import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, startEach } from "../../../../test/composable.ts";
import { QUESTIONS, QUESTIONS_WIDE } from "../../test/fixtures.ts";
import { cardContextDeposit } from "../utils/cards.ts";
import { useCardContexts } from "./useCardContexts.ts";

startEach(import.meta.url);

test("nothing is unfolded at first; the act unfolds every wider context of the deposit, then folds them", async () => {
  const { result, unmount } = await mountComposable(() => useCardContexts(() => cardContextDeposit(QUESTIONS_WIDE)));
  assert.deepEqual([...result.contexts.value], []);
  result.toggle()!();
  assert.deepEqual([...result.contexts.value], ["12:mobile"]);
  result.toggle()!();
  assert.deepEqual([...result.contexts.value], []);
  await unmount();
});

test("a click that unfolded one makes the key unfold the others (a mixed state unfolds all)", async () => {
  const two = { ...cardContextDeposit(QUESTIONS_WIDE)!, questions: cardContextDeposit(QUESTIONS_WIDE)!.questions.map((q) => ({ ...q, background: "# Plus" })) };
  const { result, unmount } = await mountComposable(() => useCardContexts(() => two));
  result.contexts.value = new Set(["12:mobile"]);
  result.toggle()!();
  assert.deepEqual([...result.contexts.value].sort(), ["12:mobile", "12:tri"]);
  await unmount();
});

test("there is no act when the deposit has no wider context, or when there is no deposit", async () => {
  const deposit = ref(cardContextDeposit(QUESTIONS));
  const { result, unmount } = await mountComposable(() => useCardContexts(() => deposit.value));
  assert.equal(result.toggle(), undefined);
  deposit.value = cardContextDeposit(QUESTIONS_WIDE);
  assert.equal(typeof result.toggle(), "function");
  deposit.value = undefined;
  assert.equal(result.toggle(), undefined);
  await unmount();
});
