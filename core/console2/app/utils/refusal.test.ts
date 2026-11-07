import { test } from "node:test";
import assert from "node:assert/strict";
import { refusal } from "./refusal.ts";

test("refusal : le libellé du code, puis le message du cœur", () => {
  assert.equal(refusal({ code: "conflict", message: "la carte a changé" }), "Plus possible dans l'état actuel de la carte : la carte a changé");
  assert.equal(refusal({ code: "unavailable", message: "délai dépassé" }), "Le cœur est injoignable pour l'instant, réessaie : délai dépassé");
});
