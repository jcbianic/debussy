import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardStats } from "./boardStats.ts";
import { boardStatsFacts, boardTypeCells } from "./boardStats.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");
const EN_TONGUE = tongueOf("en");

type Type = BoardStats["by_type"][number];
type Figure = Type["cost"];
const figure = (f: Partial<Figure> = {}): Figure => ({ median: null, low: null, high: null, n: 0, kind: "", short: false, need: 8, count: f.points?.length ?? 0, points: [], ...f });
const type = (t: Partial<Type> = {}): Type => ({ type: "m", label: "Moyenne", cards: 0, cost: figure(), lead: figure(), ...t });
const cost = (t: Type) => boardTypeCells([t], FR_TONGUE)[0]!.cells[0]!;

test("a type has a cost cell then a lead cell, the median worded, the types in the brick's order", () => {
  const rows = boardTypeCells([type({ cards: 2, cost: figure({ median: 1.8, points: [{ card: 4, title: "Carte 4", value: 1.5, side: "", out: false, latest: false }, { card: 7, title: "Carte 7", value: 2.1, side: "", out: false, latest: false }] }), lead: figure({ median: 7200, points: [{ card: 4, title: "Carte 4", value: 7000, side: "", out: false, latest: false }] }) }), type({ type: "s", label: "Petite" })], FR_TONGUE);
  assert.deepEqual(rows.map((r) => [r.type, r.label, r.cells.map((c) => [c.measure, c.median])]), [
    ["m", "Moyenne", [["cost", "1,80\u00a0$US"], ["lead", "2 h"]]],
    ["s", "Petite", [["cost", null], ["lead", null]]],
  ]);
});

test("the range is worded four ways, in French and in English", () => {
  const usual = figure({ kind: "usual", low: 1, high: 3, n: 9, median: 2, points: [{ card: 1, title: "Carte 1", value: 2, side: "", out: false, latest: false }] });
  const target = figure({ kind: "target", high: 2, median: 1.8, points: [{ card: 1, title: "Carte 1", value: 1.8, side: "below", out: false, latest: false }] });
  const short = figure({ kind: "usual", short: true, n: 5, median: 2, points: [{ card: 1, title: "Carte 1", value: 2, side: "", out: false, latest: false }] });
  const none = figure({ median: 2, points: [{ card: 1, title: "Carte 1", value: 2, side: "", out: false, latest: false }] });
  const words = (tongue: typeof FR_TONGUE) => [usual, target, short, none].map((f) => boardTypeCells([type({ cost: f })], tongue)[0]!.cells[0]!.range);
  assert.deepEqual(words(FR_TONGUE), ["plage habituelle 1,00\u00a0$US – 3,00\u00a0$US", "cible ≤ 2,00\u00a0$US", "histoire insuffisante (5/8)", "pas de cible"]);
  assert.deepEqual(words(EN_TONGUE), ["usual range $1.00 – $3.00", "target ≤ $2.00", "not enough history (5/8)", "no target"]);
});

test("a lead is worded as a duration", () => {
  const [, lead] = boardTypeCells([type({ lead: figure({ kind: "target", high: 3600, median: 1800, points: [{ card: 1, title: "Carte 1", value: 1800, side: "below", out: false, latest: false }] }) })], FR_TONGUE)[0]!.cells;
  assert.deepEqual([lead!.median, lead!.range], ["30 min", "cible ≤ 1 h"]);
});

test("contradiction: a point beyond `high` that the brick gives no side stays a round point", () => {
  const c = cost(type({ cost: figure({ kind: "usual", low: 1, high: 2, n: 9, median: 1.5, points: [{ card: 1, title: "Carte 1", value: 1.5, side: "", out: false, latest: false }, { card: 2, title: "Carte 2", value: 9, side: "", out: false, latest: false }] }) }));
  assert.deepEqual(c.points.map((p) => p.flag), [false, false]);
});

test("contradiction: a point inside the band that the brick says is above becomes a diamond", () => {
  const c = cost(type({ cost: figure({ kind: "usual", low: 1, high: 2, n: 9, median: 1.5, points: [{ card: 1, title: "Carte 1", value: 1.5, side: "above", out: true, latest: false }, { card: 2, title: "Carte 2", value: 1.6, side: "", out: false, latest: false }] }) }));
  assert.deepEqual(c.points.map((p) => p.flag), [true, false]);
});

