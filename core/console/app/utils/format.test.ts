import { test } from "node:test";
import assert from "node:assert/strict";
import { ago, aimedDay, dayLabel, dayOf, dayTime, daysUntil, duration, hour, lasting, localZone, shortPath, shortTime, splitPath, decimal, usd, whole, zoneOr, elapsed } from "./format.ts";
import { tongueOf } from "../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const english = tongueOf("en");

test("usd is written as each language writes it, two decimals and the thousands apart", () => {
  assert.deepEqual([0.034, 1234.5, 1234567, -2.5, -0.001].map((n) => usd(n, english)), ["$0.03", "$1,234.50", "$1,234,567.00", "-$2.50", "$0.00"]);
  assert.deepEqual([0.034, 1234.5, -2.5].map((n) => usd(n, FR_TONGUE)), ["0,03\u00a0$US", "1\u202f234,50\u00a0$US", "-2,50\u00a0$US"]);
});

test("shortTime says the hour alone the day it is read, and never 14/12 in English", () => {
  const at = "2026-12-14T08:55:00Z";
  assert.deepEqual([shortTime(at, "UTC", FR_TONGUE), shortTime(at, "UTC", english)], ["14/12 08:55", "Dec 14, 08:55"]);
  const day = (iso: string) => shortTime(at, "Europe/Paris", english, Date.parse(iso));
  assert.equal(day("2026-12-14T20:00:00Z"), "09:55");
  assert.equal(day("2026-12-14T23:30:00Z"), "Dec 14, 09:55");   // already the 15th for the reader
});

test("aimedDay places a day from the reader's own today, before or after it, and says no lateness", () => {
  const now = Date.parse("2026-12-14T23:30:00Z");
  const said = (day: string, zone = "UTC", tongue = FR_TONGUE) => aimedDay(day, now, zone, tongue);
  assert.deepEqual([said("2026-12-18"), said("2027-01-13"), said("2026-12-14"), said("2026-12-12")], ["ven. 18 déc. · dans 4 j", "mer. 13 janv. · dans 30 j", "lun. 14 déc. · aujourd'hui", "sam. 12 déc. · dépassée de 2 j"]);
  assert.equal(said("2026-12-18", "Europe/Paris"), "ven. 18 déc. · dans 3 j", "already the 15th for the reader");
  assert.equal(said("2026-12-18", "UTC", english), "Fri, Dec 18 · in 4 d");
  assert.equal(said("bientôt"), "bientôt");
  assert.deepEqual([daysUntil("2026-12-18", now, "UTC"), daysUntil("2026-12-12", now, "UTC"), daysUntil("", now, "UTC")], [4, -2, null]);
});

test("elapsed says a span to the minute, as every duration", () => {
  const now = Date.parse("2026-11-09T12:00:00Z");
  assert.equal(elapsed("2026-11-09T03:29:00Z", null, now, FR_TONGUE), "8 h 31 min");
  assert.equal(elapsed("2026-11-09T03:29:00Z", "2026-11-09T03:29:10Z", now, FR_TONGUE), "1 min");
  assert.equal(elapsed("x", null, now, FR_TONGUE), "—");
});


test("shortTime reads the ledger's stamp in the zone it is given", () => {
  assert.equal(shortTime("2026-11-08T15:00:04Z", "UTC", FR_TONGUE), "08/11 15:00");
  assert.equal(shortTime("2026-11-08T15:00:04Z", "Asia/Tokyo", FR_TONGUE), "09/11 00:00");
  assert.equal(shortTime(null, "UTC", FR_TONGUE), "—");
  assert.equal(shortTime("n'importe quoi", "UTC", FR_TONGUE), "—");
});

test("duration says how long between two stamps, or until now when it has not ended", () => {
  const now = Date.parse("2026-11-08T11:55:00Z");
  assert.equal(duration("2026-11-08T09:00:04Z", "2026-11-08T09:00:49Z", now, FR_TONGUE), "45 s");
  assert.equal(duration("2026-11-08T09:00:04Z", "2026-11-08T09:03:40Z", now, FR_TONGUE), "3 min 36 s");
  assert.equal(duration("2026-11-08T09:00:00Z", "2026-11-08T11:54:00Z", now, FR_TONGUE), "2 h 54 min");
  assert.equal(duration("2026-11-08T11:42:00Z", null, now, FR_TONGUE), "13 min 00 s");
  assert.equal(duration("n'importe quoi", null, now, FR_TONGUE), "—");
});

