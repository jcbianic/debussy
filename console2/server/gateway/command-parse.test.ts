import assert from "node:assert/strict";
import { test } from "node:test";
import { ContractError, MAX_ANSWERS, parseCommand } from "../../contract/contract.ts";

// Patch local n° 15 : `problem.screen`, la page que le Director regarde (Self seulement, /^\S{1,200}$/).
test("problem : screen revient tel quel, pour Self (sans contexte ou « self »)", () => {
  assert.deepEqual(parseCommand({ kind: "problem", description: "x", screen: "/board/self" }), { kind: "problem", description: "x", screen: "/board/self" });
  assert.deepEqual(parseCommand({ kind: "problem", description: "x", context: "self", screen: "/a" }), { kind: "problem", description: "x", context: "self", screen: "/a" });
  assert.deepEqual(parseCommand({ kind: "problem", description: "x", screen: "/".padEnd(200, "a") }), { kind: "problem", description: "x", screen: "/".padEnd(200, "a") });
});

test("problem : screen est refusé avec un contexte de production, non chaîne, vide, avec un blanc ou de plus de 200 caractères", () => {
  refused({ kind: "problem", description: "x", context: "tempo", screen: "/board/tempo" }, "screen");
  refused({ kind: "problem", description: "x", screen: 12 }, "screen");
  refused({ kind: "problem", description: "x", screen: "" }, "screen");
  refused({ kind: "problem", description: "x", screen: "/a b" }, "screen");
  refused({ kind: "problem", description: "x", screen: "/".padEnd(201, "a") }, "screen");
});

test("problem : un champ inconnu reste refusé", () => {
  refused({ kind: "problem", description: "x", screen: "/a", extra: 1 }, "extra");
});

// Patch local n° 8 : `board-cards` règle comment naissent les nouvelles cartes d'un board.
const refused = (raw: unknown, field: string) =>
  assert.throws(() => parseCommand(raw), (e: unknown) => e instanceof ContractError && e.field === field);

test("problem : cardMode classic ou orchestrated, orchestrée sans contexte de production", () => {
  assert.deepEqual(parseCommand({ kind: "problem", description: " x ", cardMode: "orchestrated" }), { kind: "problem", description: "x", cardMode: "orchestrated" });
  assert.deepEqual(parseCommand({ kind: "problem", description: "x", context: "tempo", cardMode: "classic" }), { kind: "problem", description: "x", context: "tempo", cardMode: "classic" });
  refused({ kind: "problem", description: "x", cardMode: "fancy" }, "cardMode");
  refused({ kind: "problem", description: "x", context: "tempo", cardMode: "orchestrated" }, "cardMode");
});

test("board-cards : le mode des cartes est accepté tel quel", () => {
  assert.deepEqual(parseCommand({ kind: "board-cards", context: "self", cards: "orchestrated" }), { kind: "board-cards", context: "self", cards: "orchestrated" });
  assert.deepEqual(parseCommand({ kind: "board-cards", context: "self", cards: "classic" }), { kind: "board-cards", context: "self", cards: "classic" });
});

test("board-cards : un mode inconnu, un champ en trop, un contexte vide ou absent sont refusés", () => {
  refused({ kind: "board-cards", context: "self", cards: "auto" }, "cards");
  refused({ kind: "board-cards", context: "self" }, "cards");
  refused({ kind: "board-cards", context: "self", cards: "classic", extra: 1 }, "extra");
  refused({ kind: "board-cards", context: "", cards: "classic" }, "context");
  refused({ kind: "board-cards", cards: "classic" }, "context");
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
