import { test } from "node:test";
import assert from "node:assert/strict";
import { blockingAgents, boardOfferMatch, boardsTally, boardScreenBlocked, boardsOrdered, dependencyAnswerKey, dependencyTone, pullVersions, slotLabel, slotsReady, slotValid, toPull, type BoardDependency, type BoardOffer } from "./boardLibrary.ts";

const node = (kind: BoardDependency["kind"], word: string, answer: BoardDependency["answer"]) => ({ kind, word, answer }) as BoardDependency;
const screen = {
  dependencies: [node("agent", "ravel", "instance"), node("agent", "hr", "générique"), node("agent", "developer", "à tirer"), node("agent", "nv44jn", "inconnu"),
    node("skill", "manage-card", "à tirer"), node("skill", "tdd", "inconnu"), node("avatar", "vivaldi.png", "à tirer")],
};

test("only an unknown agent blocks the pull; one to pull is pulled with the board, an unknown skill or avatar is reported", () => {
  assert.deepEqual(blockingAgents(screen).map((n) => n.word), ["nv44jn"]);
  assert.equal(boardScreenBlocked(screen), true);
  assert.equal(boardScreenBlocked({ dependencies: [node("agent", "developer", "à tirer"), node("skill", "tdd", "inconnu")] }), false);
});

test("the nodes to pull are the agents, skills and avatars a source offers", () => {
  assert.deepEqual(toPull(screen).map((n) => n.word), ["developer", "manage-card", "vivaldi.png"]);
});

test("the versions a pull sends are those the screen read: the board's source, then each source of a node to pull", () => {
  const at = (word: string, source: string, version: string) => ({ ...node("agent", word, "à tirer"), source, version }) as BoardDependency;
  const shown = { source: "acme/boards", version: "abc1234", dependencies: [node("agent", "ravel", "instance"), at("critic", "acme/crew", "def5678"), at("tdd", "acme/boards", "abc1234")] };
  assert.deepEqual(pullVersions(shown), { "acme/boards": "abc1234", "acme/crew": "def5678" });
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

test("a slot takes an owner/name; the slots are ready once each is named so, and a board with none is ready as it is", () => {
  assert.equal(slotValid("acme/app"), true);
  assert.equal(slotValid(" acme/app.v2 "), true);
  for (const wrong of ["", "acme", "acme/", "/app", "acme/app/x", "acme app/x"]) assert.equal(slotValid(wrong), false, wrong);
  const slots = [{ id: "produit", role: "le produit", default: true }, { id: "docs", role: "", default: false }];
  assert.equal(slotsReady(slots, {}), false);
  assert.equal(slotsReady(slots, { produit: "acme/app", docs: "acme" }), false);
  assert.equal(slotsReady(slots, { produit: "acme/app", docs: "acme/docs" }), true);
  assert.equal(slotsReady([], {}), true);
  assert.deepEqual(slots.map(slotLabel), ["le produit", "docs"]);
});

test("the view Boards tallies the offers by source", () => {
  assert.deepEqual(boardsTally([{ source: "a" }, { source: "a" }, { source: "b" }] as BoardOffer[]), { a: 2, b: 1 });
});

test("a board offered shows under the source chosen alone, and the tally of the view says as many", () => {
  const offers = [{ word: "a", source: "x/s" }, { word: "b", source: "x/s" }, { word: "c", source: "y/t" }] as BoardOffer[];
  for (const source of ["x/s", "y/t", "z/u"]) assert.equal(boardsTally(offers)[source] ?? 0, offers.filter((o) => boardOfferMatch(o, { source })).length);
});

test("a board offered answers a term in its word and its source, and the tally of the view says as many", () => {
  const offers = [{ word: "Édition", board: "", source: "x/s" }, { word: "c", board: "", source: "y/t" }] as BoardOffer[];
  assert.deepEqual(boardsTally(offers, "EDITION"), { "x/s": 1 });
  assert.deepEqual(boardsTally(offers, "y/t"), { "y/t": 1 });
  for (const q of ["", "edition", "y/t", "zzz"]) for (const source of ["x/s", "y/t", "z/u"])
    assert.equal(boardsTally(offers, q)[source] ?? 0, offers.filter((o) => boardOfferMatch(o, { source, q })).length);
});
