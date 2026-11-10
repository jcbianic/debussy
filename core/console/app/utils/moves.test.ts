import { test } from "node:test";
import assert from "node:assert/strict";
import { moveText } from "./moves.ts";

test("a move is its label, and when its board refuses it, the reason after it", () => {
  assert.equal(moveText({ state: "doing", label: "En cours", refused: "" }), "En cours");
  assert.equal(moveText({ state: "done", label: "Fait", refused: "pas depuis todo" }), "Fait — pas depuis todo");
});
