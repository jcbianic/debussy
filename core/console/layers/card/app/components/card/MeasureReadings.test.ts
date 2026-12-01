import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardMeasure } from "../../utils/cardMeasure.ts";
import MeasureReadings from "./MeasureReadings.vue";

type Row = CardMeasure["rows"][number];
const METRICS = ["lines", "concentration", "hotspots", "coverage", "tests", "complexity", "debts", "structure"] as const;
const row = (metric: Row["metric"], r: Partial<Row> = {}): Row => ({ metric, card: null, repo: null, files: [], head: null, reads: "absent", why: "", usual: null, ...r });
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
  const { findAll, find } = await mount(MeasureReadings, { measure: some });
  const modules = findAll("[data-test=measure-module]");
  assert.deepEqual(modules.map((m) => m.getAttribute("data-metric")), [...METRICS]);
  assert.equal(modules[3]!.getAttribute("aria-label"), "Couverture du patch : absente, suite rapide");
  assert.equal(modules[3]!.getAttribute("role"), "group");
  assert.match(find("[data-test=measure-head]")!.textContent!, /3f2a1c4 · suite rapide · contre la carte 238/);
});

test("absent, unchanged and zero read as three words, the card never measured as a fourth", async () => {
  const { findAll } = await mount(MeasureReadings, { measure: some });
  const figure = (i: number) => findAll("[data-test=measure-figure]")[i]!.textContent!.trim();
  assert.deepEqual([figure(2), figure(3), figure(5)], ["0", "absente · suite rapide", "inchangée"]);
});

test("the files are folded under « Lesquels », « Lequel » for one, and the detail under « Détail »", async () => {
  const { findAll } = await mount(MeasureReadings, { measure: some });
  const files = findAll("[data-test=measure-files]");
  assert.equal(files.length, 1);
  assert.equal(files[0]!.tagName, "DETAILS");
  assert.equal(files[0]!.hasAttribute("open"), false);
  assert.equal(files[0]!.querySelector("summary")!.textContent!.trim(), "Lesquels");
  assert.deepEqual([...files[0]!.querySelectorAll("li")].map((l) => l.textContent), ["core/a.py", "core/b.py"]);
  assert.equal(findAll("[data-test=measure-detail]").length, 1);
  const one = await mount(MeasureReadings, { measure: measure({ concentration: { head: 1, reads: "value", files: ["core/a.py"] } }) });
  assert.equal(one.find("[data-test=measure-files] summary")!.textContent!.trim(), "Lequel");
});

test("no tone: no attribute of tone, no notice, and the style names no ok or warn colour", async () => {
  const { find } = await mount(MeasureReadings, { measure: some });
  assert.ok(!/data-tone|tone=|notice/.test(find(".card-measure")!.outerHTML));
  const css = readFileSync(resolve(import.meta.dirname, "../../../../../app/assets/css/components/card.css"), "utf8");
  const ours = css.split("\n").filter((l) => l.startsWith(".card-measure"));
  assert.ok(ours.length > 0 && !ours.some((l) => /--sk-(ok|warn|bad|danger)/.test(l)));
});

test("a card never measured says « pas encore mesurée » and no module", async () => {
  const { find, findAll } = await mount(MeasureReadings, { measure: null });
  assert.equal(findAll("[data-test=measure-module]").length, 0);
  assert.equal(find("[data-test=measure-none]")!.textContent!.trim(), "pas encore mesurée");
});
