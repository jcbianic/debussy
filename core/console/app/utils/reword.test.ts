import { test } from "node:test";
import assert from "node:assert/strict";
import { COMPOSER_SURFACES, rewordGoes } from "./reword.ts";

test("the surfaces are 22, each a word of the form the domain accepts", () => {
  assert.equal(new Set(COMPOSER_SURFACES).size, 22);
  for (const s of COMPOSER_SURFACES) assert.match(s, /^[a-z][a-z0-9-]{0,39}$/);
});

test("a rewording goes while it works or is held, not once it is done or failed", () => {
  assert.equal(rewordGoes({ state: "working", text: "", why: "" }), true);
  assert.equal(rewordGoes({ state: "held", text: "", why: "x" }), true);
  assert.equal(rewordGoes({ state: "done", text: "t", why: "" }), false);
  assert.equal(rewordGoes({ state: "failed", text: "", why: "x" }), false);
  assert.equal(rewordGoes(undefined), false);
});