test("contradiction: the median shown is the brick's, though it is not the points' own", () => {
  const c = cost(type({ cost: figure({ kind: "target", high: 5, median: 4, points: [{ card: 1, title: "Carte 1", value: 1, side: "below", out: false, latest: false }, { card: 2, title: "Carte 2", value: 1, side: "below", out: false, latest: false }] }) }));
  assert.equal(c.median, "4,00\u00a0$US");
});

test("a figure the board does not follow has its median and its points, no band, no flag", () => {
  const c = cost(type({ cost: figure({ median: 2, points: [{ card: 1, title: "Carte 1", value: 1, side: "", out: false, latest: false }, { card: 2, title: "Carte 2", value: 3, side: "", out: false, latest: false }] }) }));
  assert.deepEqual([c.range, c.band, c.points.map((p) => p.flag)], ["pas de cible", null, [false, false]]);
});

test("a range gives a band, a target a band from the start of the scale", () => {
  const usual = cost(type({ cost: figure({ kind: "usual", low: 1, high: 2, n: 9, median: 1.5, points: [{ card: 1, title: "Carte 1", value: 1.5, side: "", out: false, latest: false }] }) }));
  assert.ok(usual.band && usual.band.left > 0);
  const target = cost(type({ cost: figure({ kind: "target", high: 2, median: 1.5, points: [{ card: 1, title: "Carte 1", value: 1.5, side: "below", out: false, latest: false }] }) }));
  assert.equal(target.band!.left, 0);
});

test("a short history has no band", () => {
  assert.equal(cost(type({ cost: figure({ kind: "usual", short: true, n: 3, median: 1, points: [{ card: 1, title: "Carte 1", value: 1, side: "", out: false, latest: false }] }) })).band, null);
});

test("the current card is the one the brick says is the latest, not the last of the list; a far value is held at the scale's edge", () => {
  const c = cost(type({ cost: figure({ kind: "target", high: 2, median: 1.5, points: [{ card: 3, title: "Carte 3", value: 1, side: "below", out: false, latest: true }, { card: 9, title: "Carte 9", value: 900, side: "above", out: true, latest: false }] }) }));
  assert.deepEqual(c.points.map((p) => [p.card, p.recent, p.pct]), [[3, true, c.points[0]!.pct], [9, false, 100]]);
});

test("the values a range asks come from the brick, not from the board's words, and a short history with no count is not told 0", () => {
  const f = figure({ kind: "usual", short: true, need: 10, n: 4, median: 1, points: [{ card: 1, title: "Carte 1", value: 1, side: "", out: false, latest: true }] });
  assert.equal(cost(type({ cost: f })).range, "histoire insuffisante (4/10)");
});

test("a target with no bound the brick gave is not worded with an amount it does not have", () => {
  const c = cost(type({ cost: figure({ kind: "target", high: null, median: 1, points: [{ card: 1, title: "Carte 1", value: 1, side: "below", out: false, latest: true }] }) }));
  assert.equal(c.range, "pas de cible");
});

test("the cell counts and sentence read the brick's count of points", () => {
  const c = cost(type({ cost: figure({ kind: "target", high: 2, median: 1.5, count: 7, points: [{ card: 3, title: "Carte 3", value: 1, side: "below", out: false, latest: true }] }) }));
  assert.match(c.sentence, /7 cartes/);
});

test("a point under the usual range that the brick says is out is a diamond, read « below »", () => {
  const c = cost(type({ cost: figure({ kind: "usual", low: 1, high: 2, n: 9, median: 1.5, points: [{ card: 1, title: "Carte 1", value: 0.1, side: "below", out: true, latest: false }, { card: 2, title: "Carte 2", value: 1.6, side: "below", out: false, latest: false }] }) }));
  assert.deepEqual(c.points.map((p) => p.flag), [true, false]);
  assert.match(c.points[0]!.reading, /au-dessous/);
});

test("each point names its card and its value, and its side in words only when the brick gives one", () => {
  const c = cost(type({ cost: figure({ kind: "target", high: 2, median: 1.5, points: [{ card: 3, title: "Carte 3", value: 1, side: "below", out: false, latest: false }, { card: 9, title: "Carte 9", value: 2.5, side: "above", out: true, latest: false }] }) }));
  assert.deepEqual(c.points.map((p) => [p.title, p.reading]), [["Carte 3 · 1,00\u00a0$US", "Carte 3, 1,00\u00a0$US"], ["Carte 9 · 2,50\u00a0$US", "Carte 9, 2,50\u00a0$US, au-dessus"]]);
});

