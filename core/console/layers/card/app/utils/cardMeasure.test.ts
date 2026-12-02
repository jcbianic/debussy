import { test } from "node:test";
import assert from "node:assert/strict";
import { cardMeasureHead, cardMeasureModules, cardMeasureNotes, type CardMeasure } from "./cardMeasure.ts";
import { tongueOf } from "../../../../test/i18n.ts";

const FR = tongueOf("fr");
const EN = tongueOf("en");
const WHEN = "30 nov., 13:06";
const measure = (m: Partial<CardMeasure> = {}): CardMeasure => ({ at: "2026-11-30T13:06:12Z", commit: "3f2a1c4", dirty: false, suite: "fast", reference: 238, based: true, report: "given", rows: [], ...m });

test("the head says when, which commit, by which suite and against which card, in French", () => {
  assert.equal(cardMeasureHead(measure(), WHEN, FR), "mesurée le 30 nov., 13:06 · 3f2a1c4 · suite rapide · contre la carte 238");
  assert.equal(cardMeasureHead(measure({ suite: "full" }), WHEN, FR), "mesurée le 30 nov., 13:06 · 3f2a1c4 · suite complète · contre la carte 238");
});

test("the head says the same in English", () => {
  assert.equal(cardMeasureHead(measure(), WHEN, EN), "measured 30 nov., 13:06 · 3f2a1c4 · fast suite · against card 238");
  assert.equal(cardMeasureHead(measure({ suite: "full", reference: null }), WHEN, EN), "measured 30 nov., 13:06 · 3f2a1c4 · full suite · no reference");
});

test("a measure with no reference, or whose tree held more than its commit, says so", () => {
  assert.equal(cardMeasureHead(measure({ reference: null }), WHEN, FR), "mesurée le 30 nov., 13:06 · 3f2a1c4 · suite rapide · sans référence");
  assert.equal(cardMeasureHead(measure({ dirty: true }), WHEN, FR), "mesurée le 30 nov., 13:06 · 3f2a1c4, non commité · suite rapide · contre la carte 238");
  assert.equal(cardMeasureHead(measure({ dirty: true, reference: null, suite: "full" }), WHEN, EN), "measured 30 nov., 13:06 · 3f2a1c4, uncommitted · full suite · no reference");
});

test("a measure written before the suite was kept says its reference and its suite are not recorded, and guesses neither", () => {
  assert.equal(cardMeasureHead(measure({ suite: "", reference: null }), WHEN, FR), "mesurée le 30 nov., 13:06 · 3f2a1c4 · référence et suite non enregistrées");
  assert.equal(cardMeasureHead(measure({ suite: "", reference: null }), WHEN, EN), "measured 30 nov., 13:06 · 3f2a1c4 · reference and suite not recorded");
});

// ---- the eight modules: a headline figure, in the brick's reading (card 259, T3)

type Row = CardMeasure["rows"][number];
const METRICS = ["lines", "concentration", "hotspots", "coverage", "tests", "complexity", "debts", "structure"] as const;
const row = (metric: Row["metric"], r: Partial<Row> = {}): Row => ({ metric, card: null, repo: null, files: [], head: null, reads: "absent", why: "", usual: null, out: false, delta: 0, side: null, source: "", state: "plain", ...r });
const full = (over: Partial<Record<Row["metric"], Partial<Row>>> = {}): CardMeasure => measure({ rows: METRICS.map((k) => row(k, over[k])) });

test("the eight modules come in the fixed order, each with its icon and its name", () => {
  const modules = cardMeasureModules(full(), FR, 8);
  assert.deepEqual(modules.map((m) => m.metric), [...METRICS]);
  assert.deepEqual(modules.map((m) => m.icon), ["i-lucide-text", "i-lucide-weight", "i-lucide-flame", "i-lucide-shield-check", "i-lucide-flask-conical", "i-lucide-route", "i-lucide-receipt", "i-lucide-network"]);
  assert.deepEqual(modules.map((m) => m.label), ["Lignes nettes", "Gros fichiers qui grossissent", "Points chauds touchés", "Couverture du patch", "Tests ajoutés", "Fonctions complexes", "Dettes déclarées", "Mouvements de structure"]);
  assert.deepEqual(cardMeasureModules(full(), EN, 8).map((m) => m.label), ["Net lines", "Large files that grow", "Hotspots touched", "Patch coverage", "Tests added", "Complex functions", "Declared debts", "Structure moves"]);
});

