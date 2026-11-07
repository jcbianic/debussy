import { test } from "node:test";
import assert from "node:assert/strict";
import { awaitsRead, groupedWithPrevious, presentOrchestration, type OrchestrationFacts } from "./orchestrationView.ts";
import { cardMode } from "./cardMode.ts";

const facts = (over: Partial<OrchestrationFacts> = {}): OrchestrationFacts => ({
  mode: cardMode(false), thread: undefined, entries: [], canMessage: true, canAsk: true, closed: false, sending: false, asking: false, err: "", ...over,
});

test("un message humain pas encore lu : texte ou retour sur le diff, seulement si le cœur reçoit des messages", () => {
  const human = { from: "human" as const, kind: "text" as const, author: "JC" };
  assert.equal(awaitsRead(human, true), true);
  assert.equal(awaitsRead(human, false), false);
  assert.equal(awaitsRead({ ...human, consumedIteration: 2 }, true), false);
  assert.equal(awaitsRead({ ...human, kind: "tool" }, true), false);
  assert.equal(awaitsRead({ ...human, kind: "intervention", label: "retour sur le diff" }, true), true);
  assert.equal(awaitsRead({ ...human, from: "agent" as never }, true), false);
});

test("un message du même auteur se range sous le précédent, sauf après un événement", () => {
  const e = [{ from: "human", author: "A", kind: "text" }, { from: "human", author: "A", kind: "text" }, { from: "system", author: "A", kind: "event" }, { from: "human", author: "A", kind: "text" }] as never[];
  assert.deepEqual([0, 1, 2, 3].map((i) => groupedWithPrevious(e, i)), [false, true, true, false]);
});

test("en démo la conversation est simulée ; sur un cœur, le fil", () => {
  assert.equal(presentOrchestration(facts({ mode: cardMode(true) })).simulated, true);
  assert.equal(presentOrchestration(facts()).simulated, false);
});

test("écriture : permise et carte ouverte ; « Où en est-on ? » de même ; la note dit pourquoi pas", () => {
  assert.deepEqual([presentOrchestration(facts()).composerOpen, presentOrchestration(facts()).canAsk], [true, true]);
  const closed = presentOrchestration(facts({ closed: true }));
  assert.deepEqual([closed.composerOpen, closed.canAsk], [false, false]);
  assert.match(closed.closedNote, /Carte close/);
  const off = presentOrchestration(facts({ canMessage: false, canAsk: false }));
  assert.deepEqual([off.composerOpen, off.canAsk], [false, false]);
  assert.match(off.closedNote, /ne reçoit pas de messages/);
});
