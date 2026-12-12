// What the board layer's utils write for the board's page, in the reader's language: French is the reference (the tests of each util say
// it), English is here. Each plural is tried at 0, 1 and 2, in both.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { boardCapacityText, boardCardWord, boardRemovalText, boardStateLineText, boardStewardText, boardUnreadableText } from "./boards.ts";
import { boardEveryText, boardRoutineAsks, boardRoutineLine, boardRoutineHeld, boardUntilText, type BoardRoutine } from "./boardRoutines.ts";
import { boardStatsFacts, type BoardStats } from "./boardStats.ts";
import { boardTabs } from "./boardAddress.ts";
import { boardWaitingFold, boardWaitSince, boardAwaitingLabel, type BoardWaiting } from "./boardWaiting.ts";
import { boardQualityCharts, boardQualityHot, type BoardQuality } from "./boardQuality.ts";
import { boardMinutesText, boardOffText, boardStewardDoes, boardStewardNext, boardStewardStatus, type BoardStewardState } from "./boardStewards.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");
const AT = Date.parse("2026-11-10T10:00:00Z");

test("a board's capacity is said in English: the places, what is in line, its pause", () => {
  const turns = { capacity: 3, active: [1, 2], queue: [4, 5], paused: false };
  assert.equal(boardCapacityText(turns, en), "2 / 3 active · 2 in line");
  assert.equal(boardCapacityText({ capacity: 0, active: [], queue: [], paused: false }, en), "Capacity: none");
  assert.equal(boardCapacityText({ capacity: 0, active: [1, 2], queue: [], paused: false }, en), "Capacity: none · 2 active");
  assert.equal(boardCapacityText({ ...turns, paused: true }, en), "Paused · 2 / 3 active · 2 in line");
  assert.equal(boardCapacityText(turns, fr), "2 / 3 actives · 2 en file");
});

test("a state's limit is said in English, its pause and what is in line", () => {
  assert.equal(boardStateLineText({ capacity: 2, placed: [1, 2], queue: [3], paused: false }, en), "2 / 2 places · 1 in line");
  assert.equal(boardStateLineText({ capacity: 0, placed: [1], queue: [4, 5], paused: true }, en), "no limit · paused · 2 in line");
  assert.equal(boardStateLineText(undefined, en), "no limit");
});

test("an interval and the time until an instant are said in English", () => {
  assert.deepEqual([1, 60, 90, 1440].map((m) => boardEveryText(m, en)), ["1 min", "1 h", "90 min", "1 d"]);
  assert.deepEqual([1, 60, 90, 1440].map((m) => boardEveryText(m, fr)), ["1 min", "1 h", "90 min", "1 j"]);
  const until = (s: string, tongue = en) => boardUntilText(s, AT, tongue);
  assert.deepEqual(["2026-11-10T10:12:00Z", "2026-11-10T10:00:20Z", "2026-11-10T12:05:00Z", "2026-11-10T09:00:00Z"].map((s) => until(s)),
    ["in 12 min", "in less than a minute", "in 2 h 05", "at the next pass"]);
  assert.equal(until("2026-11-10T12:05:00Z", fr), "dans 2 h 05");
});

const routine = (more: Partial<BoardRoutine> = {}, declared: Partial<BoardRoutine["routine"]> = {}): BoardRoutine => ({
  routine: { id: "hygiene", label: "Hygiène", every: 30, title: "Hygiène", type: "", brief: "", quota: "", places: 0, empty: false, ...declared },
  on: true, card: 0, last_at: "", next_at: "", held: "", why: "", ...more,
});

test("a routine says in English when it is due and what it asks, its places agreeing at 1 and 2; what holds it is said by key", () => {
  assert.deepEqual(boardRoutineLine(routine({ held: "waiting", next_at: "2026-11-10T10:12:00Z" }), AT, en), { kind: "next", text: "Next in 12 min" });
  assert.deepEqual(boardRoutineLine(routine({ held: "quota", why: "le quota dépasse « ok »" }), AT, en), { kind: "held", pill: "Held by the quota", tone: "warn", text: "le quota dépasse « ok »" });   // the brick's own words
  assert.deepEqual(boardRoutineLine(routine(), AT, en), { kind: "ready", text: "ready: opens at the next pass" });
  assert.deepEqual([0, 1, 2].map((places) => boardRoutineAsks(routine({}, { quota: "ok", places }).routine, en)), ["quota “ok” at worst", "quota “ok” at worst · 1 free place", "quota “ok” at worst · 2 free places"]);
  assert.deepEqual([0, 1, 2].map((places) => boardRoutineAsks(routine({}, { places }).routine, fr)), ["", "1 place libre", "2 places libres"]);
  assert.deepEqual(["off", "paused", "running", "waiting", "quota", "places", "inconnu"].map((h) => boardRoutineHeld(h, en)), ["Off", "Paused", "Card running", "Waiting", "Held by the quota", "Held: no place", "inconnu"]);
  assert.equal(boardRoutineHeld("quota", fr), "Retenue par le quota");
});

