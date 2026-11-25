import { test } from "node:test";
import assert from "node:assert/strict";
import { blockingAgents, boardScreenBlocked, boardsOrdered, dependencyAnswerKey, dependencyTone, toPull, type BoardDependency, type BoardOffer } from "./boardLibrary.ts";

const node = (kind: BoardDependency["kind"], word: string, answer: BoardDependency["answer"]) => ({ kind, word, answer }) as BoardDependency;
const screen = {
  dependencies: [node("agent", "ravel", "instance"), node("agent", "hr", "générique"), node("agent", "developer", "à tirer"), node("agent", "nv44jn", "inconnu"),
    node("skill", "manage-card", "à tirer"), node("skill", "tdd", "inconnu"), node("avatar", "vivaldi.png", "à tirer")],
};

test("an agent to pull or unknown blocks the pull; an unknown skill or avatar does not", () => {
  assert.deepEqual(blockingAgents(screen).map((n) => n.word), ["developer", "nv44jn"]);
  assert.equal(boardScreenBlocked(screen), true);
  assert.equal(boardScreenBlocked({ dependencies: [node("agent", "ravel", "instance"), node("skill", "tdd", "inconnu")] }), false);
});

test("the nodes to pull are the agents, skills and avatars a source offers", () => {
  assert.deepEqual(toPull(screen).map((n) => n.word), ["developer", "manage-card", "vivaldi.png"]);
});

test("each answer has its words and its tone: an unknown agent is bad, an unknown skill only a warning", () => {
  assert.equal(dependencyAnswerKey(node("skill", "tdd", "à tirer")), "board.library.answer.toPull");
  assert.equal(dependencyTone(node("agent", "nv44jn", "inconnu")), "bad");
  assert.equal(dependencyTone(node("skill", "tdd", "inconnu")), "warn");
  assert.equal(dependencyTone(node("agent", "developer", "à tirer")), "warn");
  assert.equal(dependencyTone(node("agent", "ravel", "instance")), "ok");
});

test("the boards to pull come before the pulled, by word", () => {
  const offer = (word: string, state: BoardOffer["state"]) => ({ word, state }) as BoardOffer;
  assert.deepEqual(boardsOrdered([offer("b", "pulled"), offer("z", "to_pull"), offer("a", "to_pull")]).map((o) => o.word), ["a", "z", "b"]);
});
