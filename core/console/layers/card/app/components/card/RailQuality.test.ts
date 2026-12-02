import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardMeasure } from "../../utils/cardMeasure.ts";
import RailQuality from "./RailQuality.vue";

const metrics = ["lines", "concentration", "hotspots", "coverage", "tests", "complexity", "debts", "structure"] as const;
const rows = metrics.map((metric, i): CardMeasure["rows"][number] => ({ metric, card: null, repo: null, files: [], head: i < 6 ? null : 1, reads: i < 6 ? "absent" : "value", why: "", usual: null, out: false, delta: 0, side: null, source: "" }));
const measure = (m: Partial<CardMeasure> = {}): CardMeasure => ({ at: "2026-11-30T13:06:12Z", commit: "3f2a1c4", dirty: false, suite: "fast", reference: 238, based: true, report: "none", rows, ...m });

test("a measure opens on where it comes from: when, the commit, the suite and the reference", async () => {
  const { find } = await mount(RailQuality, { measure: measure() });
  assert.match(find("[data-test=rail-quality-head]")!.textContent!, /^mesurée le .* · 3f2a1c4 · suite rapide · contre la carte 238$/);
});

test("the rail says how many metrics there are and how many are absent, and lists none", async () => {
  const { find, findAll } = await mount(RailQuality, { measure: measure() });
  assert.equal(find("[data-test=rail-quality-summary]")!.textContent!.trim(), "8 métriques, dont 6 absentes");
  assert.equal(findAll("[data-test=rail-quality] li, [data-test=measure-module]").length, 0);
});

test("« Ouvrir les métriques » asks the page to open the tab", async () => {
  const { find, emitted } = await mount(RailQuality, { measure: measure() });
  const open = find("[data-test=rail-quality-open]") as HTMLButtonElement;
  assert.equal(open.textContent!.trim(), "Ouvrir les métriques");
  open.click();
  assert.equal(emitted.open!.length, 1);
});

test("a card never measured says « pas encore mesurée », with no « absente » and nothing to open", async () => {
  const { find } = await mount(RailQuality, { measure: null });
  assert.equal(find("[data-test=rail-quality-open]"), null);
  assert.equal(find("[data-test=rail-quality-none]")!.textContent!.trim(), "pas encore mesurée");
  assert.ok(!/absente/.test(find("[data-test=rail-quality-none]")!.parentElement!.textContent!));
});

test("the rail lists the figures that are out, and only those, each with its words and its gap", async () => {
  const out = { ...rows[0]!, head: 2792, reads: "value" as const, usual: { low: 40, high: 2600, n: 12, need: 8 }, out: true, delta: 192, side: "high" as const, source: "usual" as const };
  const { findAll } = await mount(RailQuality, { measure: measure({ rows: [out, rows[3]!] }) });
  const kept = findAll("[data-test=rail-quality-kept] li");
  assert.equal(kept.length, 1);
  assert.match(kept[0]!.getAttribute("aria-label")!, /^Lignes nettes : \+2792 ; plage habituelle 40 – 2600, hors plage, \+192$/);
  assert.match(kept[0]!.textContent!, /hors plage, \+192/);
  const calm = await mount(RailQuality, { measure: measure() });
  assert.equal(calm.find("[data-test=rail-quality-kept]"), null);
});
