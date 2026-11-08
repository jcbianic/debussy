import { test } from "node:test";
import assert from "node:assert/strict";
import { errorText } from "./gateway.ts";

test("errorText reads a string, a validation list, or falls back", () => {
  assert.equal(errorText({ data: { detail: "NOT_FOUND: pas de session" } }), "NOT_FOUND: pas de session");
  assert.equal(errorText({ data: { detail: [{ msg: "a" }, { msg: "b" }] } }), "a, b");
  assert.equal(errorText({ data: { detail: [{}] } }), "requête invalide");
  assert.equal(errorText({ message: "boom" }), "boom");
  assert.equal(errorText(null), "erreur");
});
