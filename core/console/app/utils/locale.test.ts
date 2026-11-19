import { test } from "node:test";
import assert from "node:assert/strict";
import { DEFAULT_LANGUAGE, LANGUAGES, languageCookie, languageOf, pluralRules } from "./locale.ts";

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

test("the reader's cookie is named after the instance, as the door's: two instances on one machine keep theirs apart", () => {
  assert.equal(languageCookie("acme"), "debussy-lang-acme");
  assert.notEqual(languageCookie("acme"), languageCookie("medicis"));
});

test("the reader's language is the cookie's, else the instance's, else French", () => {
  assert.equal(languageOf("fr", "en"), "fr");   // the cookie wins over the instance
  assert.equal(languageOf("en", "fr"), "en");
  assert.equal(languageOf(undefined, "en"), "en");   // no cookie: the instance's
  assert.equal(languageOf(undefined, undefined), "fr");   // the gateway did not answer
});

test("a cookie or an instance that names no known language counts for nothing", () => {
  assert.equal(languageOf("de", "en"), "en");
  assert.equal(languageOf("", "de"), "fr");
  assert.equal(languageOf(null, null), "fr");
});
