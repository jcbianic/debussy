import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardRoutine } from "./boardRoutines.ts";
import { boardEveryText, boardUntilText, boardRoutineLine, boardRoutineReach, boardRoutineRows, boardRoutinesBlocked, boardRoutineAsks, boardRoutineHeld, boardRoutineTone, boardRoutineCardState, boardRoutineCardsCount, boardRoutineLabel } from "./boardRoutines.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const routine = (more: Partial<BoardRoutine> = {}, declared: Partial<BoardRoutine["routine"]> = {}): BoardRoutine => ({
  routine: { id: "hygiene", label: "Hygiène", every: 30, title: "Hygiène", type: "", brief: "", quota: "", places: 0, empty: false, on: true, arms: null, ...declared },
  on: true, off_by: "", off_by_name: "", off_why: "", off_at: "", card: 0, last_at: "", next_at: "", held: "", why: "", checks: [], ...more,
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

test("470:C2 boardRoutinesBlocked counts off, quota and places, never paused, waiting, running nor nonempty", () => {
  const held = (h: BoardRoutine["held"]) => routine({ held: h });
  assert.equal(boardRoutinesBlocked((["off", "quota", "places"] as const).map(held)), 3);
  assert.equal(boardRoutinesBlocked((["paused", "waiting", "running", "nonempty", ""] as const).map(held)), 0);
  assert.equal(boardRoutinesBlocked([held("off"), held("paused"), held("waiting"), held("quota")]), 2);
  assert.equal(boardRoutinesBlocked([]), 0);
});

test("a routine held by its group or by the instance's bound has its pill, warns and counts as held", () => {
  const held = (h: BoardRoutine["held"]) => routine({ held: h, why: "20 / 20 cartes vivantes" });
  assert.deepEqual(boardRoutineLine(held("live"), AT, FR_TONGUE), { kind: "held", pill: "Retenue : borne atteinte", tone: "warn", text: "20 / 20 cartes vivantes" });
  assert.equal(boardRoutineHeld("group", FR_TONGUE), "Retenue : groupe absent");
  assert.equal(boardRoutinesBlocked([held("live"), held("group")]), 2);
});

test("470:C3 a routine's line says its next pass, its card still at work, what an empty board waits for, or its pill and why", () => {
  const line = (more: Partial<BoardRoutine>) => boardRoutineLine(routine(more), AT, FR_TONGUE);
  assert.deepEqual(line({ held: "waiting", next_at: "2026-11-10T12:05:00Z" }), { kind: "next", text: "Prochaine dans 2 h 05" });
  assert.deepEqual(line({ held: "running", card: 468 }), { kind: "running", card: 468 });
  assert.deepEqual(line({ held: "nonempty", why: "le board compte 1 carte ni finie ni archivée" }), { kind: "empty", text: "le board compte 1 carte ni finie ni archivée" });
  assert.deepEqual(line({ held: "quota", why: "le quota dépasse « ok »" }), { kind: "held", pill: "Retenue par le quota", tone: "warn", text: "le quota dépasse « ok »" });
  assert.deepEqual(line({ held: "paused", why: "board en pause" }), { kind: "held", pill: "En pause", tone: "warn", text: "board en pause" });
  assert.deepEqual(line({}), { kind: "ready", text: "prête : s'ouvre à la prochaine passe" });
});

test("a routine that is off says who switched it off and why, or that it was never switched on", () => {
  for (const why of ["coupée par alice : plus rien à prendre", "jamais allumée : son fichier la déclare coupée"])
    assert.deepEqual(boardRoutineLine(routine({ on: false, held: "off", why }), AT, FR_TONGUE), { kind: "held", pill: "Coupée", tone: "warn", text: why });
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

const st = (id: string, label: string, end = "") => ({ id, label, end }) as never;
const STATES = [st("todo", "À faire"), st("doing", "En cours de travail"), st("done", "Livrée", "success"), st("closed", "Fermée", "failure")];
const opened = (state: string, archived_at: string | null = null) => ({ id: 51, title: "T", state, archived_at, created_at: "2026-11-19T04:12:00Z" }) as never;
const word = (w: string) => ({ word: w }) as never;

test("470:C4 a card of a routine reads its state as its board words it, and what it does while it lives", () => {
  const say = (state: string, w: string, archived: string | null = null) => boardRoutineCardState(opened(state, archived), word(w), STATES, FR_TONGUE);
  assert.equal(say("doing", "running"), "En cours de travail · En cours");
  assert.equal(say("doing", "awaits"), "En cours de travail · Verdict attendu");
  assert.equal(say("done", "done"), "Livrée");
  assert.equal(say("closed", "done"), "Fermée");
  assert.equal(say("todo", "idle", "2026-11-20T00:00:00Z"), "À faire");
  assert.equal(boardRoutineCardState(opened("gone"), undefined, STATES, FR_TONGUE), "gone");
});

test("470:C4 the count says « 10 sur 47 » only when the page is cut", () => {
  assert.equal(boardRoutineCardsCount(10, 10, 47, FR_TONGUE), "10 sur 47");
  assert.equal(boardRoutineCardsCount(5, 5, 5, FR_TONGUE), "5");
  assert.equal(boardRoutineCardsCount(0, 0, 0, FR_TONGUE), "0");
});

test("470:C5 boardRoutineLabel: its label, its id when the file no longer declares it", () => {
  const routines = [routine({}, { id: "hygiene", label: "Hygiène d'architecture" })];
  assert.equal(boardRoutineLabel(routines, "hygiene"), "Hygiène d'architecture");
  assert.equal(boardRoutineLabel(routines, "retiree"), "retiree");
  assert.equal(boardRoutineLabel([], "retiree"), "retiree");
});

test("670: the cost up to the bound is the fewer of the room and the issues left, at the board's mean cost", () => {
  assert.deepEqual(boardRoutineReach({ have: 14, need: 20 }, 9, 15.2), { cards: 6, usd: 91.19999999999999 });
  assert.deepEqual(boardRoutineReach({ have: 14, need: 20 }, 2, 15.2), { cards: 2, usd: 30.4 });
  assert.deepEqual(boardRoutineReach({ have: 22, need: 20 }, 9, 15.2), { cards: 0, usd: 0 });
  assert.equal(boardRoutineReach({ have: 14, need: null }, 9, 15.2), null);   // no bound reads
  assert.equal(boardRoutineReach({ have: 14, need: 20 }, null, 15.2), null);   // the issues are not read
  assert.equal(boardRoutineReach({ have: 14, need: 20 }, 9, null), null);   // no card ended yet
  assert.equal(boardRoutineReach(undefined, 9, 15.2), null);
});

test("670: a card that picked and the card it armed make one row, under the number of the one that picked", () => {
  const c = (id: number, picked_by = 0) => ({ id, picked_by });
  const rows = boardRoutineRows([c(690), c(689, 688), c(688), c(687, 686)]);
  assert.deepEqual(rows.map((r) => [r.n, r.card.id, r.armed]), [[690, 690, false], [688, 689, true], [686, 687, true]]);
});
