import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, startEach } from "../../../../test/composable.ts";
import { useBoardAnswer } from "./useBoardAnswer.ts";

startEach(import.meta.url);

const written = (o = {}) => ({ entry: {}, told: "resumed", why: "", ...o });
const told = (o = {}) => ({ n: 1, name: "Schubert", outcome: "resumed", run: "", session: "s1", why: "", ...o });

test("an answer is written to the card's journal, the board is read again, and a toast says it went", async () => {
  gateway.on("POST /api/cards/12/journal", written());
  let read = 0;
  const { result, unmount } = await mountComposable(() => useBoardAnswer(async () => { read++; }));
  await result.answer(12, { kind: "answer", to: 4, text: "Oui." });
  assert.deepEqual(gateway.to("POST /api/cards/12/journal")[0]!.body, { kind: "answer", to: 4, text: "Oui." });
  assert.equal(read, 1);
  assert.match(nuxt.toasts[0]!.title, /Réponse envoyée/);
  await unmount();
});

test("633:C4 an answer the engine could not tell is a warning that says why", async () => {
  gateway.on("POST /api/cards/12/journal", written({ told: "held", why: "le poste est suspendu" }));
  const { result, unmount } = await mountComposable(() => useBoardAnswer(async () => {}));
  await result.answer(12, { kind: "answer", to: 4, text: "Oui." });
  assert.match(nuxt.toasts[0]!.description!, /le poste est suspendu/);
  assert.equal(nuxt.toasts[0]!.color, "warning");
  await unmount();
});

test("« Lui redire » posts the retell of the line and names who it was told to", async () => {
  gateway.on("POST /api/cards/12/journal/5/retell", told());
  const { result, unmount } = await mountComposable(() => useBoardAnswer(async () => {}));
  await result.retell(12, 5);
  assert.equal(gateway.to("POST /api/cards/12/journal/5/retell").length, 1);
  assert.match(nuxt.toasts[0]!.title, /Schubert/);
  await unmount();
});

test("a refusal is a toast with the engine's reason, and the board is not read again", async () => {
  gateway.on("POST /api/cards/12/journal/5/retell", () => { throw gateway.failure(422, "ce n'est pas une réponse routée"); });
  let read = 0;
  const { result, unmount } = await mountComposable(() => useBoardAnswer(async () => { read++; }));
  await result.retell(12, 5);
  assert.match(nuxt.toasts[0]!.description!, /pas une réponse routée/);
  assert.equal(nuxt.toasts[0]!.color, "error");
  assert.equal(read, 0);
  await unmount();
});