test("absent, unchanged and zero are three different words, and a value is a figure", () => {
  const [lines, , hotspots, coverage, , complexity] = cardMeasureModules(full({
    lines: { head: 35, reads: "value" }, hotspots: { head: 0, reads: "zero" }, coverage: { reads: "absent", why: "fast" }, complexity: { head: 0, reads: "unchanged" },
  }), FR, 8);
  assert.deepEqual([lines!.figure, hotspots!.figure, coverage!.figure, complexity!.figure], ["+35", "0", "absente · suite rapide", "inchangée"]);
  assert.deepEqual([coverage!.reads, complexity!.reads, hotspots!.reads], ["absent", "unchanged", "zero"]);
});

test("the figure is signed for a gap, a count for a count, a percentage for the coverage", () => {
  const m = cardMeasureModules(full({
    lines: { head: -2, reads: "value" }, concentration: { head: 3, reads: "value" }, hotspots: { head: 1, reads: "value" }, coverage: { head: 66.7, reads: "value" },
    tests: { head: 2, reads: "value" }, complexity: { head: -1.5, reads: "value" }, debts: { head: 4, reads: "value" }, structure: { head: 2, reads: "value" },
  }), FR, 8);
  assert.deepEqual(m.map((x) => x.figure), ["−2", "3", "1", "66,7 %", "+2", "−1,5", "+4", "2"]);
  assert.equal(cardMeasureModules(full({ coverage: { head: 0, reads: "zero" } }), FR, 8)[3]!.figure, "0 %");
});

test("every cause of an absence is said, in French and in English, and a cause unknown says nothing more", () => {
  const word = (why: Row["why"], tongue = FR) => cardMeasureModules(full({ coverage: { why } }), tongue, 8)[3]!.figure;
  assert.deepEqual((["fast", "unreadable", "baseless", "no_patch", ""] as const).map((w) => word(w)), ["absente · suite rapide", "absente · rapport illisible", "absente · sans référence", "absente · aucune ligne de patch", "absente"]);
  assert.deepEqual((["fast", "unreadable", "baseless", "no_patch", ""] as const).map((w) => word(w, EN)), ["absent · fast suite", "absent · unreadable report", "absent · no reference", "absent · no patch line", "absent"]);
});

test("a screen reader hears the name, then the reading and its cause", () => {
  const m = cardMeasureModules(full({ coverage: { why: "fast" }, lines: { head: 35, reads: "value" }, complexity: { head: 0, reads: "unchanged" } }), FR, 8);
  assert.equal(m[3]!.aria, "Couverture du patch : absente, suite rapide");
  assert.equal(m[0]!.aria, "Lignes nettes : +35");
  assert.equal(m[5]!.aria, "Fonctions complexes : inchangée");
});

test("the detail names what the card changed and where the repository stands, and never a « −0 »", () => {
  const [lines] = cardMeasureModules(full({ lines: { head: 3, reads: "value", card: [{ name: "source_added", value: 3 }, { name: "source_removed", value: 0 }, { name: "test_added", value: 0 }], repo: [{ name: "source", value: 4000 }, { name: "ratio", value: 1.15 }] } }), FR, 8);
  assert.deepEqual(lines!.detail, ["source +3", "source 4000 · ratio 1,15"]);
  assert.ok(!lines!.detail.join(" ").includes("−0"));
});

