import { test } from "node:test";
import assert from "node:assert/strict";
import { ago, dayTime, duration, lasting, shortId, shortPath, shortTime, tokens, usd, type Tongue } from "./format.ts";
import { i18n } from "../../test/i18n.ts";

// eslint-disable-next-line @intlify/vue-i18n/no-dynamic-keys -- the harness says any key of the catalogue, in English
const english: Tongue = { language: "en", t: (key, params) => i18n.global.t(key, params ?? {}, { locale: "en" }) };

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
  assert.deepEqual([0, 30, 3060, 14_940, 136_800, 86_400].map((s) => lasting(s)), ["—", "1 min", "51 min", "4 h 09", "1 j 14 h", "1 j"]);
});

test("a date is read in the language, to the minute, in UTC", () => {
  assert.equal(dayTime("2026-11-09T14:05:00Z"), "9 nov., 14:05");
  assert.equal(dayTime("2026-11-09T14:05:00Z", english), "Nov 9, 14:05");
  assert.equal(dayTime("2026-11-09T00:05:00Z", english), "Nov 9, 00:05");
});

test("in English, a time is said in English", () => {
  const now = Date.parse("2026-11-08T12:00:00Z");
  assert.equal(ago("2026-11-08T11:59:30Z", now, english), "just now");
  assert.deepEqual(["11:55", "09:10"].map((at) => ago(`2026-11-08T${at}:00Z`, now, english)), ["5 min ago", "2 h ago"]);
  assert.equal(ago("2026-11-05T12:00:00Z", now, english), "3 d ago");
  assert.equal(ago(null, now, english), "—");
  assert.deepEqual([30, 3060, 14_940, 136_800, 86_400].map((s) => lasting(s, english)), ["1 min", "51 min", "4 h 09", "1 d 14 h", "1 d"]);
  assert.equal(duration("2026-11-08T09:00:04Z", "2026-11-08T09:03:40Z", Date.now(), english), "3 min 36 s");
  assert.equal(duration("2026-11-08T09:00:00Z", "2026-11-08T11:54:00Z", Date.now(), english), "2 h 54");
});

test("without a language, the functions speak French: the bricks not migrated yet compile as they were", () => {
  assert.equal(lasting(136_800), "1 j 14 h");
  assert.equal(ago("2026-11-08T11:55:00Z", Date.parse("2026-11-08T12:00:00Z")), "il y a 5 min");
});
