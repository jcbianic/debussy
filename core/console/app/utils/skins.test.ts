import { test } from "node:test";
import assert from "node:assert/strict";
import { DEFAULT_SKIN, MODES, SKINS, isSkin, modeOr, skinOr } from "./skins.ts";

test("every skin has an id and a label, and the default is one of them", () => {
  assert.ok(SKINS.length >= 2);
  for (const s of SKINS) assert.ok(s.id && s.label);
  assert.ok(isSkin(DEFAULT_SKIN));
});

test("only a known id is a skin", () => {
  assert.equal(isSkin("partition"), true);
  assert.equal(isSkin("nope"), false);
  assert.equal(isSkin(undefined), false);
});

test("an unknown remembered value falls back to the default skin", () => {
  assert.equal(skinOr("partition"), "partition");
  assert.equal(skinOr("gone"), DEFAULT_SKIN);
  assert.equal(skinOr(null), DEFAULT_SKIN);
});

test("the mode is the system's, light or dark; anything else is the system's", () => {
  assert.deepEqual(MODES.map((m) => m.id), ["system", "light", "dark"]);
  assert.equal(modeOr("dark"), "dark");
  assert.equal(modeOr("sepia"), "system");
  assert.equal(modeOr(undefined), "system");
});