test("a whole number groups its thousands as the reader's language does", () => {
  assert.deepEqual([950, 26_400, 1_000_000].map((n) => whole(n, { language: "fr" })), ["950", "26\u202F400", "1\u202F000\u202F000"]);
  assert.equal(whole(26_400, { language: "en" }), "26,400");
});
test("ago says since when, in words", () => {
  const now = Date.parse("2026-11-08T12:00:00Z");
  assert.equal(ago("2026-11-08T11:59:30Z", now, FR_TONGUE), "à l'instant");
  assert.equal(ago("2026-11-08T11:55:00Z", now, FR_TONGUE), "il y a 5 min");
  assert.equal(ago("2026-11-08T09:10:00Z", now, FR_TONGUE), "il y a 2 h");
  assert.equal(ago("2026-11-05T12:00:00Z", now, FR_TONGUE), "il y a 3 j");
  assert.equal(ago("2026-11-08T12:00:09Z", now, FR_TONGUE), "à l'instant");
  assert.equal(ago(null, now, FR_TONGUE), "—");
  assert.equal(ago("hier", now, FR_TONGUE), "—");
});

test("shortPath keeps the last two segments of a long path", () => {
  assert.equal(shortPath("/home/me/src/demo"), "…/src/demo");
  assert.equal(shortPath("/srv/demo"), "/srv/demo");
  assert.equal(shortPath(""), "");
  assert.equal(shortPath(null), "");
});

test("a path splits into its name and its folder", () => {
  assert.deepEqual(splitPath("/w/core/a.py"), { name: "a.py", dir: "/w/core" });
  assert.deepEqual(splitPath("a.py"), { name: "a.py", dir: "" });
});

test("a time spent is said short", () => {
  assert.deepEqual([0, 30, 3060, 14_940, 136_800, 86_400].map((s) => lasting(s, FR_TONGUE)), ["—", "1 min", "51 min", "4 h 09 min", "1 j 14 h", "1 j"]);
});

test("a date is read in the language, to the minute, in the zone it is given", () => {
  assert.equal(dayTime("2026-11-09T14:05:00Z", "UTC", FR_TONGUE), "9 nov., 14:05");
  assert.equal(dayTime("2026-11-09T14:05:00Z", "UTC", english), "Nov 9, 14:05");
  assert.equal(dayTime("2026-11-09T00:05:00Z", "UTC", english), "Nov 9, 00:05");
  assert.equal(dayTime("2026-11-09T13:05:00Z", "Europe/Paris", english), "Nov 9, 14:05");
});

test("a day is said in English too: today, yesterday, then the weekday and the date", () => {
  const now = Date.parse("2026-11-08T09:00:00Z");
  assert.equal(dayLabel("2026-11-08", now, "UTC", english), "Today");
  assert.equal(dayLabel("2026-11-07", now, "UTC", english), "Yesterday");
  assert.equal(dayLabel("2026-11-05", now, "UTC", english), "Thursday, November 5");
  assert.equal(dayLabel("not a date", now, "UTC", english), "not a date");
});

test("in English, a time is said in English", () => {
  const now = Date.parse("2026-11-08T12:00:00Z");
  assert.equal(ago("2026-11-08T11:59:30Z", now, english), "just now");
  assert.deepEqual(["11:55", "09:10"].map((at) => ago(`2026-11-08T${at}:00Z`, now, english)), ["5 min ago", "2 h ago"]);
  assert.equal(ago("2026-11-05T12:00:00Z", now, english), "3 d ago");
  assert.equal(ago(null, now, english), "—");
  assert.deepEqual([30, 3060, 14_940, 136_800, 86_400].map((s) => lasting(s, english)), ["1 min", "51 min", "4 h 09 min", "1 d 14 h", "1 d"]);
  assert.equal(duration("2026-11-08T09:00:04Z", "2026-11-08T09:03:40Z", Date.now(), english), "3 min 36 s");
  assert.equal(duration("2026-11-08T09:00:00Z", "2026-11-08T11:54:00Z", Date.now(), english), "2 h 54 min");
});