test("what a deletion takes says its cards at 0, 1 and 2, in both languages", () => {
  assert.deepEqual([0, 1, 2].map((cards) => boardRemovalText({ cards }, fr)), ["aucune carte", "1 carte", "2 cartes"]);
  assert.deepEqual([0, 1, 2].map((cards) => boardRemovalText({ cards }, en)), ["no card", "1 card", "2 cards"]);
});

test("a board's facts are worded in English: its costs, its delivery, its failure rate", () => {
  const stats = { cost_24h_usd: 1, cost_7d_usd: 2.5, cost_usd: 10, budget_per_card_usd: null, delivery_median_s: 3060, failure_rate: 0.25, delivered: 3, failed: 1, running: 2 } as BoardStats;
  assert.deepEqual(boardStatsFacts(stats, en).map((f) => [f.label, f.value]), [
    ["Cost 24 h", "$1.00"], ["Cost 7 d", "$2.50"], ["Total cost", "$10.00"], ["Per finished card", "—"], ["Median delivery (30 d)", "51 min"], ["Failure rate (30 d)", "25%"],
    ["Succeeded", 3], ["Failed", 1], ["Running", 2],
  ]);
  assert.equal(boardStatsFacts(stats, fr)[5]!.value, "25 %");
});

test("what waits is grouped by reason and by gesture, each said in English; its counts and its age agree", () => {
  const w = (card: number, reason: string) => ({ card, title: `Carte ${card}`, reason, rank: 0, since: "", late: false }) as unknown as BoardWaiting;
  const fold = boardWaitingFold({ paused: false, cards: [w(1, "barrier"), w(2, "capacity"), w(3, "start"), w(4, "state"), w(5, "paused"), w(6, "asks"), w(7, "awaits")] } as never, false, en);
  assert.deepEqual(fold.yours.map((g) => g.label), ["Answer", "Decide"]);
  assert.deepEqual(fold.held.map((g) => g.label), ["Board full", "Start to come", "State full", "Paused", "Held by a barrier"]);
  assert.deepEqual([0, 1, 2].map((n) => boardAwaitingLabel(n, en)), ["0 cards wait for you", "1 card waits for you", "2 cards wait for you"]);
  assert.equal(boardWaitSince("2026-11-19T07:00:00Z", Date.parse("2026-11-19T10:05:00Z"), en), "for 3 h 05");
});

test("the board's views and its words for a new card are said in English; a post's board has requests", () => {
  assert.deepEqual(boardTabs(en).map((t) => [t.id, t.label]), [["cards", "Cards"], ["delivered", "Delivered"], ["journal", "Journal"]]);
  assert.equal(boardTabs(en)[2]!.hint, "what happened to the board and to its cards");
  assert.equal(boardCardWord({ post: true }, en).new, "New request");
  assert.equal(boardCardWord({ post: false }, en).new, "New card");
  assert.match(boardUnreadableText({ problem: "x" }, en), /^Its definition no longer reads \(x\)\./);
});

