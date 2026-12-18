import { test } from "node:test";
import assert from "node:assert/strict";
import type { CardDetail, CardShelf } from "./cards.ts";
import { cardVerdictWaits } from "./cardVerdict.ts";

const asks = { open: 2 } as CardShelf;
const read = (more: Record<string, unknown> = {}) => ({ awaited: [{ id: "validation" }], groups: [], card: { archived_at: null }, ...more }) as unknown as CardDetail;

test("560:C6 a decision that waits, with no answer awaited before it, is the band that waits", () => {
  assert.equal(cardVerdictWaits(read()), true);
});

test("560:C6 no decision awaited: no band", () => {
  assert.equal(cardVerdictWaits(read({ awaited: [] })), false);
});

test("560:C7 a questionnaire without an answer holds the verdict back", () => {
  assert.equal(cardVerdictWaits(read({ groups: [{ types: [asks] }] })), false);
});

test("an archived card draws no band", () => {
  assert.equal(cardVerdictWaits(read({ card: { archived_at: "2026-11-09T09:06:00Z" } })), false);
});
