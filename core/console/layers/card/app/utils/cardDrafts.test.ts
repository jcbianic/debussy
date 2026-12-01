
import { test } from "node:test";
import assert from "node:assert/strict";
import { cardDraftFrom, cardDraftSent, cardDraftsRead, cardDraftState } from "./cardDrafts.ts";
const draft = (more: object = {}) => ({ option: "", other: false, free: "", notes: {}, ...more });

test("drafts are read back whole or not at all: what is not sound is left out", () => {
  const ok = { answers: { 7: { mobile: draft({ option: "keep", notes: { keep: "Trop large." } }), bad: { option: 1 } } } };
  assert.deepEqual(cardDraftsRead(JSON.stringify(ok)), { answers: { 7: { mobile: ok.answers[7].mobile } }, boxes: {} });
  for (const raw of [null, "not json", "[]", "3", JSON.stringify({ answers: 1, boxes: [] })]) assert.deepEqual(cardDraftsRead(raw), { answers: {}, boxes: {} });
});

test("a draft kept in the former shape, { option, other, note }, is dropped", () => {
  const former = { option: "keep", other: false, note: "x" };
  assert.deepEqual(cardDraftsRead(JSON.stringify({ answers: { 7: { mobile: former } }, boxes: {} })), { answers: { 7: {} }, boxes: {} });
  assert.deepEqual(cardDraftsRead(JSON.stringify({ answers: {}, boxes: { "t:b": { drafts: { q: former }, prints: { q: "p" } } } })), { answers: {}, boxes: {} });
});

test("a draft begins from the answer: an option and its note, or a free text when there is no option", () => {
  assert.deepEqual(cardDraftFrom(null), draft());
  assert.deepEqual(cardDraftFrom({ option: "keep", note: "Trop large." }), draft({ option: "keep", notes: { keep: "Trop large." } }));
  assert.deepEqual(cardDraftFrom({ option: "keep", note: "" }), draft({ option: "keep" }));
  assert.deepEqual(cardDraftFrom({ option: "", note: "Ni l'un" }), draft({ other: true, free: "Ni l'un" }));
});

test("a draft says whether it is an answer: « Autre » with blanks only is to complete", () => {
  assert.equal(cardDraftState(draft()), "none");
  assert.equal(cardDraftState(draft({ option: "a" })), "done");
  assert.equal(cardDraftState(draft({ option: "a", notes: { a: "x" } })), "done");
  assert.equal(cardDraftState(draft({ other: true, free: "   " })), "todo");
  assert.equal(cardDraftState(draft({ other: true, free: " un mot " })), "done");
  assert.equal(cardDraftState(draft({ option: "a", other: true })), "todo");   // « Autre » keeps the option aside, it is the one that counts
});

test("what is sent is the free text with no option, or the option and its own note, never another's", () => {
  assert.deepEqual(cardDraftSent(draft({ option: "a", notes: { a: " pour a ", b: "pour b" } })), { option: "a", note: "pour a" });
  assert.deepEqual(cardDraftSent(draft({ option: "b", notes: { a: "pour a" } })), { option: "b", note: "" });
  assert.deepEqual(cardDraftSent(draft({ option: "a", other: true, free: " Ni l'un ", notes: { a: "pour a" } })), { option: "", note: "Ni l'un" });
});
