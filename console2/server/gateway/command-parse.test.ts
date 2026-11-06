import assert from "node:assert/strict";
import { test } from "node:test";
import { ContractError, MAX_ANSWERS, parseCommand } from "../../contract/contract.ts";

// Toute carte neuve est orchestrée (Director, 2026-11-06) : plus de mode de carte, ni `board-cards` ni `problem.cardMode`.
const refused = (raw: unknown, field: string) =>
  assert.throws(() => parseCommand(raw), (e: unknown) => e instanceof ContractError && e.field === field);

test("problem : le champ cardMode n'existe plus, quelle que soit sa valeur", () => {
  assert.deepEqual(parseCommand({ kind: "problem", description: " x " }), { kind: "problem", description: "x" });
  refused({ kind: "problem", description: "x", cardMode: "orchestrated" }, "cardMode");
  refused({ kind: "problem", description: "x", context: "tempo", cardMode: "classic" }, "cardMode");
  assert.deepEqual(parseCommand({ kind: "problem", description: "x", screen: "/board/self" }), { kind: "problem", description: "x", screen: "/board/self" });
  refused({ kind: "problem", description: "x", screen: "a b" }, "screen");
  refused({ kind: "problem", description: "x", screen: 3 }, "screen");
  refused({ kind: "problem", description: "x", context: "tempo", screen: "/x" }, "screen");
});

test("board-cards : la commande n'est plus servie", () => {
  refused({ kind: "board-cards", context: "self", cards: "orchestrated" }, "kind");
  refused({ kind: "board-cards", context: "self", cards: "classic" }, "kind");
});

// Patch local n° 17 : `board-focus` règle le Mode présence d'un board (les Go des cartes orchestrées restent en réserve).
test("board-focus : accepté tel quel", () => {
  assert.deepEqual(parseCommand({ kind: "board-focus", context: "self", focus: true }), { kind: "board-focus", context: "self", focus: true });
  assert.deepEqual(parseCommand({ kind: "board-focus", context: "self", focus: false }), { kind: "board-focus", context: "self", focus: false });
});

test("board-focus : refusé", () => {
  refused({ kind: "board-focus", context: "self", focus: "on" }, "focus");
  refused({ kind: "board-focus", context: "self" }, "focus");
  refused({ kind: "board-focus", context: "self", focus: true, extra: 1 }, "extra");
  refused({ kind: "board-focus", context: "", focus: true }, "context");
  refused({ kind: "board-focus", focus: true }, "context");
});

// Patch local n° 13 : `answers` envoie en un lot les réponses du Director aux questions ouvertes d'une carte orchestrée.
test("answers : un lot de réponses (option, texte, ou les deux) est accepté, les textes rognés", () => {
  assert.equal(MAX_ANSWERS, 10);
  assert.deepEqual(
    parseCommand({ kind: "answers", task: "t1", answers: [{ question: "f1", optionId: "b" }, { question: "f2", text: " x " }, { question: "f3", optionId: "a", text: "y" }] }),
    { kind: "answers", task: "t1", answers: [{ question: "f1", optionId: "b" }, { question: "f2", text: "x" }, { question: "f3", optionId: "a", text: "y" }] },
  );
});

test("answers : une liste vide, trop longue, une question en double ou un champ en trop sont refusés", () => {
  const item = (i: number) => ({ question: `f${i}`, optionId: "a" });
  refused({ kind: "answers", task: "t1", answers: [] }, "answers");
  refused({ kind: "answers", task: "t1" }, "answers");
  refused({ kind: "answers", task: "t1", answers: Array.from({ length: MAX_ANSWERS + 1 }, (_, i) => item(i)) }, "answers");
  assert.equal(parseCommand({ kind: "answers", task: "t1", answers: Array.from({ length: MAX_ANSWERS }, (_, i) => item(i)) }).kind, "answers");
  refused({ kind: "answers", task: "t1", answers: [item(1), item(1)] }, "answers");
  refused({ kind: "answers", task: "t1", answers: [item(1)], extra: 1 }, "extra");
  refused({ kind: "answers", answers: [item(1)] }, "task");
});

test("answers : un élément sans option ni texte, avec une clé inconnue ou une question invalide est refusé avec son champ", () => {
  refused({ kind: "answers", task: "t1", answers: [{ question: "f1" }] }, "answers[0].optionId");
  refused({ kind: "answers", task: "t1", answers: [{ question: "f1", text: "  " }] }, "answers[0].text");
  refused({ kind: "answers", task: "t1", answers: [{ question: "f1", optionId: "a", foo: 1 }] }, "answers[0].foo");
  refused({ kind: "answers", task: "t1", answers: [{ question: "f1", optionId: "a" }, { question: "", optionId: "a" }] }, "answers[1].question");
  refused({ kind: "answers", task: "t1", answers: [{ question: "f1", optionId: "no good" }] }, "answers[0].optionId");
  refused({ kind: "answers", task: "t1", answers: ["f1"] }, "answers[0]");
});
