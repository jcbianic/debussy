import { test } from "node:test";
import assert from "node:assert/strict";
import { errorText, isNotFound } from "./gateway.ts";

test("errorText reads a string, a validation list, or falls back", () => {
  assert.equal(errorText({ data: { detail: "NOT_FOUND: pas de session" } }), "NOT_FOUND: pas de session");
  assert.equal(errorText({ data: { detail: [{ msg: "a" }, { msg: "b" }] } }), "a, b");
  assert.equal(errorText({ data: { detail: [{}] } }), "requête invalide");
  assert.equal(errorText({ message: "boom" }), "boom");
  assert.equal(errorText(null), "erreur");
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
