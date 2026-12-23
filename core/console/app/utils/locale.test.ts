import { test } from "node:test";
import assert from "node:assert/strict";
import { DEFAULT_LANGUAGE, LANGUAGES, atTheDoor, browserLanguage, languageCookie, languageOf, pluralRules } from "./locale.ts";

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
  assert.equal(languageOf("fr", "en"), "fr");
  assert.equal(languageOf("en", "fr"), "en");
  assert.equal(languageOf(undefined, "en"), "en");   // no cookie: the instance's
  assert.equal(languageOf(undefined, undefined), "fr");   // the gateway did not answer
});

test("a cookie or an instance that names no known language counts for nothing", () => {
  assert.equal(languageOf("de", "en"), "en");
  assert.equal(languageOf("", "de"), "fr");
  assert.equal(languageOf(null, null), "fr");
});

test("UX 94: at the door, a browser with no cookie is answered in its own language, before the instance's", () => {
  assert.deepEqual(["/login", "/welcome", "/", "/login/x", "/instance"].map(atTheDoor), [true, true, false, false, false]);
  assert.equal(languageOf(undefined, "fr", "en"), "en");
  assert.equal(languageOf("fr", "en", "en"), "fr");   // the reader's own choice first
  assert.equal(languageOf(undefined, "en", ""), "en");   // a browser that asks for neither: the instance's
});

test("UX 94: the browser's language is the first of the console's it asks for, by weight", () => {
  assert.equal(browserLanguage("en-US,en;q=0.9"), "en");
  assert.equal(browserLanguage("de-DE,de;q=0.9,en;q=0.6,fr;q=0.8"), "fr");
  assert.equal(browserLanguage("fr-CA"), "fr");
  assert.equal(browserLanguage("en;q=0, fr;q=0.1"), "fr");   // q=0: not that one
  for (const none of [undefined, "", "*", "de-DE,de;q=0.9", ";;q=x,"]) assert.equal(browserLanguage(none), "");
});
