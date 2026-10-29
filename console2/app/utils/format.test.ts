import { test } from "node:test";
import assert from "node:assert/strict";
import { ago, clock } from "./format.ts";

test("l'âge se dit en minutes, heures puis jours", () => {
  assert.equal(ago(0.4), "à l'instant");
  assert.equal(ago(5), "il y a 5 min");
  assert.equal(ago(59.6), "il y a 60 min");
  assert.equal(ago(125), "il y a 2 h");
  assert.equal(ago(3 * 1440 + 10), "il y a 3 j");
});
test("l'heure d'un instant ISO se dit hh:mm ; sans instant, vide", () => {
  assert.match(clock("2026-10-28T10:07:00Z"), /^\d{2}:\d{2}$/);
  assert.equal(clock(undefined), "");
});
