import { test } from "node:test";
import assert from "node:assert/strict";
import { duration, shortId, shortTime, tokens, usd } from "./format.ts";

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

test("duration says how long between two stamps, or until now when it has not ended", () => {
  const now = Date.parse("2026-11-08T11:55:00Z");
  assert.equal(duration("2026-11-08T09:00:04Z", "2026-11-08T09:00:49Z"), "45 s");
  assert.equal(duration("2026-11-08T09:00:04Z", "2026-11-08T09:03:40Z"), "3 min 36 s");
  assert.equal(duration("2026-11-08T09:00:00Z", "2026-11-08T11:54:00Z"), "2 h 54");
  assert.equal(duration("2026-11-08T11:42:00Z", null, now), "13 min 00 s");
  assert.equal(duration("n'importe quoi", null, now), "—");
});

test("tokens are short: units, thousands, millions", () => {
  assert.equal(tokens(950), "950");
  assert.equal(tokens(118_400), "118.4k");
  assert.equal(tokens(1_000_000), "1.0M");
});
