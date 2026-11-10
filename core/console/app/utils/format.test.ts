import { test } from "node:test";
import assert from "node:assert/strict";
import { ago, duration, lasting, shortId, shortPath, shortTime, tokens, usd } from "./format.ts";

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
test("ago says since when, in words", () => {
  const now = Date.parse("2026-11-08T12:00:00Z");
  assert.equal(ago("2026-11-08T11:59:30Z", now), "à l'instant");
  assert.equal(ago("2026-11-08T11:55:00Z", now), "il y a 5 min");
  assert.equal(ago("2026-11-08T09:10:00Z", now), "il y a 2 h");
  assert.equal(ago("2026-11-05T12:00:00Z", now), "il y a 3 j");
  assert.equal(ago("2026-11-08T12:00:09Z", now), "à l'instant");   // a clock a little ahead
  assert.equal(ago(null, now), "—");
  assert.equal(ago("hier", now), "—");
});

test("shortPath keeps the last two segments of a long path", () => {
  assert.equal(shortPath("/home/me/src/demo"), "…/src/demo");
  assert.equal(shortPath("/srv/demo"), "/srv/demo");
  assert.equal(shortPath(""), "");
  assert.equal(shortPath(null), "");
});

test("a time spent is said short", () => {
  assert.deepEqual([0, 30, 3060, 14_940, 136_800, 86_400].map(lasting), ["—", "1 min", "51 min", "4 h 09", "1 j 14 h", "1 j"]);
});
