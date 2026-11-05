import { test } from "node:test";
import assert from "node:assert/strict";
import { ctaOf, overdueBanner, waitLine } from "./waiting.ts";
import type { WaitingDirector } from "../data/types.ts";

const NOW = Date.parse("2026-11-05T14:41:00.000Z");
const MIN = 60_000;
const at = (minAgo: number) => new Date(NOW - minAgo * MIN).toISOString();
const wait = (minAgo: number, o: Partial<WaitingDirector> = {}): WaitingDirector => ({ since: at(minAgo), item: "q2", gesture: "answer", cta: "Quelle forme ?", ...o });
const card = (task: string, waitingDirector?: WaitingDirector) => ({ task, title: `Titre ${task}`, ...(waitingDirector ? { waitingDirector } : {}) });

test("waitLine : une carte en retard dit depuis quand elle t'attend, en alerte ; à l'heure, la même phrase sans alerte ; sans attente, rien", () => {
  assert.deepEqual(waitLine(card("a", wait(41, { overdue: true })), NOW), { text: "T'attend depuis 41 min", overdue: true });
  assert.deepEqual(waitLine(card("b", wait(12)), NOW), { text: "T'attend depuis 12 min", overdue: false });
  assert.deepEqual(waitLine(card("c", wait(130, { overdue: true })), NOW), { text: "T'attend depuis 2 h", overdue: true });
  assert.equal(waitLine(card("d"), NOW), null);
});

test("overdueBanner : aucune carte en retard, pas de bandeau ; une attente à l'heure n'en fait pas un", () => {
  assert.equal(overdueBanner([card("a", wait(12)), card("b")], NOW), null);
  assert.equal(overdueBanner([], NOW), null);
});

test("overdueBanner : deux cartes en retard, le bandeau les compte et mène à la plus ancienne", () => {
  const b = overdueBanner([card("a", wait(35, { overdue: true })), card("b", wait(12)), card("c", wait(64, { overdue: true }))], NOW);
  assert.deepEqual(b, { n: 2, first: { task: "c", title: "Titre c", min: 64 }, text: "2 cartes t'attendent : la plus ancienne, « Titre c », depuis 1 h" });
  assert.equal(overdueBanner([card("a", wait(41, { overdue: true }))], NOW)?.text, "1 carte t'attend : « Titre a », depuis 41 min");
});

test("ctaOf : une question mène à l'onglet Échanges ; un Go ou une validation, à la barre de verdict, jamais à un second bouton", () => {
  assert.deepEqual(ctaOf(card("a", wait(41, { overdue: true }))), { text: "Quelle forme ?", action: "tab:echanges" });
  assert.deepEqual(ctaOf(card("b", wait(5, { item: "verdict", gesture: "go", cta: "Le cadrage attend ton Go : Onglet" }))), { text: "Le cadrage attend ton Go : Onglet", action: "verdict" });
  assert.deepEqual(ctaOf(card("c", wait(5, { item: "v1", gesture: "validate", cta: "Valides-tu ?" }))), { text: "Valides-tu ?", action: "verdict" });
  assert.equal(ctaOf(card("d")), null);
});
