import { test } from "node:test";
import assert from "node:assert/strict";
import { errorCode, errorText, isNotFound } from "./gateway.ts";
import { tongueOf } from "../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

test("errorText reads a string, a validation list, or falls back", () => {
  assert.equal(errorText({ data: { detail: "NOT_FOUND: pas de session" } }, FR_TONGUE), "NOT_FOUND: pas de session");
  assert.equal(errorText({ data: { detail: [{ msg: "a" }, { msg: "b" }] } }, FR_TONGUE), "a, b");
  assert.equal(errorText({ data: { detail: [{}] } }, FR_TONGUE), "requête invalide");
  assert.equal(errorText({ message: "boom" }, FR_TONGUE), "boom");
  assert.equal(errorText(null, FR_TONGUE), "erreur");
});

test("isNotFound is true for a 404 alone: a gateway that is down is asked again", () => {
  assert.equal(isNotFound({ statusCode: 404 }), true);
  assert.equal(isNotFound({ status: 404 }), true);
  assert.equal(isNotFound({ statusCode: 500 }), false);
  assert.equal(isNotFound({ statusCode: 422 }), false);
  assert.equal(isNotFound(new Error("fetch failed")), false);
  assert.equal(isNotFound(null), false);
  assert.equal(isNotFound(undefined), false);
});

test("errorCode reads the gateway's code, and is empty without one", () => {
  assert.equal(errorCode({ data: { detail: "x", code: "WRONG_KEY" } }), "WRONG_KEY");
  assert.equal(errorCode({ data: { detail: "x" } }), "");
  assert.equal(errorCode({ data: { code: 7 } }), "");
  assert.equal(errorCode(null), "");
});