test("in French, the durations and the relative times are said in French", () => {
  assert.equal(lasting(136_800, FR_TONGUE), "1 j 14 h");
  assert.equal(ago("2026-11-08T11:55:00Z", Date.parse("2026-11-08T12:00:00Z"), FR_TONGUE), "il y a 5 min");
});

const PARIS = "Europe/Paris";

test("an hour is read in the zone it is given: winter and summer time", () => {
  assert.equal(hour("2026-01-15T13:05:00Z", PARIS), "14:05");
  assert.equal(hour("2026-07-15T13:05:00Z", PARIS), "15:05");
  assert.equal(hour("2026-07-15T13:05:00Z", "UTC"), "13:05");
  assert.equal(hour("2026-11-08T00:05:00Z", PARIS), "01:05");   // never « 24:05 »
  assert.equal(hour("", PARIS), "—");
  assert.equal(hour("n'importe quoi", PARIS), "—");
});

test("shortTime and dayTime follow the zone", () => {
  assert.equal(shortTime("2026-11-08T15:00:04Z", PARIS, FR_TONGUE), "08/11 16:00");
  assert.equal(shortTime("2026-11-08T23:30:00Z", PARIS, FR_TONGUE), "09/11 00:30");
  assert.equal(dayTime("2026-11-09T13:05:00Z", "UTC", FR_TONGUE), "9 nov., 13:05");
  assert.equal(dayTime("2026-11-09T13:05:00Z", PARIS, FR_TONGUE), "9 nov., 14:05");
  assert.equal(dayTime("2026-07-01T09:05:00Z", PARIS, FR_TONGUE), "1 juil., 11:05");
  assert.equal(dayTime("n'importe quoi", PARIS, FR_TONGUE), "—");
});

test("a day is the civil day in the zone: a line of 23:30Z is already the next day in Paris", () => {
  assert.equal(dayOf("2026-11-07T23:30:00Z", PARIS), "2026-11-08");
  assert.equal(dayOf("2026-11-07T23:30:00Z", "UTC"), "2026-11-07");
  assert.equal(dayOf(Date.parse("2026-11-07T23:30:00Z"), PARIS), "2026-11-08");
  assert.equal(dayOf("n'importe quoi", PARIS), "");
  const now = Date.parse("2026-11-08T09:00:00Z");
  assert.equal(dayLabel("2026-11-08", now, PARIS, FR_TONGUE), "Aujourd'hui");
  assert.equal(dayLabel("2026-11-07", now, PARIS, FR_TONGUE), "Hier");
  assert.equal(dayLabel("2026-11-07", Date.parse("2026-11-07T23:30:00Z"), PARIS, FR_TONGUE), "Hier");
  assert.equal(dayLabel("2026-11-07", Date.parse("2026-11-07T23:30:00Z"), "UTC", FR_TONGUE), "Aujourd'hui");
  assert.equal(dayLabel("2026-11-05", now, PARIS, FR_TONGUE), "jeudi 5 novembre");
  assert.equal(dayLabel("pas une date", now, PARIS, FR_TONGUE), "pas une date");
});

test("yesterday is the eve of the day's key, not now minus 24 hours: the night summer time begins", () => {
  const now = Date.parse("2026-03-29T22:30:00Z");
  assert.equal(dayOf(now, PARIS), "2026-03-30");
  assert.equal(dayLabel("2026-03-29", now, PARIS, FR_TONGUE), "Hier");
  assert.equal(dayLabel("2026-03-28", now, PARIS, FR_TONGUE), "samedi 28 mars");
});

test("a zone is a valid IANA name or the fallback", () => {
  assert.equal(zoneOr("Asia/Tokyo", "UTC"), "Asia/Tokyo");
  assert.equal(zoneOr("n'importe quoi", "UTC"), "UTC");
  assert.equal(zoneOr(undefined, "UTC"), "UTC");
  assert.equal(zoneOr(null, PARIS), PARIS);
  assert.equal(zoneOr("", "UTC"), "UTC");
});

test("the runtime's zone is the one `pnpm test` fixes", () => assert.equal(localZone(), PARIS));

test("a measure of an axis is whole from ten up, else has two decimals at most, in the reader's language", () => {
  assert.deepEqual([0, 50, 2.5, 0.123, 1234.5].map((n) => decimal(n, { language: "fr" })), ["0", "50", "2,5", "0,12", "1\u202F235"]);
  assert.equal(decimal(2.5, { language: "en" }), "2.5");
});
