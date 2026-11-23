import { test } from "node:test";
import assert from "node:assert/strict";
import { boardScreenBlocked, boardsOrdered, missingAgents, postAnswerKey, type BoardOffer, type BoardPreview } from "./boardLibrary.ts";

const post = (place: string, answer: BoardPreview["posts"][number]["answer"]) => ({ place, agent: place, answer, source: "" }) as BoardPreview["posts"][number];

test("an agent a library offers or nobody knows is missing, and the pull is closed while one is", () => {
  const screen = { posts: [post("dev", "instance"), post("qa", "générique"), post("ux", "à tirer"), post("ops", "inconnu")] };
  assert.deepEqual(missingAgents(screen).map((p) => p.place), ["ux", "ops"]);
  assert.equal(boardScreenBlocked(screen), true);
  assert.equal(boardScreenBlocked({ posts: [post("dev", "instance"), post("qa", "générique")] }), false);
  assert.equal(postAnswerKey(post("ux", "à tirer")), "board.library.answer.toPull");
});

test("the boards to pull come before the pulled, by word", () => {
  const offer = (word: string, state: BoardOffer["state"]) => ({ word, state }) as BoardOffer;
  assert.deepEqual(boardsOrdered([offer("b", "pulled"), offer("z", "to_pull"), offer("a", "to_pull")]).map((o) => o.word), ["a", "z", "b"]);
});
