import { test } from "node:test";
import assert from "node:assert/strict";
import { cardUnblock, isUnblock, unblockFirst, unblockLink, unblockThread } from "./unblock.ts";

test("le fil d'une carte : une proposition, une issue ou une PR d'un contexte de production, une ask, une release", () => {
  assert.equal(cardUnblock({ task: "2026-11-03-d2", context: "self" }), "unblock-card-proposal-2026-11-03-d2");
  assert.equal(cardUnblock({ task: "gh-12", context: "tempo" }), "unblock-card-issue-tempo-12");
  assert.equal(cardUnblock({ task: "gh-12", context: "tempo", publishPr: { url: "u" } }), "unblock-card-pr-tempo-12");
  assert.equal(unblockThread("ask", "0123456789"), "unblock-card-ask-0123456789");
  assert.equal(unblockThread("release", "1.4.0"), "unblock-card-release-1.4.0");
});

test("une ref ou un contexte qu'un fil ne peut pas porter : pas de bouton", () => {
  assert.equal(cardUnblock({ task: "gh-12", context: "Tempo Prod" }), null);
  assert.equal(cardUnblock({ task: "x y", context: "other" }), null);
  assert.equal(unblockThread("release", ""), null);
  assert.equal(unblockThread("ask", "a/b"), null);
});

test("le lien mène aux Conversations sur ce fil, le premier message nomme la carte", () => {
  assert.deepEqual(unblockLink("unblock-card-release-1.4.0", "Release 1.4.0"), { path: "/conversations", query: { t: "unblock-card-release-1.4.0", about: "Release 1.4.0" } });
  assert.equal(unblockFirst("Release 1.4.0", "  la CI est rouge "), "[Débloquer · Release 1.4.0] la CI est rouge");
  assert.ok(isUnblock("unblock-card-pr-tempo-3") && !isUnblock("unblock-1.4.0-autre"));
});