test("a cell says itself in one sentence, and says nothing to draw when no card ended", () => {
  const c = cost(type({ cost: figure({ kind: "target", high: 2, median: 1.5, points: [{ card: 3, title: "Carte 3", value: 1, side: "below", out: false, latest: false }] }) }));
  assert.equal(c.sentence, "Moyenne : Coût médian 1,50\u00a0$US, cible ≤ 2,00\u00a0$US, 1 carte");
  const empty = cost(type());
  assert.deepEqual([empty.empty, empty.median, empty.points, empty.band], [true, null, [], null]);
});

test("a usual range missing a bound is never worded with the other bound's amount", () => {
  const words = (f: Partial<Figure>) => boardTypeCells([type({ cost: figure({ kind: "usual", n: 9, median: 2, points: [{ card: 1, title: "Carte 1", value: 2, side: "", out: false, latest: false }], ...f }) })], EN_TONGUE)[0]!.cells[0]!.range;
  assert.equal(words({ low: 1, high: null }), "no target");
  assert.equal(words({ low: null, high: 3 }), "no target");
});

test("a type's figures are its medians by name, in French and in English, and a point is named by its card's title", () => {
  const f = figure({ median: 2, points: [{ card: 8, title: "Corriger le pied de page", value: 0.49, side: "", out: false, latest: true }] });
  const names = (tongue: typeof FR_TONGUE) => boardTypeCells([type({ cost: f })], tongue)[0]!.cells.map((c) => c.name);
  assert.deepEqual([names(FR_TONGUE), names(EN_TONGUE)], [["Coût médian", "Délai médian"], ["Median cost", "Median lead time"]]);
  assert.equal(cost(type({ cost: f })).points[0]!.title, "Corriger le pied de page · 0,49\u00a0$US");
});

test("the least and the most of the cards drawn bound the line of points; a single card bounds nothing", () => {
  const at = (...values: number[]) => figure({ median: 1, points: values.map((value, i) => ({ card: i + 1, title: "", value, side: "" as const, out: false, latest: false })) });
  assert.deepEqual(cost(type({ cost: at(1.2, 0.49, 3.2) })).bounds, { min: "min 0,49\u00a0$US", max: "max 3,20\u00a0$US" });
  assert.equal(cost(type({ cost: at(1.2) })).bounds, null);
});

test("the failures are told with the cards they are among, and the cards by what became of them, each number agreeing, in both languages", () => {
  const stats = (o: Partial<BoardStats>) => ({ cost_24h_usd: 0, cost_7d_usd: 0, cost_usd: 0, budget_per_card_usd: null, delivery_median_s: null, failure_rate: null, ended_30d: 0, failed_30d: 0, delivered: 0, failed: 0, running: 0, ...o }) as BoardStats;
  const said = (o: Partial<BoardStats>, tongue: typeof FR_TONGUE) => boardStatsFacts(stats(o), tongue).slice(5).map((f) => [f.label, f.value]);
  const theo = { failure_rate: 1 / 3, ended_30d: 3, failed_30d: 1, delivered: 2, failed: 1, running: 8 };
  assert.deepEqual(said(theo, FR_TONGUE), [["Échec (30 j)", "1 carte sur 3 terminées"], ["Cartes", "2 livrées · 1 en échec · 8 ouvertes"]]);
  assert.deepEqual(said(theo, EN_TONGUE), [["Failures (30 d)", "1 card of 3 finished"], ["Cards", "2 delivered · 1 failed · 8 open"]]);
  assert.deepEqual(said({ ended_30d: 5, failed_30d: 2, delivered: 1, running: 1 }, FR_TONGUE), [["Échec (30 j)", "2 cartes sur 5 terminées"], ["Cartes", "1 livrée · 0 en échec · 1 ouverte"]]);
  assert.equal(said({ ended_30d: 1 }, FR_TONGUE)[0]![1], "0 carte sur 1 terminée");
  assert.equal(said({}, FR_TONGUE)[0]![1], "—");
});
