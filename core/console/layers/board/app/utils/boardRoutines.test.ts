import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardRoutine } from "./boardRoutines.ts";
import { boardEveryText, boardUntilText, boardRoutineNext, boardRoutineAsks, boardRoutineHeld, boardRoutineTone } from "./boardRoutines.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const routine = (more: Partial<BoardRoutine> = {}, declared: Partial<BoardRoutine["routine"]> = {}): BoardRoutine => ({
  routine: { id: "hygiene", label: "Hygiène", every: 30, title: "Hygiène", type: "", brief: "", quota: "", places: 0, empty: false, ...declared },
  on: true, card: 0, last_at: "", next_at: "", held: "", why: "", ...more,
});

const AT = Date.parse("2026-11-10T10:00:00Z");

test("an interval is said in the largest unit that divides it", () => {
  assert.deepEqual([1, 30, 60, 120, 90, 1440, 10080].map((m) => boardEveryText(m, FR_TONGUE)), ["1 min", "30 min", "1 h", "2 h", "90 min", "1 j", "7 j"]);
});

test("the time until an instant is said to the minute, and an instant gone is the next pass", () => {
  const until = (s: string) => boardUntilText(s, AT, FR_TONGUE);
  assert.equal(until("2026-11-10T10:12:00Z"), "dans 12 min");
  assert.equal(until("2026-11-10T10:00:20Z"), "dans moins d'une minute");
  assert.equal(until("2026-11-10T12:05:00Z"), "dans 2 h 05");
  assert.equal(until("2026-11-10T09:00:00Z"), "à la prochaine passe");
  assert.equal(until(""), "à la prochaine passe");
});

test("a routine says when its next card is due, or what holds it back, in the brick's words", () => {
  assert.equal(boardRoutineNext(routine({ held: "waiting", next_at: "2026-11-10T10:12:00Z" }), AT, FR_TONGUE), "prochaine dans 12 min");
  assert.equal(boardRoutineNext(routine({ held: "quota", why: "le quota dépasse « ok »" }), AT, FR_TONGUE), "le quota dépasse « ok »");
  assert.equal(boardRoutineNext(routine(), AT, FR_TONGUE), "prête : s'ouvre à la prochaine passe");
});

test("what a routine asks is read from its declaration, empty when it asks nothing", () => {
  assert.equal(boardRoutineAsks(routine().routine, FR_TONGUE), "");
  assert.equal(boardRoutineAsks(routine({}, { quota: "ok", places: 1 }).routine, FR_TONGUE), "quota « ok » au pire · 1 place libre");
  assert.equal(boardRoutineAsks(routine({}, { places: 2 }).routine, FR_TONGUE), "2 places libres");
  assert.equal(boardRoutineAsks(routine({}, { empty: true }).routine, FR_TONGUE), "board vide");
  assert.equal(boardRoutineAsks(routine({}, { quota: "ok", empty: true }).routine, FR_TONGUE), "quota « ok » au pire · board vide");
});

test("a board that is not empty holds a routine in a word, and only what works or waits is neutral, the rest warns", () => {
  assert.equal(boardRoutineHeld("nonempty", FR_TONGUE), "Board non vide");
  const tones = ["waiting", "running", "nonempty", "off", "paused", "quota", "places"].map((h) => boardRoutineTone(h));
  assert.deepEqual(tones, [undefined, undefined, undefined, "warn", "warn", "warn", "warn"]);
});