test("the files of a metric are kept for « Lequel » and « Lesquels »", () => {
  const [, concentration] = cardMeasureModules(full({ concentration: { head: 1, reads: "value", files: ["core/a.py"] } }), FR, 8);
  assert.deepEqual(concentration!.files, ["core/a.py"]);
  assert.deepEqual([FR, EN].map((t) => [1, 2].map((n) => t.t("card.measure.which", { n }))), [["Lequel", "Lesquels"], ["Which", "Which ones"]]);
});

test("a repository that counts its tests and its complexity once says each total in words", () => {
  const [tests, complexity] = cardMeasureModules(measure({ rows: [
    row("tests", { repo: [{ name: "total", value: 10 }, { name: "slow", value: 0 }] }),
    row("complexity", { repo: [{ name: "total", value: 4 }] }),
  ] }), FR, 8);
  assert.deepEqual(tests!.detail, ["au total 10 · de plus d'1 s 0"]);
  assert.deepEqual(complexity!.detail, ["globale 4"]);
});

test("a measure says what its figures lack: an uncommitted tree, no base, a report that does not read or that the board does not write", () => {
  assert.deepEqual(cardMeasureNotes(measure(), FR), []);
  assert.equal(cardMeasureNotes(measure({ dirty: true, based: false, report: "unreadable" }), FR).length, 3);
  assert.match(cardMeasureNotes(measure({ report: "none" }), FR)[0]!, /`report`/);
});

// ---- a figure out of its range (card 262, T1): the console reads `out` and never compares

const lines = (r: Partial<Row>) => cardMeasureModules(full({ lines: { head: 2792, reads: "value", usual: { low: 40, high: 2600, n: 12, need: 8 }, side: "high", source: "usual", state: r.out ? "out" : "in", ...r } }), FR, 8)[0]!;

test("a figure the brick says is out says « hors plage » with its gap and where its bound comes from, and a screen reader hears it", () => {
  const m = lines({ out: true, delta: 192 });
  assert.deepEqual([m.out, m.outWord, m.bounds], [true, "hors plage, +192", "plage habituelle 40 – 2 600"]);
  assert.equal(m.aria, "Lignes nettes : +2 792 ; plage habituelle 40 – 2 600, hors plage, +192");
});

test("the same in English, and a fixed target is called a target", () => {
  const [m] = cardMeasureModules(full({ lines: { head: 2792, reads: "value", usual: { low: null, high: 2600, n: 0, need: 8 }, side: "high", source: "target", out: true, delta: 192, state: "out" } }), EN, 8);
  assert.deepEqual([m!.outWord, m!.bounds], ["out of range, +192", "target ≤ 2 600"]);
  assert.equal(m!.aria, "Net lines : +2 792 ; target ≤ 2 600, out of range, +192");
});

test("under the low bound the gap is negative", () => {
  assert.equal(lines({ head: 10, out: true, delta: -30 }).outWord, "hors plage, −30");
});

test("a value beyond the bound that the brick does not say is out is in: the console compares nothing, and says so in words (card 263, review 2)", () => {
  const m = lines({ head: 99999, out: false, delta: 0 });
  assert.deepEqual([m.out, m.outWord, m.state, m.stateWord, m.bounds], [false, "", "in", "dans la plage", "plage habituelle 40 – 2 600"]);
  assert.equal(m.aria, "Lignes nettes : +99 999 ; plage habituelle 40 – 2 600, dans la plage");
});

test("a reading in its range is told in words, not by the absence of a signal: it differs from a figure with no range", () => {
  const inside = lines({ head: 100 });
  const plain = lines({ head: 100, state: "plain", side: null, source: "" });
  assert.equal(inside.stateWord, "dans la plage");
  assert.equal(plain.stateWord, "");
  assert.equal(cardMeasureModules(full({ lines: { head: 100, reads: "value", side: "high", source: "usual", state: "in", usual: { low: 40, high: 2600, n: 12, need: 8 } } }), EN, 8)[0]!.stateWord, "in range");
});

