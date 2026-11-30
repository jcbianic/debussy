import { test } from "node:test";
import assert from "node:assert/strict";
import { cardDraftsRead, cardDraftTyped } from "./cardDrafts.ts";
test("drafts are read back whole or not at all: what is not sound is left out", () => {
  const ok = { answers: { 7: { mobile: { option: "keep", other: false, note: "" }, bad: { option: 1 } } } };
  assert.deepEqual(cardDraftsRead(JSON.stringify(ok)), { answers: { 7: { mobile: ok.answers[7].mobile } }, boxes: {} });
  for (const raw of [null, "not json", "[]", "3", JSON.stringify({ answers: 1, boxes: [] })]) assert.deepEqual(cardDraftsRead(raw), { answers: {}, boxes: {} });
});

test("a text typed with no option chosen chooses « Autre… »; after an option it stays that option's note", () => {
  assert.deepEqual(cardDraftTyped({ option: "", other: false, note: "" }, "Ni l'un"), { option: "", other: true, note: "Ni l'un" });
  assert.deepEqual(cardDraftTyped({ option: "a", other: true, note: "x" }, "y"), { option: "", other: true, note: "y" });
  assert.deepEqual(cardDraftTyped({ option: "a", other: false, note: "" }, "parce que"), { option: "a", other: false, note: "parce que" });
});
