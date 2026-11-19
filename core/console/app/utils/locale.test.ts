import { test } from "node:test";
import assert from "node:assert/strict";
import { DEFAULT_LANGUAGE, LANGUAGES, pluralRules } from "./locale.ts";

test("the console speaks French and English, French by default", () => {
  assert.deepEqual([...LANGUAGES], ["fr", "en"]);
  assert.equal(DEFAULT_LANGUAGE, "fr");
});

test("French has 0 and 1 in the singular, 2 and more in the plural", () => {
  assert.deepEqual([0, 1, 2, 5].map((n) => pluralRules.fr!(n, 2)), [0, 0, 1, 1]);
});

test("with three forms (zero | one | many), French keeps each its own", () => {
  assert.deepEqual([0, 1, 2].map((n) => pluralRules.fr!(n, 3)), [0, 1, 2]);
});