test("a module carries the numbers its track is drawn from: the value and the bounds the brick gives, nothing computed", () => {
  const m = lines({ head: 100 });
  assert.deepEqual([m.value, m.low, m.high], [100, 40, 2600]);
  assert.deepEqual([lines({ head: null, reads: "absent", state: "absent" }).value], [null]);
});

// ---- the four states of a reading, explicit (card 263, T5a): the brick's word, the console never compares a value with a bound

test("a module says its state: in its range, out of it, too little history (n of 8), or absent, and nothing for a figure the board does not track", () => {
  const range = { low: 40, high: 2600, n: 12, need: 8 };
  const m = cardMeasureModules(full({
    lines: { head: 100, reads: "value", side: "high", source: "usual", usual: range, state: "in" },
    concentration: { head: 3, reads: "value", side: "high", source: "usual", usual: range, out: true, delta: 1, state: "out" },
    hotspots: { head: 1, reads: "value", side: "high", source: "usual", usual: { low: null, high: null, n: 5, need: 8 }, state: "short" },
    coverage: { reads: "absent", why: "fast", side: "low", source: "usual", state: "absent" },
    tests: { head: 4, reads: "value" },
  }), FR, 8);
  assert.deepEqual(m.slice(0, 5).map((x) => x.state), ["in", "out", "short", "absent", "plain"]);
  assert.equal(m[2]!.stateWord, "histoire insuffisante (5/8)");
  assert.equal(cardMeasureModules(full({ hotspots: { head: 1, reads: "value", side: "high", source: "usual", usual: { low: null, high: null, n: 5, need: 8 }, state: "short" } }), EN, 8)[2]!.stateWord, "not enough history (5/8)");
});

test("a short reading whose count the brick does not give says no count, never 0/8", () => {
  const [m] = cardMeasureModules(full({ lines: { head: 1, reads: "value", side: "high", source: "usual", usual: null, state: "short" } }), FR, 8);
  assert.equal(m!.stateWord, "histoire insuffisante");
});

test("a state is the brick's: a value beyond the bounds that the brick does not say out stays in", () => {
  const [lines] = cardMeasureModules(full({ lines: { head: 99999, reads: "value", side: "low", source: "usual", usual: { low: 40, high: 2600, n: 12, need: 8 }, out: false, state: "in" } }), FR, 8);
  assert.equal(lines!.state, "in");
});

// ---- numbers are read, not computed: no float noise, whole numbers from 10 up

test("a range's bounds, the gap and the figure are tidied: whole from 10 up, at most two decimals under, never a float's noise", () => {
  const [m] = cardMeasureModules(full({ lines: { head: 350, reads: "value", usual: { low: -29.269199999999998, high: 95.2692, n: 12, need: 8 }, side: "high", source: "usual", out: true, delta: 254.7308, state: "out" } }), FR, 8);
  assert.equal(m!.bounds, "plage habituelle −29 – 95");
  assert.equal(m!.outWord, "hors plage, +255");
  assert.equal(m!.figure, "+350");
});

test("a coverage range keeps its % and loses its decimals; a thousand is grouped; a small figure keeps two decimals at most", () => {
  const [, , , cov] = cardMeasureModules(full({ coverage: { head: 72.0004, reads: "value", usual: { low: 79.6044, high: 97.3956, n: 12, need: 8 }, side: "low", source: "usual", out: true, delta: -9.1044, state: "out" } }), FR, 8);
  assert.equal(cov!.bounds, "plage habituelle 80 – 97 %");
  assert.equal(cov!.figure, "72 %");
  assert.equal(cov!.outWord, "hors plage, −9,1");
  const [l] = cardMeasureModules(full({ lines: { head: 2192.4, reads: "value", usual: { low: 0, high: 7.123456, n: 12, need: 8 }, side: "high", source: "usual", out: true, delta: 0.2, state: "out" } }), FR, 8);
  assert.equal(l!.figure, "+2 192");
  assert.equal(l!.bounds, "plage habituelle 0 – 7,12");
  assert.equal(l!.outWord, "hors plage, +0,2");
});
