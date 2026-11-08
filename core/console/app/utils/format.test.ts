import { test } from "node:test";
import assert from "node:assert/strict";
import { shortId, shortTime, usd } from "./format.ts";

test("usd prints two decimals", () => assert.equal(usd(0.034), "$0.03"));

test("shortId keeps the first eight characters", () => {
  assert.equal(shortId("81b7ec4a-8b54-45e2-bd11-b6e005bd53a5"), "81b7ec4a");
  assert.equal(shortId("ab"), "ab");
});

test("shortTime reads the ledger's UTC stamp", () => {
  assert.equal(shortTime("2026-11-08T15:00:04Z"), "08/11 15:00");
  assert.equal(shortTime(null), "—");
  assert.equal(shortTime("n'importe quoi"), "—");
});