test("the quality trend is worded in English: the series, the numbers in its own notation, the table", () => {
  const point = (card: number, values: Record<string, number>) => ({ card, at: `2026-11-1${card}T10:00:00Z`, commit: "abc" + card, values });
  const t: BoardQuality = { board: "flux", points: [point(1, { "lines.source": 1000, "coverage.total": 97.5 }), point(3, { "lines.source": 1100, "coverage.total": 98.25 })], hot: [{ path: "a.py", cards: 16, lines: 1704 }], hot_share: 0.55, time_median_s: null, usual: [{ name: "coverage", side: "low", low: null, high: null, suite: "full", range: { low: 80.5, high: 91, n: 14, need: 8 }, points: [{ card: 3, at: "2026-11-13T10:00:00Z", value: 1234.5, counted: false }] }] };
  const charts = boardQualityCharts(t, en);
  const [lines, coverage, usual] = charts;
  assert.deepEqual([lines!.label, lines!.last, lines!.gap], ["Source lines", "1,100", "+100"]);
  assert.deepEqual([coverage!.label, coverage!.last, coverage!.gap], ["Coverage", "98.3%", "+0.8 pt"]);
  assert.deepEqual([usual!.suite, usual!.range, usual!.rows[0]], ["full suite", "usual range 80.5 – 91% (n 14)", { card: "3", value: "1,234.5%", status: "not counted" }]);
  assert.equal(usual!.series[0]!.pieces[0]![0]!.label, "#3 · 1,234.5% (not counted)");
  assert.deepEqual(boardQualityHot(t, en), { spots: [{ path: "a.py", weight: "16 × 1,704" }], share: "55%" });
  assert.deepEqual([boardQualityCharts(t, fr)[0]!.last, boardQualityCharts(t, fr)[2]!.rows[0]!.value, boardQualityHot(t, fr).spots[0]!.weight], ["1 100", "1 234,5 %", "16 × 1 704"]);
});

const steward = (more: Partial<BoardStewardState> = {}): BoardStewardState => ({
  id: "watch", kind: "task", state: "", post: { function: "board-steward", agents: [] }, brief: "", after: 0, archiving: false, stalled: 15, pool: 5,
  agents: [], status: "idle", in_charge: 0, cards: [], next_card: 0, next_at: "", off_since: "2026-11-19T09:05:30Z", ...more,
} as unknown as BoardStewardState);

test("what a steward does is turned in English from its fields, its pool agreeing at 0, 1 and 2", () => {
  assert.deepEqual([0, 1, 2].map((pool) => boardStewardDoes(steward({ pool }), "", en)), [
    "Told of every card stopped without a word for more than 15 min; it asks its handler to say why. 0 cards at most per agent.",
    "Told of every card stopped without a word for more than 15 min; it asks its handler to say why. 1 card at most per agent.",
    "Told of every card stopped without a word for more than 15 min; it asks its handler to say why. 2 cards at most per agent.",
  ]);
  const stage = steward({ id: "stage:landing", kind: "stage", state: "landing", stalled: 0, pool: 0 });
  assert.equal(boardStewardDoes(stage, "Landing", en), "Told of every card that enters Landing, on its entry, once per entry.");
  assert.equal(boardStewardDoes({ ...stage, after: 240 }, "Build", en), "Told of every card that enters Build, once it has stayed there 4 h, once per entry.");
  assert.match(boardStewardDoes({ ...stage, archiving: true }, "Done", en), /^Archivist: told of every card that reaches the end state Done, on its entry; it writes what the card keeps of itself\.$/);
  assert.equal(boardStewardDoes(stage, "Atterrissage", fr), "Prévenu de chaque carte qui entre en Atterrissage, à son entrée, une fois par entrée.");
});

test("a steward's next card, its status, its pause and its durations are said in English", () => {
  const NOW = Date.parse("2026-11-19T10:00:00Z");
  assert.deepEqual([{ next_card: 57, next_at: "2026-11-19T10:04:00Z" }, { next_card: 57, next_at: "2026-11-19T09:59:00Z" }, { next_card: 0 }].map((m) => boardStewardNext(steward(m), NOW, en)), ["no. 57 in 4 min", "no. 57 · due", "at the next entry"]);
  assert.deepEqual(["running", "idle", "unborn", "failed", "off", "inconnu"].map((s) => boardStewardStatus(s, en)), ["running", "at rest", "not born yet", "failed", "suspended", "inconnu"]);
  assert.equal(boardOffText(steward(), en), "suspended since 09:05");
  assert.deepEqual([5, 60, 90, 240].map((m) => boardMinutesText(m, en)), ["5 min", "1 h", "1 h 30", "4 h"]);
});

test("a click on the steward's pill says what it does, in both languages", () => {
  assert.equal(boardStewardText({ name: "Flux" }, { label: "steward-flux" }, undefined, en), "Talk to the board's Board Steward, Flux (steward-flux)");
  assert.equal(boardStewardText({ name: "Flux" }, null, undefined, en), "Start the board's Board Steward, Flux");
  assert.equal(boardStewardText({ name: "Flux" }, null, "working", fr), "Démarrer le Board Steward du board Flux · au travail");
});
