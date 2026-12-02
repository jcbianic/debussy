import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardMeasure } from "../../utils/cardMeasure.ts";
import MeasureReadings from "./MeasureReadings.vue";

type Row = CardMeasure["rows"][number];
const METRICS = ["lines", "concentration", "hotspots", "coverage", "tests", "complexity", "debts", "structure"] as const;
const row = (metric: Row["metric"], r: Partial<Row> = {}): Row => ({ metric, card: null, repo: null, files: [], head: null, reads: "absent", why: "", usual: null, out: false, delta: 0, side: null, source: "", state: "plain", ...r });
const measure = (over: Partial<Record<Row["metric"], Partial<Row>>> = {}): CardMeasure => ({
  at: "2026-11-30T13:06:12Z", commit: "3f2a1c4", dirty: false, suite: "fast", reference: 238, based: true, report: "none", rows: METRICS.map((k) => row(k, over[k])),
});
const some = measure({
  lines: { head: 35, reads: "value", card: [{ name: "source_added", value: 35 }], repo: [{ name: "source", value: 4000 }] },
  concentration: { head: 2, reads: "value", files: ["core/a.py", "core/b.py"] },
  hotspots: { head: 0, reads: "zero" },
  coverage: { why: "fast" },
  complexity: { head: 0, reads: "unchanged" },
});

test("the eight modules, each in its place, one with the reading a screen reader hears", async () => {
  const { findAll, find } = await mount(MeasureReadings, { need: 8, measure: some });
  const modules = findAll("[data-test=measure-module]");
  assert.deepEqual(modules.map((m) => m.getAttribute("data-metric")), [...METRICS]);
  assert.equal(modules[3]!.getAttribute("aria-label"), "Couverture du patch : absente, suite rapide");
  assert.equal(modules[3]!.getAttribute("role"), "group");
  assert.match(find("[data-test=measure-head]")!.textContent!, /3f2a1c4 · suite rapide · contre la carte 238/);
});

test("absent, unchanged and zero read as three words, the card never measured as a fourth", async () => {
  const { findAll } = await mount(MeasureReadings, { need: 8, measure: some });
  const figure = (i: number) => findAll("[data-test=measure-figure]")[i]!.textContent!.trim();
  assert.deepEqual([figure(2), figure(3), figure(5)], ["0", "absente · suite rapide", "inchangée"]);
});

test("the files are folded under « Lesquels », « Lequel » for one, and the detail under « Détail »", async () => {
  const { findAll } = await mount(MeasureReadings, { need: 8, measure: some });
  const files = findAll("[data-test=measure-files]");
  assert.equal(files.length, 1);
  assert.equal(files[0]!.tagName, "DETAILS");
  assert.equal(files[0]!.hasAttribute("open"), false);
  assert.equal(files[0]!.querySelector("summary")!.textContent!.trim(), "Lesquels");
  assert.deepEqual([...files[0]!.querySelectorAll("li")].map((l) => l.textContent), ["core/a.py", "core/b.py"]);
  assert.equal(findAll("[data-test=measure-detail]").length, 1);
  const one = await mount(MeasureReadings, { need: 8, measure: measure({ concentration: { head: 1, reads: "value", files: ["core/a.py"] } }) });
  assert.equal(one.find("[data-test=measure-files] summary")!.textContent!.trim(), "Lequel");
});

const css = () => readFileSync(resolve(import.meta.dirname, "../../../../../app/assets/css/components/card.css"), "utf8").split("\n").filter((l) => l.startsWith(".card-measure"));
const out = measure({ lines: { head: 2792, reads: "value", usual: { low: 40, high: 2600, n: 12, need: 8 }, side: "high", source: "usual", out: true, delta: 192, state: "out" } });

test("a figure that is out carries the tone, the icon and the words together, and says it to a screen reader", async () => {
  const { findAll } = await mount(MeasureReadings, { need: 8, measure: out });
  const [lines] = findAll("[data-test=measure-module]");
  assert.equal(lines!.getAttribute("data-out"), "");
  const word = lines!.querySelector("[data-test=measure-out]")!;
  assert.equal(word.textContent!.replace(/\s+/g, " ").trim(), "hors plage, +192");
  assert.equal(word.querySelector("[data-icon]")!.getAttribute("data-icon"), "i-lucide-triangle-alert", "an icon, so that the colour never speaks alone");
  assert.equal(lines!.querySelector("[data-test=measure-bounds]")!.textContent!.trim(), "plage habituelle 40 – 2 600");
  assert.equal(lines!.getAttribute("aria-label"), "Lignes nettes : +2 792 ; plage habituelle 40 – 2 600, hors plage, +192");
  assert.equal(findAll("[data-out]").length, 1, "the seven others carry nothing");
});

test("a value beyond its bound that the brick does not say out is in its range: the console compares nothing", async () => {
  const beyond = measure({ lines: { head: 99999, reads: "value", usual: { low: 40, high: 2600, n: 12, need: 8 }, side: "high", source: "usual", out: false, state: "in" } });
  const { findAll, find } = await mount(MeasureReadings, { need: 8, measure: beyond });
  assert.equal(findAll("[data-out], [data-test=measure-out]").length, 0);
  assert.match(find("[data-test=measure-state]")!.textContent!, /dans la plage/);
});

test("a measure with no figure out has no tone, no notice and no alert icon", async () => {
  const { find } = await mount(MeasureReadings, { need: 8, measure: some });
  assert.ok(!/data-tone|tone=|notice|data-out|alert/.test(find(".card-measure")!.outerHTML));
});

test("the tone is the warning one, set on the attribute alone, and the shape is the same in the light and the dark palettes", () => {
  const rules = css().filter((l) => l.includes("[data-out]"));
  assert.ok(rules.length > 0 && rules.every((l) => !/#|rgb|hsl/.test(l)) && rules.some((l) => l.includes("--sk-warn")));
  assert.ok(!css().filter((l) => !l.includes("[data-out]")).some((l) => /--sk-(ok|warn|bad|danger)/.test(l)));
});

test("a card never measured says « pas encore mesurée » and no module", async () => {
  const { find, findAll } = await mount(MeasureReadings, { need: 8, measure: null });
  assert.equal(findAll("[data-test=measure-module]").length, 0);
  assert.equal(find("[data-test=measure-none]")!.textContent!.trim(), "pas encore mesurée");
});
