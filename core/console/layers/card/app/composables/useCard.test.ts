import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useCard } from "./useCard.ts";

startEach(import.meta.url);

test("what a prototype proposed is sent as an answer or a journal line; a refusal is said apart from the questionnaire's, and the next one goes", async () => {
  gateway.on("GET /api/cards/1", {});
  let answers = 0;
  gateway.on("POST /api/cards/1/answers", () => { if (++answers === 1) throw gateway.failure(422, "pas d'option « zzz »"); return {}; });
  gateway.on("POST /api/cards/1/journal", {});
  const { result, unmount } = await mountComposable(() => useCard(ref("1")));
  assert.equal(await result.prototyped({ type: "choice", artifact: 12, question: "tri", option: "zzz" }), false);
  assert.match(result.prototyping.failure.value, /pas d'option/);
  assert.equal(result.answering.failure.value, "", "the questionnaire's own error is not touched");
  assert.equal(await result.prototyped({ type: "choice", artifact: 12, question: "tri", option: "a", note: "Plus clair" }), true);
  assert.equal(result.prototyping.failure.value, "");
  assert.deepEqual(gateway.to("POST /api/cards/1/answers").at(-1)!.body, { artifact: 12, question: "tri", option: "a", note: "Plus clair" });
  assert.equal(await result.prototyped({ type: "note", text: "Trop dense" }), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/journal").at(-1)!.body, { kind: "prototype-answer", text: "Trop dense" });
  await settle();
  await unmount();
});

test("the answers of a questionnaire go in one send, a list, and the card is read again", async () => {
  gateway.on("GET /api/cards/1", {});
  gateway.on("POST /api/cards/1/answers", { count: 2 });
  const { result, unmount } = await mountComposable(() => useCard(ref("1")));
  const list = [{ artifact: 12, question: "mobile", option: "keep", note: "" }, { artifact: 12, question: "tri", option: "", note: "Autre chose" }];
  assert.equal(await result.answer(list), true);
  assert.equal(gateway.to("POST /api/cards/1/answers").length, 1);
  assert.deepEqual(gateway.to("POST /api/cards/1/answers")[0]!.body, list);
  assert.equal(await result.answer({ answers: list, closing: "Merci" }), true);   // with a closing word: one body, the word beside the answers
  assert.deepEqual(gateway.to("POST /api/cards/1/answers")[1]!.body, { answers: list, closing: "Merci" });
  await settle();
  await unmount();
});
